#!/usr/bin/env python3
"""Exercise exact release request and selector checks using offline Cargo metadata."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import tomllib
import yaml

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
p.add_argument("identity", type=Path)
o = p.parse_args()
source = o.source.resolve()
identity = json.loads(o.identity.read_bytes())
sha256 = lambda b: hashlib.sha256(b).hexdigest()


def verified(path):
    data = (source / path).read_bytes()
    git = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if identity["blobs"][path] != git:
        raise ValueError("source mismatch for " + path)
    return data


workflow = yaml.load(verified(".github/workflows/v1-release-arming.yml"), Loader=yaml.BaseLoader)
steps = workflow["jobs"]["request-contract"]["steps"]
blocks = [s["run"] for s in steps if "validate-request" in s.get("run", "")]
if len(blocks) != 1:
    raise ValueError("request gate cannot be selected unambiguously")
block = blocks[0]
version = tomllib.loads(verified("Cargo.toml").decode())["workspace"]["package"]["version"]
request = verified(".release/release-request.json")
selector = verified("action/release-tag.txt")
classifier = ".github/scripts/release_contract.py"
data = json.loads(request)
if version != "1.0.1" or selector != b"v1.0.1\n":
    raise ValueError("wrong package version or selector")

mutations = [
    ("pristine", request, selector, 0),
    ("stale selector", request, b"v1.0.0\n", 1),
    ("selector with additional newline", request, selector + b"\n", 1),
    ("wrong revision", json.dumps({**data, "request_revision": 2}).encode(), selector, 1),
    ("extra request field", json.dumps({**data, "other": "unused"}).encode(), selector, 1),
    ("duplicate conflicting tag", request.replace(b"{", b'{"tag":"v1.0.0",', 1), selector, 1),
    ("duplicate identical tag", request.replace(b"{", b'{"tag":"v1.0.1",', 1), selector, 1),
    ("prerelease", request.replace(b"1.0.1", b"1.0.1-rc.1"), b"v1.0.1-rc.1\n", 1),
    ("old release", request.replace(b"1.0.1", b"1.0.0"), b"v1.0.0\n", 1),
    ("wrong channel", json.dumps({**data, "stable_channel": "v0.1"}).encode(), selector, 1),
]
results = []
with tempfile.TemporaryDirectory() as dirname:
    cwd = Path(dirname)
    for subdir in ("action", ".release", ".github/scripts", "bin"):
        (cwd / subdir).mkdir(parents=True)
    (cwd / classifier).write_bytes(verified(classifier))
    (cwd / "check.sh").write_text(block)
    metadata = json.dumps({"packages": [{"name": "execsurface", "version": version}]})
    fixture = cwd / "bin/cargo"
    fixture.write_text("#!/bin/sh\n[ \"$1\" = metadata ] || exit 92\nprintf '%s\\n' '" + metadata + "'\n")
    fixture.chmod(0o755)
    env = {"PATH": str(cwd / "bin") + os.pathsep + os.environ["PATH"],
           "LC_ALL": "C.UTF-8", "HOME": dirname, "PYTHONDONTWRITEBYTECODE":"1"}
    req, pin = cwd / ".release/release-request.json", cwd / "action/release-tag.txt"
    for label, req_bytes, pin_bytes, reject in mutations:
        req.write_bytes(req_bytes)
        pin.write_bytes(pin_bytes)
        proc = subprocess.run(["bash", "check.sh"], cwd=dirname, env=env, timeout=10,
                              capture_output=True, text=True)
        unchanged = req.read_bytes() == req_bytes and pin.read_bytes() == pin_bytes
        expected = [1, 2] if reject else [0]
        ok = proc.returncode in expected and unchanged
        results.append(dict(case=label, rc=proc.returncode, expected=expected, unchanged=unchanged,
                            stderr=proc.stderr.strip().replace(dirname, "<tmp>"),
                            result="PASS" if ok else "FAIL", request_sha256=sha256(req_bytes),
                            selector_sha256=sha256(pin_bytes)))
ok = all(r["result"] == "PASS" for r in results)
print(json.dumps(dict(status="PASS" if ok else "FAIL", tested_source=identity["source"],
                      scope="Exact arming request shell and classifier. Offline Cargo metadata.",
                      argv=["bash", "check.sh"], shell_sha256=sha256(block.encode()),
                      python=platform.python_version(), pyyaml=yaml.__version__,
                      integrity={f.name:sha256(f.read_bytes()) for f in [
                          Path(__file__), o.identity, Path(__file__).with_name("REQUEST_PREREGISTRATION.md")]},
                      results=results), indent=2))
sys.exit(0 if ok else 1)
