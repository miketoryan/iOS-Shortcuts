import copy
import re
import plistlib
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from builder import (A,I,P,Q,VPN,IF,WIFI,OPEN,STOP,WAIT,NOTE,STD,MATCH,NAME,INPUT,WORK,
                     RESTORE,LOCAL,PROXY,REFRESH,DESC,build,public_wifi,validate,
                     refresh,vpn,action,uid,validate_direct)
from pipeline import synthetic,release,public_setup
from archive import unpack,compare


def trace(wf, value, online):
    # Interpret only the branch/exit subset. No device calls.
    active, frames, events = True, [], []
    outputs = {}
    for a in wf[A]:
        p = a[P]
        if a[I] == IF:
            mode = p['WFControlFlowMode']
            if mode == 0:
                v = p['WFInput']['Variable']['Value']
                flag = False
                if active:
                    flag = bool(value) if v==INPUT else outputs[v['OutputUUID']]
                frames.append((active,flag))
                active = active and flag
            elif mode == 1:
                parent,flag = frames[-1]
                active = parent and not flag
            else:
                active = frames.pop()[0]
        elif active:
            if a[I]==MATCH:
                token = p['WFInput']['Value']['attachmentsByRange']['{0, 1}']
                if token != INPUT:
                    raise ValueError('Mismatched token source')
                outputs[p['UUID']] = bool(re.search(p['WFMatchTextPattern'],value or ''))
                continue
            if a[I]==WIFI:
                outputs[p['UUID']] = online
            if a[I]==STOP:
                break
            if a[I]==VPN:
                events.append(p['WFVPN']['title'])
            elif DESC in p:
                events.append(p[DESC]['AppIntentIdentifier'])
            elif a[I]!=STD+'nothing':
                events.append(a[I])
    return events


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.s = synthetic()
        self.w = build(self.s,'full')

    def test_controls(self):
        self.assertEqual(build(self.s,'B'),self.s)
        self.assertEqual(build(self.s,'C')[A],[self.s[A][0]])
        self.assertEqual(trace(build(self.s,'D'),None,True),[LOCAL,WAIT,REFRESH,PROXY])

    def test_no_helper_or_launch(self):
        self.assertNotIn(b'runworkflow',plistlib.dumps(self.w))
        self.assertNotIn(b'LaunchAppExtension',plistlib.dumps(self.w))
        self.assertEqual(refresh(self.w),refresh(self.s))
        for t in (LOCAL,PROXY):
            self.assertEqual(vpn(self.w,t),vpn(self.s,t))

    def test_default_is_manual(self):
        w = build(self.s)
        self.assertEqual(w,build(self.s,'direct'))
        self.assertEqual(w[A][0][I],WIFI)
        self.assertEqual(w[Q],[])
        self.assertEqual(trace(w,None,True),[WIFI,LOCAL,WAIT,REFRESH,PROXY,NOTE])
        with self.assertRaises(ValueError):
            validate_direct(self.w)

    def test_no_inherited_input_dialog(self):
        self.s['WFWorkflowNoInputBehavior'] = {
            'Name':'WFWorkflowNoInputBehaviorAskForInput',
            'Parameters':{'ItemClass':'WFStringContentItem'}}
        self.s['WFWorkflowHasShortcutInputVariables'] = True
        w=build(self.s)
        self.assertNotIn('WFWorkflowNoInputBehavior',w)
        self.assertFalse(w['WFWorkflowHasShortcutInputVariables'])

    def test_disallow_hidden_prompts(self):
        for param in ('Ask','AskEachTime','ExtensionInput'):
            w = build(self.s)
            w[A][3][P]['WFDelayTime']={'Value':{'Type':param}}
            with self.assertRaises(ValueError):
                validate_direct(w)

    def test_direct_entry_no_input_or_callback(self):
        w = build(self.s,'direct')
        self.assertFalse(w['WFWorkflowHasShortcutInputVariables'])
        self.assertNotIn(b'ExtensionInput',plistlib.dumps(w))
        self.assertNotIn(b'shortcuts://',plistlib.dumps(w))
        self.assertEqual(w[Q],[])
        self.assertEqual(trace(w,None,True),[WIFI,LOCAL,WAIT,REFRESH,PROXY,NOTE])
        self.assertEqual(trace(w,None,False),[WIFI,NOTE])

    def test_direct_preserves_registered_actions(self):
        w = build(self.s,'direct')
        self.assertEqual(refresh(w),refresh(self.s))
        for t in (LOCAL,PROXY):
            self.assertEqual(vpn(w,t),vpn(self.s,t))
        self.assertEqual(len(build(self.s,'direct',ask=True)[Q]),2)

    def test_no_unbound_equality(self):
        starts = [a[P] for a in self.w[A] if a[I]==IF and a[P]['WFControlFlowMode']==0]
        self.assertTrue(all(p['WFCondition']==100 for p in starts))
        self.assertNotIn(b'WFConditionalActionString',plistlib.dumps(self.w))
        starts[0]['WFCondition']=4
        starts[0]['WFConditionalActionString']=WORK
        with self.assertRaises(ValueError):
            validate(self.w)

    def test_reject_unexpected_input(self):
        for t in ('v3-restore-other', '1', 'other-v3-refresh', 'V3-REFRESH'):
            self.assertEqual(trace(self.w,t,True),[NOTE])
        self.assertEqual(trace(self.w,'',False),[OPEN])

    def test_route_token_validation(self):
        a = next(a for a in self.w[A] if a[I]==MATCH)
        a[P]['WFMatchTextPattern']='.*'
        with self.assertRaises(ValueError):
            validate(self.w)

    def test_offline(self):
        self.assertEqual(trace(self.w,WORK,False),[WIFI,NOTE])

    def test_dispatch(self):
        self.assertEqual(trace(self.w,None,True),[OPEN])
        link = next(a for a in self.w[A] if a[I]==OPEN)[P]['WFInput']
        url = urlsplit(link)
        self.assertEqual((url.scheme,url.netloc,url.path),('shortcuts','x-callback-url','/run-shortcut'))
        args = parse_qs(url.query)
        self.assertEqual((args['name'],args['text']),([NAME],[WORK]))
        for field in ('x-error','x-cancel'):
            target = urlsplit(args[field][0])
            self.assertEqual((target.scheme,target.netloc),('shortcuts','run-shortcut'))
            self.assertEqual(parse_qs(target.query),dict(name=[NAME],text=[RESTORE],input=['text']))

    def test_restore(self):
        self.assertEqual(trace(self.w,RESTORE,False),[PROXY,NOTE])

    def test_online(self):
        self.assertEqual(trace(self.w,WORK,True),[WIFI,LOCAL,WAIT,REFRESH,PROXY,NOTE])
        self.assertEqual([x[P]['WFDelayTime'] for x in self.w[A] if x[I]==WAIT],[8])
        self.assertNotIn('续签成功',str(self.w))

    def test_questions(self):
        w = build(self.s,ask=True)
        self.assertEqual(len(w[Q]),2)
        self.assertNotIn('identifier',str(w))
        for q in w[Q]:
            self.assertEqual(w[A][q['ActionIndex']][I],VPN)
        w[Q][0]['ActionIndex']=0
        with self.assertRaises(ValueError):
            validate(w)

    def test_team_mismatch(self):
        self.s[A][0][P][DESC]['TeamIdentifier']='OTHER'
        with self.assertRaises(ValueError):
            build(self.s)

    def test_wrong_intent(self):
        self.s[A][0][I]+='Wrong'
        with self.assertRaises(ValueError):
            build(self.s)

    def test_duplicate_template(self):
        self.s[A].append(self.s[A][1])
        with self.assertRaises(ValueError):
            build(self.s)

    def test_dangling_wifi(self):
        next(a for a in self.w[A] if a[I]==WIFI)[P]['UUID']=uid('changed')
        with self.assertRaises(ValueError):
            validate(self.w)

    def test_truncated_flow(self):
        self.w[A].pop()
        with self.assertRaises(ValueError):
            validate(self.w)

    def test_v2_regression(self):
        self.w[A].append(action(STD+'runworkflow','helper',WFWorkflowName='LC-Refresh-Core'))
        with self.assertRaises(ValueError):
            validate(self.w)

    def test_reject_untrusted_archive(self):
        for data in [b'AEA1'+bytes(200),plistlib.dumps(self.w)]:
            with self.assertRaises(ValueError):
                unpack(data)

    def test_signature_drift(self):
        changed = copy.deepcopy(self.w)
        changed['WFWorkflowClientVersion']='1505.3'
        with patch('archive.unpack',return_value=plistlib.dumps(changed)):
            compare(self.w,b'test')
        changed[A].remove(refresh(changed))
        with patch('archive.unpack',return_value=plistlib.dumps(changed)):
            with self.assertRaises(ValueError):
                compare(self.w,b'test')

    def test_setup_questions_only_at_import(self):
        w = public_setup()
        self.assertEqual([q['ActionIndex'] for q in w[Q]], [2,5])
        self.assertNotIn(b'TeamIdentifier',plistlib.dumps(w))
        self.assertNotIn(b'ExtensionInput',plistlib.dumps(w))
        for q,t in zip(w[Q],(LOCAL,PROXY),strict=True):
            self.assertIn(t,q['Text'])
            self.assertEqual(set(w[A][q['ActionIndex']][P]),{'UUID'})
            w[A][q['ActionIndex']][P]['WFVPN']={'title':t}
        self.assertEqual(trace(w,None,True),[WIFI,LOCAL,WAIT,REFRESH,PROXY,NOTE])
        self.assertEqual(trace(w,None,False),[WIFI,NOTE])

    def test_setup_rejects_bound_parameters(self):
        for k in ('TeamIdentifier','appDescriptor','identifier','serverAddress'):
            w = public_setup()
            w[k] = 'fake'
            with self.assertRaises(ValueError):
                validate(w)
        w = public_setup()
        w[A][2] = vpn(self.s,LOCAL)
        with self.assertRaises(ValueError):
            validate(w)

    def test_private_workflow_cannot_publish_as_setup(self):
        with patch('archive.unpack',return_value=plistlib.dumps(build(self.s,ask=True))):
            with self.assertRaises(ValueError):
                release('LC-Refresh-Setup-V3',b'data',None)
        with self.assertRaises(ValueError):
            refresh(public_setup())

    def test_public_boundary(self):
        with self.assertRaises(ValueError):
            release(NAME,b'data',None)
        with patch('archive.unpack',return_value=plistlib.dumps(self.w)):
            with self.assertRaises(ValueError):
                release('WiFi-Check-V3',b'data',None)
        self.assertEqual(trace(public_wifi(),None,True),[WIFI,NOTE])
