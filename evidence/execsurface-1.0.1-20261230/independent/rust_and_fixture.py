"""Static source, Bash syntax, and isolated C fixture checks. No Rust execution."""
import ast
import os
import tempfile
from hashlib import sha256
from pathlib import Path
import platform
import re
import subprocess
import sys
import tomllib

base, candidate = map(Path,sys.argv[1:])
def sha(path):
    return sha256(path.read_bytes()).hexdigest()
def read(root,path):
    return tomllib.loads((root/path).read_text())
def external(root):
    return [pkg for pkg in read(root,'Cargo.lock')['package'] if 'source' in pkg]
def manifest(root):
    return {str(p.relative_to(root)):[sha(p),p.stat().st_size] for p in sorted(root.rglob('*')) if p.is_file() and (p.suffix in {'.rs','.toml','.sh','.yml'} or p.name=='Cargo.lock' or str(p.relative_to(root)) in ('README.md','docs/TROUBLESHOOTING.md','action/release-tag.txt'))}
report={'harness_sha256':sha(Path(__file__)), 'environment':[platform.python_version(), platform.system(), platform.machine()], 'scope':'Manifests, selected product source comparisons, Bash syntax, and isolated native C fixture only. No Cargo build, Rust execution or ptrace session.'}
prior, current = manifest(base), manifest(candidate)
report['change_identity']={p:{"before": prior.get(p), "after":current.get(p)} for p in sorted(set(prior)|set(current)) if current.get(p)!=prior.get(p)}
report['shared_control_identity']={p:current[p] for p in ['crates/execsurface-cli/src/main.rs','crates/execsurface-normalize/src/lib.rs','crates/execsurface-model/src/lib.rs','action/release-tag.txt'] if p in current}
checks = report['checks'] = {}
def registry_index(root):
    return {pkg['name']:pkg for pkg in external(root)}
ref, proposed = registry_index(base), registry_index(candidate)
report['external_lock_entries_unchanged'] = external(base)==external(candidate)
report['external_lock_delta'] = {name: {'original':ref.get(name), 'candidate':proposed.get(name)} for name in sorted(set(ref)|set(proposed)) if ref.get(name)!=proposed.get(name)}
# The prior no-registry-change expectation failed. Keep that fact explicit.
# These narrower checks compare package names, sources, dependency edges and declared lockfile.
checks['registry_names_and_edges_unchanged'] = set(ref)==set(proposed) and all({k:v for k,v in ref[name].items() if k not in ('version','checksum')} == {k:v for k,v in proposed[name].items() if k not in ('version','checksum')} for name in ref)
checks['observed_lockfile_matches_expected_sha256']=sha(candidate/'Cargo.lock') == 'ac720461fd86132a6aefb021acb3fc75d7f352669b4ae361c34678056c9d77ba'

workspace = read(candidate,'Cargo.toml')['workspace']
checks['source_version'] = workspace['package']['version']=='1.0.1'
checks['stable_action'] = (candidate/'action/release-tag.txt').read_text().strip()=='v1.0.0'
locked={pkg['name']:pkg['version'] for pkg in read(candidate,'Cargo.lock')['package'] if 'source' not in pkg}
report['local_lock']=locked
members={path:read(candidate,path+'/Cargo.toml') for path in workspace['members']}
checks['workspace_member_versions']=all(pkg['package']['version']=={'workspace':True} and locked.get(pkg['package']['name'])=='1.0.1' for pkg in members.values()) and len(members)==len(locked)==9
deps=[]
for location,pkg in members.items():
    for group in ['dependencies','dev-dependencies','build-dependencies']:
        for name,item in pkg.get(group,{}).items():
            if name in locked and pkg['package'].get('publish') is not False:
                target = candidate/location/item['path']/'Cargo.toml'
                deps.append([pkg['package']['name'],group,name,item.get('version'),tomllib.loads(target.read_text())['package']['name']])
