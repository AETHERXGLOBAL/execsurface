"""Parse the proposed release DAG and exercise its explicit conditions as boolean formulae.
This is not a GitHub Actions runner. No external commands are executed except local Bash syntax checks.
"""
import ast, itertools, re, yaml
from pathlib import Path
from subprocess import run
root=Path('arm-ex')
flow=root/'.github/workflows'
release=(flow/'release.yml').read_text()
publish=(flow/'publish-crates.yml').read_text()
jobs=yaml.load(release, Loader=yaml.BaseLoader)['jobs']
registry=yaml.load(publish, Loader=yaml.BaseLoader)
assert set(registry['on'])=={'workflow_call'}
assert 'gh workflow run publish-crates.yml' not in release and '--clobber' not in release
assert 'git tag -fa "$STABLE_CHANNEL"' in release and '--force-with-lease=' in release
assert 'ref: ${{ needs.release.outputs.stable-channel }}' in release
assert 'if [[ "$IS_PRERELEASE" == "true" ]]' in release
assert 'cargo publish -p execsurface-model --locked --dry-run' in publish
assert 'cargo install execsurface --version "=$version" --locked' in publish
crates=['execsurface-'+x for x in ['model','observe','normalize','baseline','diff','policy','report']]+['execsurface']
assert [l.strip() for l in publish.splitlines() if l.strip().startswith('publish_one ')]==['publish_one '+n for n in crates]
print('PASS registry workflow is synchronous, all eight commands ordered, dry-run and exact install retained')
proofs=['release','binary-consumer','cargo-tag-consumer','immutable-action-consumer']
promotion=proofs+['publish-crates']
expected={'publish-crates':proofs,'promote-stable':promotion,'stable-action-consumer':['release','promote-stable'],'publish-alpha-crates':['release','stable-action-consumer']}
for n,needs in expected.items():
    assert jobs[n]['needs']==needs
    assert 'needs: ['+', '.join(needs)+']' in release.split('\n  '+n+':\n')[1].split('\n\n  ',1)[0]
    if n.startswith('publish-'):assert jobs[n]['uses']=='./.github/workflows/publish-crates.yml'
for job in ['immutable-action-consumer','stable-action-consumer']:
    chunk=release.split('\n  '+job+':\n')[1].split('\n  publish-',1)[0]
    for verdict in ['pass','review','block','error']:
        assert ('id: '+verdict+'\n') in chunk
        assert ('test "$'+verdict.upper()+'_VERDICT" = "'+verdict+'"') in chunk
    for v in ['BLOCK','ERROR']:assert 'test "$'+v+'_OUTCOME" = "failure"' in chunk
print('PASS immutable and moving Action source checks contain PASS, REVIEW, BLOCK, ERROR and both failure outcomes')

def predicate(name):
    condition=jobs[name]['if'].strip()
    assert condition.startswith('${{') and condition.endswith('}}')
    condition=condition[3:-2].strip().replace('!cancelled()', 'not_cancelled').replace('&&',' and ').replace('||',' or ')
    condition=condition.replace('needs.release.outputs.is-prerelease','pre')
    condition=re.sub(r'needs\.([a-z-]+)\.result',lambda m:m[1].replace('-','_'),condition)
    e=ast.parse('('+condition+')',mode='eval').body
    def calc(e,env):
        if isinstance(e,ast.Name):return env[e.id]
        if isinstance(e,ast.Constant):return e.value
        if isinstance(e,ast.Compare) and len(e.ops)==1 and isinstance(e.ops[0],ast.Eq):
            return calc(e.left,env)==calc(e.comparators[0],env)
        if isinstance(e,ast.BoolOp) and isinstance(e.op,(ast.And,ast.Or)):
            op=all if isinstance(e.op,ast.And) else any
            return op(calc(child,env) for child in e.values)
        raise ValueError(ast.dump(e))
    return lambda env:calc(e,env)

for job,needs in expected.items():
    matches=predicate(job)
    samples=approved=0
    for outcome in itertools.product(['success','failure','cancelled','skipped'],repeat=len(needs)):
        success=all(x=='success' for x in outcome)
        for pre,active in itertools.product(['true','false',''],[True,False]):
            env={'pre':pre,'not_cancelled':active,**{k.replace('-','_'):v for k,v in zip(needs,outcome)}}
            ok=matches(env)
            if job=='publish-crates':
                # This one predicate uses the implicit success() guard. Inspect its explicit classifier only.
                wanted=pre=='false'
            elif job=='promote-stable':
                wanted=active and all(x=='success' for x in outcome[:-1]) and ((pre=='false' and outcome[-1]=='success') or (pre=='true' and outcome[-1]=='skipped'))
            elif job=='stable-action-consumer':wanted=active and success
            else:wanted=active and success and pre=='true'
            assert wanted==ok,(job,env,ok,wanted)
            samples+=1
            approved+=int(ok)
    print('PASS',job,'explicit condition',samples,'cases tested,',approved,'true')

for p in sorted(flow.glob('*.yml')):
    d=yaml.load(p.read_text(), Loader=yaml.BaseLoader)
    for job in d['jobs'].values():
        for step in job.get('steps',[]):
            s=step.get('run','')
            if not s:continue
            run(['bash','-n'],input=s,text=True,check=True)
            for code in re.findall(r"<<'PY'\n(.*?)\nPY(?:\n|$)",s,re.S):ast.parse(code)
    print('PASS YAML and shell/Python syntax',p)
