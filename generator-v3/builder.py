"""Small typed-by-convention workflow library and single-file refresh recipe."""
import copy
import plistlib
import uuid
from urllib.parse import urlencode
from archive import require, canonical

A = 'WFWorkflowActions'
I = 'WFWorkflowActionIdentifier'
P = 'WFWorkflowActionParameters'
Q = 'WFWorkflowImportQuestions'
DESC = 'AppIntentDescriptor'
STD = 'is.workflow.actions.'
VPN, IF, WIFI, OPEN, STOP, WAIT, NOTE = [
    STD+s for s in ('vpn.set', 'conditional', 'getwifi', 'openurl', 'exit', 'delay', 'notification')]
LC = 'com.kdt.livecontainer'
REFRESH = 'RefreshAllIntent'
LOCAL, PROXY = 'LocalDevVPN', 'Shadowrocket'
NAME = 'LC-Refresh-V3-2'
MATCH = STD+'text.match'
WORK, RESTORE = 'v3-refresh', 'v3-restore'
INPUT = {'Type': 'ExtensionInput', 'VariableName': 'Shortcut Input'}


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'shortcuts:v3:'+label)).upper()


def action(identifier, label, **params):
    return {I: identifier, P: {'UUID': uid(label), **params}}


def intent(bundle, team, name, intent_id, **params):
    descriptor = dict(BundleIdentifier=bundle, TeamIdentifier=team,
                      Name=name, AppIntentIdentifier=intent_id)
    return action(bundle+'.'+intent_id, name+intent_id, **{DESC: descriptor}, **params)


def one(actions, predicate):
    found = [a for a in actions if predicate(a)]
    require(len(found) == 1, 'Missing or ambiguous template')
    return copy.deepcopy(found[0])


def template(wf, name, intent_id):
    a = one(wf[A], lambda x: x[P].get(DESC, {}).get('Name') == name and
            x[P][DESC].get('AppIntentIdentifier') == intent_id)
    check_intent(a)
    return a


def unbound_refresh():
    # Base ID from LiveContainer/LiveContainer xcconfigs/Global.xcconfig.
    # No account-specific suffix or team. Resolution is an on-device test.
    return action(LC+'.'+REFRESH, 'portable-refresh', AppIntentDescriptor={
        'Name':'LiveContainer', 'BundleIdentifier':LC, 'AppIntentIdentifier':REFRESH})


def check_intent(a):
    d = a[P][DESC]
    require(all(isinstance(d.get(k), str) and d[k].strip() for k in
                ('Name','TeamIdentifier','AppIntentIdentifier','BundleIdentifier')),
            'Incomplete intent')
    require(a[I] == d['BundleIdentifier']+'.'+d['AppIntentIdentifier'], 'Intent mismatch')


def refresh(wf):
    a = template(wf, 'LiveContainer', REFRESH)
    d = a[P][DESC]
    require(d['BundleIdentifier'] == LC+'.'+d['TeamIdentifier'], 'Unexpected LC registration')
    require(set(a[P]) == {DESC, 'UUID'}, 'Unreviewed refresh parameters')
    return a


def vpn(wf, title):
    a = one(wf[A], lambda x: x[I] == VPN and x[P].get('WFVPN', {}).get('title') == title)
    require(set(a[P]) == {'UUID', 'WFVPN'}, 'Unreviewed VPN options')
    uuid.UUID(a[P]['WFVPN']['identifier'])
    return a


def empty():
    return {'WFWorkflowMinimumClientVersion': 900, 'WFWorkflowMinimumClientVersionString': '900',
            'WFWorkflowClientVersion': '5114.0.8.3', 'WFWorkflowTypes': ['WFWorkflowTypeShowInSearch'],
            'WFWorkflowIcon': {'WFWorkflowIconStartColor': -2873601, 'WFWorkflowIconGlyphNumber': 61440},
            'WFWorkflowInputContentItemClasses': [], 'WFWorkflowOutputContentItemClasses': [],
            'WFQuickActionSurfaces': [], 'WFWorkflowHasOutputFallback': False,
            'WFWorkflowHasShortcutInputVariables': False, A: [], Q: []}


def notify(label, title, body):
    return action(NOTE, label, WFNotificationActionTitle=title,
                  WFNotificationActionBody=body, WFNotificationActionSound=True)


def branch(label, variable, yes, no=()):
    group = uid('group:'+label)
    def marker(mode, **params):
        return action(IF, label+str(mode), GroupingIdentifier=group,
                      WFControlFlowMode=mode, **params)
    cond = dict(WFCondition=100, WFInput={
        'Type': 'Variable', 'Variable': {'WFSerializationType': 'WFTextTokenAttachment',
                                        'Value': variable}})
    return [marker(0, **cond), *yes, *([marker(1), *no] if no else []), marker(2)]


