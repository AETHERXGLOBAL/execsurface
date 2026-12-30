#!/usr/bin/env python3
"""Run the packaged-instructions shell in a disposable workspace with a controlled Cargo/Git boundary."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import yaml

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
p.add_argument("identity", type=Path)
o = p.parse_args()
identity = json.loads(o.identity.read_bytes())
head = identity["source"]
sha256 = lambda b: hashlib.sha256(b).hexdigest()


def verified(path):
    data = (o.source / path).read_bytes()
    git = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if identity["blobs"][str(path)] != git:
        raise ValueError("source mismatch for " + str(path))
    return data


workflow = yaml.load(verified(".github/workflows/v1-release-arming.yml"), Loader=yaml.BaseLoader)
steps = workflow["jobs"]["packaging-preflight"]["steps"]
[block] = [s["run"] for s in steps if "verify_archive" in s.get("run", "")]
registrar = ".github/scripts/check_patch_registry.py"
manifests = sorted(s for s in identity["blobs"] if s.startswith("crates/") and s.endswith("/Cargo.toml"))
if len(manifests) != 8:
    raise ValueError("expected eight inputs")
prefix = "execsurface-model-1.0.1"
files = {
    ".cargo_vcs_info.json":json.dumps({"git":{"sha1":head},"path_in_vcs":"crates/execsurface-model"}).encode(),
    "Cargo.toml":b'[package]\nname="execsurface-model"\nversion="1.0.1"\nreadme="CRATE_README.md"\n',
    "Cargo.toml.orig":verified("crates/execsurface-model/Cargo.toml"),
    "CRATE_README.md":verified("CRATE_README.md"),
}
for path in identity["blobs"]:
    if path.startswith("crates/execsurface-model/src/") and path.endswith(".rs"):
        files[path.removeprefix("crates/execsurface-model/")] = verified(path)


def make_archive(edited):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        for name, data in files.items():
            if edited and name == "CRATE_README.md":
                data = data.replace(b"=1.0.1", b"=1.0.0")
            info = tarfile.TarInfo(prefix + "/" + name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buf.getvalue()


results = []
with tempfile.TemporaryDirectory() as dirname:
    cwd = Path(dirname)
    for relative in [registrar, "CRATE_README.md", "README.md", *manifests,
                     *[x for x in identity["blobs"] if x.startswith("crates/execsurface-model/src/")]]:
        path = cwd / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(verified(relative))
    (cwd / "bin").mkdir()
    (cwd / "check.sh").write_text(block)
    (cwd / "bin/cargo").write_text("""#!/bin/sh
set -eu
case "$*" in
  'package -p execsurface-model --locked')
    mkdir -p "$CARGO_TARGET_DIR/package"
    if [ -f model.crate ]; then cp model.crate "$CARGO_TARGET_DIR/package/execsurface-model-1.0.1.crate"; fi ;;
  'metadata --no-deps --format-version 1') cat metadata.json ;;
  *) exit 92 ;;
esac
""")
    (cwd / "bin/git").write_text('#!/bin/sh\n[ "$*" = "rev-parse HEAD" ] || exit 93\necho ' + head + '\n')
    for name in ("cargo","git"):
        (cwd / "bin" / name).chmod(0o755)
    cases = [("matching",None,""), *[("wrong metadata",s,"AssertionError") for s in manifests],
             ("omitted publishable component",None,"AssertionError"),
             ("missing model archive",None,"FileNotFoundError"),
             ("stale model document",None,"packaged README")]
    for i,(label,target,expected) in enumerate(cases):
        packages = []
        for manifest in manifests:
            name = tomllib.loads(verified(manifest).decode())["package"]["name"]
            readme = "../../README.md" if manifest == target else "../../CRATE_README.md"
            packages.append(dict(name=name,manifest_path=str(cwd / manifest),publish=None,readme=readme))
        if label == "omitted publishable component":
            packages.pop()
        (cwd / "metadata.json").write_text(json.dumps(dict(packages=packages)))
        generated = cwd / "model.crate"
        if label == "missing model archive":
            generated.unlink(missing_ok=True)
        else:
            generated.write_bytes(make_archive(label=="stale model document"))
        env = dict(PATH=str(cwd / "bin")+os.pathsep+os.environ["PATH"],HOME=dirname,
                   RUNNER_TEMP=str(cwd / ("run"+str(i))),LC_ALL="C.UTF-8",PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(["bash","check.sh"],cwd=cwd,env=env,capture_output=True,text=True,timeout=10)
        proof = "PASS 8 package README bindings and exact local package inspection" in proc.stdout
        observed = proc.stderr.strip().replace(dirname,"<tmp>").splitlines()
        ok = (proc.returncode == 1 and expected in proc.stderr and not proof if expected
              else proc.returncode == 0 and proof and "VERIFIED execsurface-model 1.0.1" in proc.stdout)
        results.append(dict(case=label,target=target,rc=proc.returncode,expected=expected or "PASS",
                            observed=observed[-1] if observed else ("PASS" if proof else "no evidence"),
                            result="PASS" if ok else "FAIL"))
ok = all(r["result"] == "PASS" for r in results)
print(json.dumps(dict(status="PASS" if ok else "FAIL",tested_source=head,results=results,
                      scope="Arming shell and verifier from reviewed blobs. Offline metadata, model archive and Git HEAD.",
                      argv=["bash","check.sh"],shell_sha256=sha256(block.encode()),
                      python=platform.python_version(),pyyaml=yaml.__version__,
                      integrity={f.name:sha256(f.read_bytes()) for f in [
                          Path(__file__),o.identity,Path(__file__).with_name("BINDING_ADDENDUM.md")]}),indent=2))
sys.exit(0 if ok else 1)
