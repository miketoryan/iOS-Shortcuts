"""Build, sign and compare. No access to a private sample on the public path."""
import argparse
import os
import pathlib
import plistlib
import subprocess
import sys
import tempfile
from archive import decode, compare, require
from builder import (A, I, P, Q, NAME, VPN, LOCAL, PROXY, LC, REFRESH,
                     DEFAULT_RECIPE, build, empty, action, intent, uid, public_wifi, public_setup, validate)

ROOT = pathlib.Path(__file__).resolve().parents[1]
PUBLIC = {'WiFi-Check-V3': public_wifi, 'LC-Refresh-Setup-V3':public_setup}
PRIVATE = {'B':'LC-V3-B','C':'LC-V3-C','D':'LC-V3-D','full':NAME,'direct':'LC-Refresh-V3-1'}


def synthetic():
    sample = empty()
    sample[A] = [intent(LC+'.TESTTEAM00','TESTTEAM00','LiveContainer',REFRESH)]
    for t in (LOCAL, PROXY):
        sample[A].append(action(VPN,t,WFVPN={'title':t, 'identifier':uid('fake:'+t)}))
    return sample


def sign(wf, name, native=False):
    validate(wf)
    with tempfile.TemporaryDirectory() as d:
        src, dst = [pathlib.Path(d)/s/(name+'.shortcut') for s in ('src','out')]
        src.parent.mkdir()
        dst.parent.mkdir()
        src.write_bytes(plistlib.dumps(wf,fmt=plistlib.FMT_BINARY,sort_keys=False))
        if native:
            cmd = ['shortcuts','sign','--mode','anyone','--input',str(src),'--output',str(dst)]
        else:
            cmd = [sys.executable,str(ROOT/'sign_hubsign.py'),'--input',str(src),
                   '--output',str(dst),'--name',name]
        subprocess.run(cmd,check=True,timeout=90)
        data = dst.read_bytes()
        versions = compare(wf, data)
        print(name, 'verified workflow contents, version changed:', versions[0]!=versions[1])
        return data


def release(name, data, out):
    require(name in PUBLIC, 'Private file refused')
    compare(PUBLIC[name](),data)
    out.mkdir(parents=True,exist_ok=True)
    (out/(name+'.shortcut')).write_bytes(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('target',choices=['public','probe','private','check'])
    parser.add_argument('--source',type=pathlib.Path)
    parser.add_argument('--out',type=pathlib.Path)
    parser.add_argument('--recipe',choices=PRIVATE,default=DEFAULT_RECIPE)
    parser.add_argument('--ask-vpn',action='store_true')
    parser.add_argument('--native',action='store_true')
    parser.add_argument('--authorized',action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    if args.target == 'private':
        require(args.authorized and args.source and args.out and not os.getenv('CI'),
                'Private signing needs consent, a source and a private output outside CI')
        for path in [args.source,args.out]:
            require(not path.resolve().is_relative_to(ROOT),'Keep private files outside checkout')
        wf = build(decode(args.source.read_bytes()),args.recipe,args.ask_vpn)
        name = PRIVATE[args.recipe]
        args.out.mkdir(parents=True,exist_ok=True)
        dst = args.out/(name+'.shortcut')
        require(not dst.exists(), 'Destination exists')
        data = sign(wf,name,args.native)
        with dst.open('xb') as f:
            f.write(data)
        return
    require(not args.source and not args.ask_vpn, 'No sample accepted')
    if args.target == 'probe':
        sign(build(synthetic()),'V3-Synthetic',args.native)
        return
    require(args.out,'Output directory required')
    for name, factory in PUBLIC.items():
        if args.target == 'check':
            compare(factory(),(args.out/(name+'.shortcut')).read_bytes())
        else:
            release(name,sign(factory(),name,args.native),args.out)


if __name__ == '__main__':
    main()
