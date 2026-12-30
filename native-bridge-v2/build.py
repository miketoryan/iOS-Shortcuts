#!/usr/bin/env python3
"""Build a manual LiveContainer refresh orchestrator, with a local App Intent helper."""
import argparse
import copy
import pathlib
import plistlib
import uuid

KEY = 'WFWorkflowActions'
ID = 'WFWorkflowActionIdentifier'
P = 'WFWorkflowActionParameters'
VPN = 'is.workflow.actions.vpn.set'
RUN = 'is.workflow.actions.runworkflow'
DELAY = 'is.workflow.actions.delay'
NOTICE = 'is.workflow.actions.notification'
HELPER = 'LC-Refresh-Core'

def action(ident, **params):
    return {ID: ident, P: {**params, 'UUID': str(uuid.uuid4()).upper()}}

def vpn(sample, title):
    matches = [a for a in sample[KEY] if a[ID] == VPN and a[P].get('WFVPN', {}).get('title') == title]
    if len(matches) != 1:
        raise ValueError('Expected exactly one VPN action for ' + title)
    return copy.deepcopy(matches[0])

def public_sample():
    # No real device, account, certificate or VPN configuration identifiers.
    # The owner must select the actual VPN profiles after importing if not resolved.
    return {
        'WFWorkflowMinimumClientVersion': 900,
        'WFWorkflowMinimumClientVersionString': '900',
        'WFWorkflowIcon': {'WFWorkflowIconStartColor': -2873601, 'WFWorkflowIconGlyphNumber': 61440},
        'WFWorkflowClientVersion': '5114.0.8.3',
        'WFWorkflowHasOutputFallback': False,
        'WFWorkflowOutputContentItemClasses': [],
        'WFWorkflowInputContentItemClasses': [],
        'WFWorkflowImportQuestions': [],
        'WFWorkflowTypes': ['WFWorkflowTypeShowInSearch'],
        'WFQuickActionSurfaces': [],
        'WFWorkflowHasShortcutInputVariables': False,
        KEY: [action(VPN, WFVPN={'title': name}) for name in ('LocalDevVPN', 'Shadowrocket')],
    }

def build(sample, helper=HELPER):
    if not helper.strip():
        raise ValueError('Empty helper name')
    out = copy.deepcopy(sample)
    out[KEY] = [
        vpn(sample, 'LocalDevVPN'),
        action(DELAY, WFDelayTime=8),
        action(RUN, WFWorkflowName=helper, WFWorkflow={'workflowName': helper, 'isSelf': False}),
        action(DELAY, WFDelayTime=2),
        vpn(sample, 'Shadowrocket'),
        action(NOTICE, WFNotificationActionTitle='续签流程已返回',
               WFNotificationActionBody='请核对有效期及 Shadowrocket 连接。', WFNotificationActionSound=True),
    ]
    validate(out, sample, helper)
    return out

def validate(out, sample, helper=HELPER):
    a = out[KEY]
    if [x[ID] for x in a] != [VPN, DELAY, RUN, DELAY, VPN, NOTICE]:
        raise ValueError('Unexpected action order')
    if any('AppIntentDescriptor' in x[P] for x in a):
        raise ValueError('Unexpected third-party action')
    if a[0] != vpn(sample, 'LocalDevVPN') or a[4] != vpn(sample, 'Shadowrocket'):
        raise ValueError('VPN metadata not preserved')
    if a[2][P]['WFWorkflow'] != {'workflowName': helper, 'isSelf': False}:
        raise ValueError('Incorrect helper')
    if len({x[P]['UUID'] for x in a}) != len(a):
        raise ValueError('Duplicate action UUID')
    if plistlib.loads(plistlib.dumps(out, fmt=plistlib.FMT_BINARY)) != out:
        raise ValueError('Plist round trip failed')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--local-plist', type=pathlib.Path, help='Optional PRIVATE decoded native sample. Never commit or send it to a public signer.')
    p.add_argument('--output', required=True, type=pathlib.Path)
    p.add_argument('--helper', default=HELPER)
    a = p.parse_args()
    sample = plistlib.loads(a.local_plist.read_bytes()) if a.local_plist else public_sample()
    result = build(sample, a.helper)
    if not a.local_plist:
        for x in (result[KEY][0], result[KEY][4]):
            if set(x[P]['WFVPN']) != {'title'}:
                raise ValueError('Public build contains private VPN metadata')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('xb') as f:
        plistlib.dump(result, f, fmt=plistlib.FMT_BINARY, sort_keys=False)
    print('PASS: six native actions; unsigned; requires on-device setup and acceptance.')

if __name__ == '__main__':
    main()