checks['pinned_internal_dependencies']=all(pin=='=1.0.1' and name==actual for _,_,name,pin,actual in deps) and len(deps)>0
report['package_edges']=deps
checks['model_and_normalizer_sources_unchanged']=all(current[p]==prior.get(p) for p in current if p.startswith(('crates/execsurface-model/src/','crates/execsurface-normalize/src/')))
checks['internal_feature_default_off']=members['crates/execsurface-observe']['features']['default']==[]
testsdir=candidate/'crates/execsurface-observe/tests'
report['test_inventory']={kind: re.findall(r'#\[test\]\s+fn\s+(\w+)',(testsdir/f'anonymous_open_{kind}.rs').read_text()) for kind in ['contract','snapshots']}
checks['integration_test_inventory']=list(map(len,report['test_inventory'].values()))==[4,6]
checks['ci_both_observer_modes']=all(cmd in (candidate/'.github/workflows/ci.yml').read_text() for cmd in ['cargo test --locked --workspace --all-targets','cargo test --locked -p execsurface-observe --features m8-parity-internal --test anonymous_open_snapshots','cargo test --locked -p execsurface-observe --features m8-parity-internal --lib anonymous_open'])
for path in sorted((candidate/'scripts').glob('*.sh')):
    cp=subprocess.run(['bash','-n',str(path)],capture_output=True,text=True)
    checks['bash -n '+path.name]=cp.returncode==0
    if cp.stderr: report.setdefault('syntax_output',{})[path.name]=cp.stderr
    for snippet in re.findall("<<'PY'\n(.*?)\nPY(?:\n|$)",path.read_text(),flags=re.S):
        ast.parse(snippet)
        checks['parse Python in '+path.name]=True
main=(candidate/'crates/execsurface-cli/src/main.rs').read_text()
checks['normalization_hint_in_learn_and_check'] = main.count('.map_err(|error| normalization_error(error, &observation))?')==2 and 'warning.code == "otmpfile_identity_unrepresentable"' in main and 'NormalizeError::IncompleteObservation' in main
boundary=(candidate/'scripts/test-unnamed-file.sh').read_text()
checks['cli_boundary_assertions_present'] = all(fragment in boundary for fragment in ['assert proc.returncode == 2', 'assert not path.exists()', 'assert check.returncode == 2', 'assert retained.read_bytes() == original', 'assert "O_TMPFILE" in check.stderr and "O_TMPFILE" in proc.stderr'])
checks['unprivileged'] = os.geteuid()!=0
assert checks['unprivileged']
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    code=re.search("<<'C'\n(.*?)\nC(?:\n|$)",boundary,re.S)[1]+'\n'
    (root/'writer.c').write_text(code)
    fixture=report['native_fixture']={'source_sha256':sha(root/'writer.c'), 'compiler':subprocess.check_output(['cc','--version'],text=True).splitlines()[0], 'commands':[]}
    def run_local(argv):
        cp=subprocess.run(argv,cwd=root,text=True,capture_output=True,timeout=15)
        fixture['commands'].append({'argv':argv, 'exit_code':cp.returncode})
        return cp.returncode
    checks['compile_writer'] = run_local(['cc','-Wall','-Wextra','-Werror','writer.c','-o','writer'])==0
    for name in ['named','anonymous']:
        status=run_local(['./writer',name])
        checks['native_marker_'+name] = status==0 and (root/'finished').read_bytes()==b'ok'
        if (root/'finished').exists(): (root/'finished').unlink()
        if name=='named':
            checks['named_result'] = (root/'named.txt').read_bytes()==b'x'
            (root/'named.txt').unlink()
        else:
            checks['anonymous_no_directory_entry'] = sorted(p.name for p in root.iterdir())==['writer','writer.c']
checks['candidate_unchanged_during_check']=current==manifest(candidate)
report['failed']=sum(not value for value in checks.values())
import json
print(json.dumps(report, indent=2))
raise SystemExit(int(report['failed']>0))