def wifi_guard(ok, fail):
    get = action(WIFI, 'wifi', WFNetworkDetailsNetwork='Wi-Fi', WFWiFiDetail='Network Name')
    return [get, *branch('network', {'Type':'ActionOutput', 'OutputUUID':get[P]['UUID'],
                        'OutputName':'Network Details'}, ok, fail)]


def public_wifi():
    wf = empty()
    wf[A] = wifi_guard([notify('ok','已读取 Wi-Fi 名称','本次检查未更改 VPN。')],
                       [notify('missing','无法读取 Wi-Fi 名称','请检查连接及快捷指令的定位权限。')])
    validate(wf)
    return wf


def match_input(token):
    require(token in (WORK, RESTORE), 'Not a supported route')
    a = action(MATCH, 'match:'+token, WFMatchTextPattern='^'+token+'$',
               WFMatchTextCaseSensitive=True,
               WFInput={'WFSerializationType':'WFTextTokenString',
                        'Value':{'string':chr(0xfffc),'attachmentsByRange':{'{0, 1}':INPUT}}})
    return a, {'Type':'ActionOutput', 'OutputUUID':a[P]['UUID'], 'OutputName':'Matches'}


def callback():
    error = 'shortcuts://run-shortcut?'+urlencode(dict(name=NAME, input='text', text=RESTORE))
    return 'shortcuts://x-callback-url/run-shortcut?'+urlencode(
        {'name':NAME, 'input':'text', 'text':WORK, 'x-error':error, 'x-cancel':error})


DEFAULT_RECIPE = 'direct'


def validate_direct(wf):
    # Manual starts may not depend on ExtensionInput, URL dispatch or
    # interactive text parameters, even when inherited from a template.
    require(wf.get('WFWorkflowHasShortcutInputVariables') is False and
            'WFWorkflowNoInputBehavior' not in wf, 'Direct entry must not request input')
    expected = [WIFI,IF,VPN,WAIT,None,VPN,NOTE,IF,NOTE,IF]
    require([a[I] if DESC not in a[P] else None for a in wf[A]] == expected,
            'Unexpected action in direct workflow')
    refresh(wf)
    def check(value):
        if isinstance(value, dict):
            for child in value.values():
                check(child)
        elif isinstance(value, list):
            for child in value:
                check(child)
        elif isinstance(value, str):
            require(value not in ('ExtensionInput','Ask','AskEachTime') and
                    'shortcuts://' not in value.lower(), 'Interactive parameter')
    check(wf[A])


def build(source, mode=DEFAULT_RECIPE, ask=False):
    wf = copy.deepcopy(source)
    require(not wf.get(Q), 'Review existing import questions before rearranging actions')
    r = refresh(source)
    if mode == 'B':
        require(not ask, 'B preserves the original')
    elif mode == 'C':
        wf[A] = [r]
    else:
        require(mode in ('D', 'direct', 'full'), 'Unknown recipe')
        local, proxy = [vpn(source,t) for t in (LOCAL, PROXY)] if not ask else [
            action(VPN, t) for t in (LOCAL, PROXY)]
        work = [local, action(WAIT,'settle',WFDelayTime=8), r]
        if mode == 'D':
            wf[A] = [*work, proxy]
        elif mode == 'direct':
            # Keep the native refresh and both VPN actions. No input variable,
            # URL handling, callbacks or recursion in the diagnostic variant.
            wf.pop('WFWorkflowNoInputBehavior', None)
            wf['WFWorkflowHasShortcutInputVariables'] = False
            wf[A] = wifi_guard([
                *work, proxy,
                notify('direct-return','刷新动作已返回',
                       '已请求恢复 Shadowrocket，请核对连接和有效期。')
            ],[notify('direct-missing','未开始续签',
                      '无法读取 Wi-Fi 名称，请检查连接及定位权限。未切换 VPN。')])
        else:
            wf['WFWorkflowHasShortcutInputVariables'] = True
            wf['WFWorkflowInputContentItemClasses'] = ['WFStringContentItem']
            # A missing/renamed target fails before any VPN change. The worker and
            # the restoration callback live in this same shortcut, with no helper.
            dispatch = [action(OPEN,'dispatch',WFInput=callback(),**{'Show-WFInput':True})]
            fail = [notify('missing','未开始续签','无法读取 Wi-Fi 名称，请检查连接和定位权限。未切换 VPN。'),
                    action(STOP,'offline')]
            # iOS showed a red equality operator on ExtensionInput. Use only
            # presence tests and match the two route tokens on nonempty input.
            worker, run_match = match_input(WORK)
            recovery, restore_match = match_input(RESTORE)
            reject = [notify('invalid','未执行续签','无法识别输入，未切换 VPN。'),action(STOP,'invalid-stop')]
            check_restore = [recovery,*branch('restore',restore_match,
                             [action(STD+'nothing','recover')],reject)]
            routed = [worker,
                      *branch('worker',run_match,wifi_guard(work,fail),check_restore),
                      proxy,
                      *branch('status',run_match,
                              [notify('returned','刷新动作已返回','已请求恢复 Shadowrocket。请核对连接、My Apps 和描述文件有效期。')],
                              [notify('failed','流程报错或被取消','续签未确认。已请求恢复 Shadowrocket，请核对连接。')])]
            wf[A] = branch('entry',INPUT,routed,dispatch)
        if ask:
            indices = [i for i,a in enumerate(wf[A]) if a[I] == VPN]
            wf[Q] = [dict(ActionIndex=i, Category='Parameter', ParameterKey='WFVPN',
                          Text='请选择本机的 '+t) for i,t in zip(indices,(LOCAL,PROXY),strict=True)]
    validate(wf)
    if mode == 'direct':
        validate_direct(wf)
    return wf


