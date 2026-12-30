import copy
import plistlib
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from builder import (A,I,P,Q,VPN,IF,WIFI,OPEN,STOP,WAIT,NOTE,STD,NAME,INPUT,WORK,
                     RESTORE,LOCAL,PROXY,REFRESH,DESC,build,public_wifi,validate,
                     refresh,vpn,action,uid)
from pipeline import synthetic,release
from archive import unpack,compare


def trace(wf, value, online):
    # Interpret only the branch/exit subset. No device calls.
    active, frames, events = True, [], []
    for a in wf[A]:
        p = a[P]
        if a[I] == IF:
            mode = p['WFControlFlowMode']
            if mode == 0:
                flag = online if p['WFCondition']==100 else p['WFConditionalActionString']==value
                frames.append((active,flag))
                active = active and flag
            elif mode == 1:
                parent,flag = frames[-1]
                active = parent and not flag
            else:
                active = frames.pop()[0]
        elif active:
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
        self.w = build(self.s)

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

    def test_public_boundary(self):
        with self.assertRaises(ValueError):
            release(NAME,b'data',None)
        with patch('archive.unpack',return_value=plistlib.dumps(self.w)):
            with self.assertRaises(ValueError):
                release('WiFi-Check-V3',b'data',None)
        self.assertEqual(trace(public_wifi(),None,True),[WIFI,NOTE])
