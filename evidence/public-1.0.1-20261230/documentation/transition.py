"""Offline fixture for workflow gates. Run from the parent of arm-ex and arm-ex-base.
Requires Python 3, PyYAML, Git, Bash, jq and a read-only ancillary source cache in this folder.
Only the local temporary repo receives Git writes. The published source's pinned SHA
is replaced by a generated fixture SHA for positive cases. The unchanged pin must
reject the synthetic repository. No Cargo or GitHub operation is performed.
"""
import json
from pathlib import Path
location = Path('arm-ex-verification').resolve()
raw = json.loads((location/'source.json').read_text())
import ast, json, os, pathlib, re, shutil, subprocess, tempfile, yaml
from pathlib import Path
src=Path('arm-ex').resolve()
base=Path('arm-ex-base').resolve()
verified='e70169b959f2163715090c371335fa6c5591e3e4'
n=0
def run(args,cwd,**kw):
    return subprocess.run(args,cwd=cwd,check=True,capture_output=True,text=True,**kw).stdout.strip()
def git(cwd,*args):return run(['git',*args],cwd)
def put(root,p,content):
    f=root/p
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(content)
def commit(root, label):
    git(root,'add','-A')
    git(root,'commit','--quiet','-m',label)
    return git(root,'rev-parse','HEAD')
def steps(name,job):return yaml.safe_load((src/'.github/workflows'/(name+'.yml')).read_text())['jobs'][job]['steps']
def declared(name,job,match):
    matches=[s['run'] for s in steps(name,job) if match in s.get('name','')]
    assert len(matches)==1, (name,job,match)
    return matches[0]
arm='v1-release-arming'
rc='v1-rc1-internal-qualification'
r1='v1-r1-release-control-plane'
checks={
    'arm-contract':declared(arm,'request-contract','Validate stable request'),
    'arm-record':declared(arm,'request-contract','Check both bounded'),
    'arm-live':declared(arm,'request-contract','Prove stable refs'),
    'arm-rules':declared(arm,'immutable-tag-governance','Read live GitHub'),
    'rc-contract':declared(rc,'iq2-destruction-round-a','Prove patch'),
    'rc-live':declared(rc,'iq2-destruction-round-a','Prove published'),
    'rc-iq6':declared(rc,'iq6-tag-governance','Re-read repository'),
    'rc-iq8':declared(rc,'iq8-destruction-round-b','Re-prove published'),
    'r1-record':declared(r1,'synthetic-v1-dry-contract','Bind the authorized'),
    'r1-live':declared(r1,'no-v1-side-effects','Prove published'),
    'r1-synthetic-alpha':declared(r1,'synthetic-v1-dry-contract','Classify current Alpha'),
    'r1-synthetic-v1':declared(r1,'synthetic-v1-dry-contract','Classify synthetic'),
    'r1-wrong-channel':declared(r1,'synthetic-v1-dry-contract','Reject synthetic'),
}
def check(label,names,want=True,fixture_sha=True,**environ):
    global n
    for name in names:
        script=checks[name]
        if fixture_sha:script=script.replace(verified,old)
        result=subprocess.run(['bash','-euo','pipefail','-c',script],cwd=client,env={**env,**environ},text=True,capture_output=True)
        if (result.returncode==0)!=want:
            print('UNEXPECTED',label,name,result.returncode,result.stdout,result.stderr)
            raise AssertionError
        n+=1
    print('PASS',label,'accepted' if want else 'rejected',','.join(names))