def public_setup():
    """Build independently of exports. No source or user values accepted."""
    wf = empty()
    wf[A] = wifi_guard([
        action(VPN,'select-local'),
        action(WAIT,'settle',WFDelayTime=8),
        unbound_refresh(),
        action(VPN,'select-proxy'),
        notify('direct-return','刷新动作已返回','已请求恢复 Shadowrocket，请核对连接和有效期。')
    ],[notify('direct-missing','未开始续签','无法读取 Wi-Fi 名称，请检查连接及定位权限。未切换 VPN。')])
    wf[Q] = [
        dict(ActionIndex=2, Category='Parameter', ParameterKey='WFVPN',
             Text='续签前使用哪个 VPN？请选择 LocalDevVPN。'),
        dict(ActionIndex=5, Category='Parameter', ParameterKey='WFVPN',
             Text='续签后恢复哪个 VPN？请选择 Shadowrocket。')]
    validate(wf)
    return wf


def validate_setup(wf):
    require(wf[A][4] == unbound_refresh(), 'Unbound refresh only')
    require([q['ActionIndex'] for q in wf[Q]] == [2,5], 'Missing VPN setup')
    require(all(set(wf[A][i][P]) == {'UUID'} for i in (2,5)), 'Bound VPN')
    require(not wf.get('WFWorkflowHasShortcutInputVariables') and
            'WFWorkflowNoInputBehavior' not in wf, 'Runtime input')
    require(all(k not in canonical(wf) for k in (
        b'TeamIdentifier',b'serverAddress',b'appDescriptor',b'<key>identifier</key>',
        b'ExtensionInput', b'shortcuts://',b'AskEachTime')), 'Private or interactive field')


def validate(wf):
    seen, groups, stack = set(), set(), []
    if any(a.get(I)==LC+'.'+REFRESH for a in wf[A]):
        validate_setup(wf)
    questions = wf.get(Q,[])
    slots = {q['ActionIndex'] for q in questions}
    require(len(slots)==len(questions), 'Duplicate import question')
    for q in questions:
        i = q['ActionIndex']
        require(0 <= i < len(wf[A]) and wf[A][i][I] == VPN and q['ParameterKey']=='WFVPN'
                and q['Category']=='Parameter', 'Bad question target')
    for i,a in enumerate(wf[A]):
        p = a[P]
        ident = a[I]
        u = str(uuid.UUID(p['UUID']))
        require(u not in seen, 'Duplicate UUID')
        require(ident != STD+'runworkflow', 'No local helper allowed')
        if (DESC in p or not ident.startswith(STD)) and a != unbound_refresh():
            check_intent(a)
        if ident == MATCH:
            require(wf['WFWorkflowHasShortcutInputVariables'] and
                    any(a == match_input(t)[0] for t in (WORK, RESTORE)), 'Invalid route matcher')
        if ident == IF:
            g, m = p['GroupingIdentifier'],p['WFControlFlowMode']
            if m == 0:
                require(p.get('WFCondition') == 100 and 'WFConditionalActionString' not in p,
                        'Only presence conditions are supported')
                require(g not in groups, 'Group reused')
                groups.add(g)
                stack.append((g,0))
                v = p['WFInput']['Variable']['Value']
                require((v == INPUT and wf['WFWorkflowHasShortcutInputVariables']) or
                        (v['Type']=='ActionOutput' and str(uuid.UUID(v['OutputUUID'])) in seen),
                        'Dangling input')
            else:
                require(stack and stack[-1][0]==g and stack[-1][1]<m<=2, 'Invalid flow')
                stack.pop()
                if m == 1:
                    stack.append((g,1))
        if ident == VPN:
            require((i in slots) == ('WFVPN' not in p), 'Ambiguous VPN binding')
            if i not in slots:
                uuid.UUID(p['WFVPN']['identifier'])
        if ident == OPEN:
            require(p['WFInput']==callback(), 'Unexpected external URL')
        seen.add(u)
    require(seen and not stack, 'Empty workflow or open condition')
    for fmt in (plistlib.FMT_BINARY,plistlib.FMT_XML):
        require(canonical(plistlib.loads(plistlib.dumps(wf,fmt=fmt)))==canonical(wf),'Roundtrip failed')
