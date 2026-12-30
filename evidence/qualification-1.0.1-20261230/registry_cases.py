#!/usr/bin/env python3
"""Offline fixtures for the 1.0.1 registry verifier using the real reviewed manifests and Rust inputs."""
import argparse
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import sys
import tarfile
from types import SimpleNamespace
from urllib.error import HTTPError
from unittest.mock import patch
import yaml

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("identity", type=Path)
opt = parser.parse_args()
source = opt.source.resolve()
identity_path = opt.identity.resolve()
identity = json.loads(identity_path.read_bytes())
head = identity["source"]
HERE = Path(__file__).resolve().parent
sha256 = lambda b: hashlib.sha256(b).hexdigest()
sys.dont_write_bytecode = True
os.chdir(source)


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def verified(name):
    data = Path(name).read_bytes()
    git = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    require(identity["blobs"][str(name)] == git, "source mismatch " + str(name))
    return data


path = ".github/scripts/check_patch_registry.py"
verified(path)
spec = importlib.util.spec_from_file_location("reviewed_registry", source / path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
names = tuple("execsurface-" + x for x in ("model", "observe", "normalize", "baseline", "diff", "policy", "report")) + ("execsurface",)
require(module.PACKAGES == names and module.VERSION == "1.0.1", "package identity")
instructions = verified("CRATE_README.md")
require(all(v in instructions for v in (b"=1.0.1", b"PASS (0)", b"REVIEW (10)", b"ERROR (2)", b"ptrace")),
        "package instructions missing exact version, platform or verdicts")
import tomllib
workspace = tomllib.loads(verified("Cargo.toml").decode())["workspace"]
require(workspace["package"]["readme"] == "CRATE_README.md", "package readme path")
require(b"PUBLICATION PENDING" in verified("docs/releases/v1.0.1.md"), "test only the pending state")
arming = yaml.load(verified(".github/workflows/v1-release-arming.yml"), Loader=yaml.BaseLoader)
publish = yaml.load(verified(".github/workflows/publish-crates.yml"), Loader=yaml.BaseLoader)
preflight = arming["jobs"]["packaging-preflight"]["steps"]
steps = publish["jobs"]["publish"]["steps"]
require(any(s.get("run") == "python3 " + path + " preflight" and "if" not in s for s in preflight), "preflight integration")
idx = next(i for i,s in enumerate(steps) if s.get("run") == "python3 " + path + " verify")
require(steps[idx].get("if") == "inputs.release_tag == 'v1.0.1'" and "continue-on-error" not in steps[idx],
        "unexpected verifier guard")
require("publish_one execsurface" in steps[idx-1]["run"] and "cargo install execsurface" in steps[idx+1]["run"],
        "verification must follow publication and precede install")


def fixture(name, error=None):
    root = Path("crates") / ("execsurface-cli" if name == "execsurface" else name)
    rust = {p.relative_to(root).as_posix(): verified(p) for p in sorted((root / "src").rglob("*.rs"))}
    require(len(rust) > 0, "no source inputs " + name)
    first = next(iter(rust))
    vcs = {"git": {"sha1": head}, "path_in_vcs": root.as_posix()}
    if error == "wrong-commit":
        vcs["git"]["sha1"] = "1" * 40
    if error == "dirty":
        vcs["git"]["dirty"] = True
    if error == "wrong-path":
        vcs["path_in_vcs"] = "crates/execsurface"
    original = verified(root / "Cargo.toml")
    require(tomllib.loads(original.decode())["package"]["readme"]["workspace"] is True, "readme inheritance")
    if error == "original-manifest":
        original += b"# changed\n"
    if error == "missing-source":
        del rust[first]
    if error == "extra-source":
        rust["src/synthetic_extra.rs"] = b"// fixture\n"
    if error == "wrong-source":
        rust[first] += b"// changed\n"
    normalized = '[package]\nname = "' + name + '"\nversion = "1.0.1"\n'
    normalized += 'readme = "CRATE_README.md"' + chr(10)
    if error == "wrong-readme":
        normalized = normalized.replace('readme = "CRATE_README.md"', 'readme = "old.md"')
    if error == "wrong-version":
        normalized = normalized.replace("1.0.1", "1.0.0")
    if error == "wrong-name":
        normalized = normalized.replace(name, "unrelated")
    content = {".cargo_vcs_info.json":json.dumps(vcs).encode(), "Cargo.toml.orig":original,
               "Cargo.toml":normalized.encode(), **rust}
    content["CRATE_README.md"] = instructions
    if error == "edited-readme":
        content["CRATE_README.md"] = instructions.replace(b"=1.0.1", b"=1.0.0")
    if error == "missing-readme":
        del content["CRATE_README.md"]
    if error == "missing-vcs":
        del content[".cargo_vcs_info.json"]
    members = list(content.items())
    if error == "duplicate":
        members.append(members[-1])
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=1) as archive:
        for relative, data in members:
            info = tarfile.TarInfo(f"{name}-1.0.1/{relative}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buf.getvalue()


packages = {name:fixture(name) for name in names}
cases = []


def exercise(label, mode, expected, target="execsurface", fault=None, expect_waits=0):
    logs = io.StringIO()
    requests, waits, verified_names = [], [], []
    altered = fault in {"wrong-commit","dirty","wrong-path","original-manifest","missing-source",
                        "extra-source","wrong-source","wrong-version","wrong-name","missing-vcs","duplicate", "wrong-readme", "edited-readme", "missing-readme"}
    archive = fixture(target, fault) if altered else packages[target]
    actual = "accepted"
    def network(url, timeout):
        require(timeout > 0, "missing timeout")
        requests.append(url)
        for name in names:
            selected = name == target
            data = archive if selected else packages[name]
            if url == f"https://static.crates.io/crates/{name}/{name}-1.0.1.crate":
                response = io.BytesIO(data)
                response.status = 200
                return response
            if url == f"https://index.crates.io/ex/ec/{name}":
                if selected and fault == "http404":
                    raise HTTPError(url, 404, "missing package", None, None)
                if selected and fault == "network":
                    raise OSError("transport failure")
                old = dict(name=name, vers="1.0.0", yanked=False)
                row = dict(name=name, vers="1.0.1", yanked=False, cksum=sha256(data))
                rows = [old]
                if mode == "verify" or (selected and fault == "occupied"):
                    rows.append(row)
                if selected:
                    if fault == "bad-checksum":
                        row["cksum"] = "0" * 64
                    if fault == "yanked":
                        row["yanked"] = True
                    if fault == "missing-history":
                        rows = []
                    if fault == "invalid-index-name":
                        old["name"] = "unrelated"
                    if fault == "duplicate-index":
                        rows.append(row)
                    if fault == "pending" or (fault == "transient" and requests.count(url) == 1):
                        rows = [old]
                body = "\n".join(json.dumps(v) for v in rows).encode()
                if selected and fault == "malformed":
                    body = b"not an index"
                response = io.BytesIO(body)
                response.status = 503 if selected and fault == "http503" else 200
                return response
        raise AssertionError("unexpected URL " + url)
    def local_head(argv, text):
        require(argv == ["git", "rev-parse", "HEAD"] and text is True, "unexpected subprocess")
        return head + "\n"
    module.urlopen = network
    module.subprocess = SimpleNamespace(check_output=local_head)
    module.time = SimpleNamespace(sleep=waits.append)
    try:
        with redirect_stdout(logs):
            module.main(mode)
    except (ValueError, OSError, KeyError) as exc:
        actual = type(exc).__name__ + ": " + str(exc)
    ok = (actual == "accepted" if expected == "accepted" else expected in actual)
    if actual == "accepted":
        prefix = "AVAILABLE " if mode == "preflight" else "VERIFIED "
        verified_names = [line.split()[1] for line in logs.getvalue().splitlines() if line.startswith(prefix)]
        ok = ok and tuple(verified_names) == names
    ok = ok and len(waits) == expect_waits
    cases.append(dict(case=label, method=mode, expected=expected, observed=actual, result="PASS" if ok else "FAIL",
                      fixture_calls=len(requests), simulated_waits=waits, successful_packages=verified_names))


with patch("socket.socket.connect", side_effect=AssertionError("unexpected live transport")):
    exercise("Eight previous versions with patch absent", "preflight", "accepted")
    for name in names:
        exercise("Occupied version on " + name, "preflight", "already allocated", name, "occupied")
    for fault, expected in [("http404","HTTP Error 404"), ("http503","ValueError"),
                            ("network","transport failure"), ("malformed","JSONDecodeError"),
                            ("invalid-index-name","index identity"), ("missing-history","missing history")]:
        exercise("Invalid preflight " + fault, "preflight", expected, fault=fault)
    exercise("All eight synthetic packages match reviewed inputs", "verify", "accepted")
    for name in names:
        exercise("Wrong source on " + name, "verify", "source identity", name, "wrong-commit")
    for name in names:
        exercise("Stale packaged instructions on " + name, "verify", "packaged README", name, "edited-readme")
    for fault, expected in [
        ("wrong-readme","KeyError"), ("missing-readme","KeyError"),
        ("bad-checksum", "checksum"), ("dirty", "source identity"), ("wrong-path", "source directory"),
        ("original-manifest", "original manifest"), ("missing-source", "Rust source set"),
        ("extra-source", "Rust source set"), ("wrong-source", "src/"), ("wrong-version", "manifest"),
        ("wrong-name", "manifest"), ("missing-vcs", "KeyError"), ("duplicate", "duplicate archive entries"),
        ("duplicate-index", "duplicate"),
    ]:
        exercise("Invalid CLI archive or record " + fault, "verify", expected, fault=fault)
    exercise("Visibility catches up on retry", "verify", "accepted", fault="transient", expect_waits=1)
    exercise("Absent after retry budget", "verify", "unavailable", fault="pending", expect_waits=5)
    exercise("Withdrawn after retry budget", "verify", "unavailable", fault="yanked", expect_waits=5)
ok = all(row["result"] == "PASS" for row in cases)
print(json.dumps(dict(status="PASS" if ok else "FAIL",tested_source=head,results=cases,
                      scope="Real verifier logic, reviewed Rust sources and original manifests. Synthetic archives, index, normalized metadata, HEAD command and retry clock. No live registry.",
                      runtime=dict(python=platform.python_version(),pyyaml=yaml.__version__),
                      integrity={f.name:sha256(f.read_bytes()) for f in [
                          Path(__file__), identity_path, HERE/"REGISTRY_PREREGISTRATION.md", HERE/"README_PREREGISTRATION.md"]}), indent=2))
sys.exit(0 if ok else 1)