with tempfile.TemporaryDirectory(prefix='ex-arm-gate-') as d:
    tmp=Path(d)
    remote=tmp/'remote'
    client=tmp/'client'
    bin=tmp/'bin'
    bin.mkdir()
    env={**os.environ,'GITHUB_REPOSITORY':'AETHERXGLOBAL/execsurface','RUNNER_TEMP':d,'PATH':str(bin)+':'+os.environ['PATH']}
    put(bin,'cargo',"""#!/usr/bin/env bash
set -eu
test "$1" = metadata
printf '%s\\n' '{"packages":[{"name":"execsurface","version":"1.0.1"}]}'
""")
    put(bin,'gh',"""#!/usr/bin/env python3
import sys,json,os
args=sys.argv[1:]
if args[:2]==['release','view']:
 print(json.dumps({'tagName':args[2],'isDraft':os.getenv('DRAFT')==args[2],'isPrerelease':os.getenv('PRERELEASE')==args[2]}))
elif args[0]=='api' and args[1].endswith('/rulesets'):print('24717518')
elif args[0]=='api' and args[1].endswith('/rulesets/24717518'):
 print(json.dumps({'id':24717518,'target':'tag','enforcement':'active','conditions':{'ref_name':{'include':[os.getenv('TAG_PATTERN','refs/tags/v1.*')],'exclude':[]}},'rules':[{'type':'deletion'},{'type':'update'}],'bypass_actors':[],'current_user_can_bypass':'never'}))
else:sys.exit(2)
""")
    for p in bin.iterdir():p.chmod(0o700)
    git(tmp,'init','--quiet','-b','main',str(remote))
    git(remote,'config','user.name','Local test fixture')
    git(remote,'config','user.email','fixture@example.invalid')
    for p in ['.release/release-request.json','action/release-tag.txt']:put(remote,p,(base/p).read_text())
    put(remote,'Cargo.toml',raw['Cargo.toml'].replace('1.0.1','1.0.0'))
    old=commit(remote,'historical fixture')
    for tag in ['v1','v1.0.0']:git(remote,'tag','-a',tag,'-m',tag)
    for p,c in raw.items():put(remote,p,c)
    for p in ['.release/release-request.json','action/release-tag.txt']:put(remote,p,(src/p).read_text())
    note='docs/releases/v1.0.1.md'
    decision='docs/release/V1_0_1_RELEASE_DECISION.md'
    pending='PUBLICATION PENDING'
    published='PUBLISHED STABLE RELEASE — INTERNALLY QUALIFIED BOUNDED'
    if (src/note).exists() and (src/decision).exists():
        for p in [note,decision,'README.md','docs/STATUS.md']:
            if (src/p).exists():put(remote,p,(src/p).read_text())
        print('Using staged candidate records.')
    else:
        put(remote,note,'# ExecSurface v1.0.1\n'+pending+'\nIndependent external validation is not claimed.\n')
        put(remote,decision,'RELEASE_V1_0_1_AUTHORIZED_BOUNDED\n')
        print('Using synthetic candidate records.')
    candidate=commit(remote,'revision 3')
    git(tmp,'clone','-q',str(remote),str(client))
    print(run(['bash','scripts/test-public-v1.sh'],client))
    check('pending v1.0.0',checks)
    live=['arm-live','rc-live','r1-live']
    check('original pinned SHA rejects unrelated fixture',live,False,False)
    check('draft historical release',['arm-live'],False,DRAFT='v1.0.0')
    check('protection for previous only',['arm-rules','rc-iq6'],False,TAG_PATTERN='refs/tags/v1.0.0')
    def mutate(path,content,names,label):
        before=(client/path).read_text()
        put(client,path,content)
        check(label,names,False)
        put(client,path,before)
    records=['arm-record','r1-record','rc-contract']
    mutate(note,published+'\nIndependent external validation is not claimed.\n',live,'premature publication')
    mutate(note,(client/note).read_text()+published+'\n',['arm-live','r1-record','rc-contract'],'ambiguous notes')
    mutate(decision,'\n',records,'missing patch authorization')
    mutate('docs/releases/v1.0.0.md','\n',records,'missing old evidence')
    mutate('docs/STATUS.md',raw['docs/STATUS.md'].replace('v1.0.0','v1.0.1'),live+['rc-iq6','rc-iq8'],'stale current status')
    mutate('action/release-tag.txt','v1.0.0\n',['arm-contract','r1-record','rc-contract'],'stale Action pin')
    request=(client/'.release/release-request.json').read_text()
    mutate('.release/release-request.json',request.replace('3','2'),['arm-contract','r1-record','rc-contract'],'stale revision')
    mutate('.release/release-request.json',request.replace('3','30'),['arm-contract','r1-record','rc-contract'],'revision prefix')
    mutate('.release/release-request.json',request.replace('"request_revision": 3','"request_revision": 2, "request_revision": 3'),['arm-contract','r1-record','rc-contract'],'duplicate key')
    mutate('.release/release-request.json',request.replace('"request_revision": 3','"spurious": true, "request_revision": 3'),['arm-contract','r1-record','rc-contract'],'unapproved key')
    mutate('action/release-tag.txt','v1.0.1\\n\\n'.replace('\\n','\n'),['arm-contract','r1-record','rc-contract'],'extra pin newline')
    git(remote,'tag','-a','v1.0.1','-m','v1.0.1')
    check('already allocated candidate',['arm-live'],False)
    git(remote,'tag','-f','-a','v1','-m','new')
    check('channel moved ahead of docs',live+['rc-iq6','rc-iq8'],False)
    for p in Path('ex-docs').rglob('*.md'):
        put(remote,p.relative_to('ex-docs'),p.read_text())
    print('Using actual post-release documentation template, with empty production fields.')
    commit(remote,'fixture metadata')
    git(client,'pull','--quiet','--ff-only')
    check('published v1.0.1',checks)
    check('prerelease patch',['arm-live'],False,PRERELEASE='v1.0.1')
    git(remote,'tag','-f','v1.0.1',old)
    check('moving and immutable disagree',live+['rc-iq6','rc-iq8'],False)
    git(remote,'tag','-f','v1.0.1',candidate)
    git(remote,'tag','-d','v1')
    check('missing remote moving tag despite local tag',live+['rc-iq6','rc-iq8'],False)
    print('PASS',n,'local fixture assertions. Disposable local Git tags and simulated metadata and GitHub CLI. No remote writes.')

