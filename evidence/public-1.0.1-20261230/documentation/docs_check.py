"""Exercise post-publication documentation against current contract guards.
These are local assertions with the release pins, not network checks.
"""
import ast,hashlib,json,os,pathlib,posixpath,re,subprocess,yaml
from pathlib import Path
out=Path('ex-docs-verification')
src=Path('ex-docs')
base=Path('ex-docs-base')
paths=set(json.loads((out/'paths.json').read_text()))
refs=json.loads((out/'originals.json').read_text())
docs={p.relative_to(src).as_posix():p.read_text() for p in src.rglob('*') if p.is_file()}
note='docs/releases/v1.0.1.md'
assert set(docs)==set(refs)|{note}
assert (base/note).read_bytes()==(Path('arm-ex')/note).read_bytes()
for p,sha in refs.items():
    b=base/p
    assert subprocess.check_output(['git','hash-object',str(b)],text=True).strip()==sha,p
    assert (src/p).read_bytes()!=b.read_bytes(),p
print('PASS',len(refs),'exact source blobs + unchanged arming-note original')
links=anchors=shell=yml=0
for name,content in docs.items():
    for language,script in re.findall(r'^```(\w*)\n(.*?)^```',content,flags=re.M|re.S):
        if language in {'sh','bash'}:
            subprocess.run(['bash','-n'],input=script,text=True,check=True)
            shell+=1
        if language in {'yaml','yml'}:
            yaml.load(script, Loader=yaml.BaseLoader)
            yml+=1
    for url in re.findall(r'\]\(([^)]+)\)',content):
        if url.startswith(('https://','http://')):continue
        path,_,frag=url.partition('#')
        target=posixpath.normpath(posixpath.join(posixpath.dirname(name),path)) if path else name
        assert target in docs or target in paths,(name,url,target)
        links+=1
        if frag:
            headings=re.findall(r'^#+ (.+)$',docs[target],flags=re.M)
            slugs={re.sub(r'[^a-z0-9 -]','',h.lower()).replace(' ','-') for h in headings}
            assert frag in slugs,(name,url,target,slugs)
            anchors+=1
print('PASS',links,'repository links including',anchors,'section targets,',shell,'Bash snippets,',yml,'YAML snippets')
status=docs['docs/STATUS.md']
readme=docs['README.md']
action=docs['docs/GITHUB_ACTION.md']
quick=docs['docs/QUICKSTART_5_MIN.md']
assert readme.count('Current stable release:')==1 and 'Current stable release:** **v1.0.1**' in readme
assert 'status-Stable%20v1.0' in readme and 'status-Final%20Supported%20Alpha' not in readme
for needle in ['pathname access attempts,','observed execution-surface drift under its recorded observer and policy','Incomplete evidence cannot silently become PASS.','eBPF/BPF-LSM work remains research-only/non-default']:assert needle in readme,needle
assert status.count('Public release:')==1 and '- Public release: `v1.0.1`' in status.splitlines()
for needle in [note,'Previous public Alpha `v0.1.0-alpha.6` remains immutable','Alpha.5 also remains immutable historical evidence','37771109825','37771295572','6892dc54e6f3f842cfecffa77ae0814c9e30aec219f2251c7c39a9f19f02ca7b']:assert needle in status,needle
assert 'The current stable Action channel is:' in action and 'AETHERXGLOBAL/execsurface@v1.0.1' in action
for needle in ['EXECSURFACE_BASELINE_DIGEST','EXECSURFACE_POLICY_SHA256','execsurface init','copy-paste']:assert needle in quick,needle
for needle in ['PUBLISHED STABLE RELEASE — INTERNALLY QUALIFIED BOUNDED','Independent external validation is not claimed']:assert needle in docs[note]
assert 'PUBLICATION PENDING' not in docs[note]
for d in [docs[note],status,readme]:
    for forbidden in ['independently validated','externally certified','proven in production','industry validated','universally production-ready']:
        assert forbidden not in d.lower(),forbidden
for filename in ['v1_stable_contract.rs','v1_internal_destruction_b.rs']:
    folder='arm-ex' if filename.startswith('v1_internal') else 'ex-work'
    tests=Path(folder,'crates/execsurface-cli/tests',filename).read_text()
    for obj,text in re.findall(r'(compatibility|support)\.contains\("([^"]+)"\)',tests):
        p='docs/COMPATIBILITY.md' if obj=='compatibility' else 'docs/SUPPORT_POLICY.md'
        assert text in docs[p],(p,text)
for p,t in docs.items():
    assert '1.0.1 is under qualification' not in t and '1.0.1 source candidate' not in t
    assert 'PUBLICATION PENDING' not in t
    if 'FINAL_' in t:assert p=='docs/STATUS.md',p
    for line in t.splitlines():
        if 'cargo install execsurface --version ' in line:assert '=1.0.1' in line,(p,line)
assert not any("FINAL_" in t for t in docs.values())
for pin in ['7c6ff9324b7277d12ee7fd7f813150faea45c84a','52709172156','163134253066','3d79096a9de7f115fe5e7620bbd128a7a63fea6f80f01b879c15923ce4c86ad7','https://github.com/AETHERXGLOBAL/execsurface/attestations/88798249']:
    assert pin in status,pin
mark='## v1.0.0 — 2026-10-08'
assert docs['CHANGELOG.md'].split(mark)[1]==(base/'CHANGELOG.md').read_text().split(mark)[1]
print('PASS publication, historical, compatibility, custody, maturity and adversarial README guards')
print('PASS exact source, job and attestation pins present in documentation')
for p in [note,'docs/STATUS.md','README.md','docs/GITHUB_ACTION.md']:
    print(hashlib.sha256((src/p).read_bytes()).hexdigest(),p)
