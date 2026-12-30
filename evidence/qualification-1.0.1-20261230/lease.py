#!/usr/bin/env python3
"""Isolated moving-tag race rehearsal. Use with the same checkout and verified-inputs.json as round_b.py."""
from pathlib import Path
import argparse
import hashlib
import os
import json
import subprocess
import sys
import tempfile
import yaml

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("identity", type=Path)
opt = parser.parse_args()
src = opt.source.resolve()
identity = json.loads(opt.identity.read_bytes())
pin = "e70169b959f2163715090c371335fa6c5591e3e4"
processes, tests = [], []
sha256 = lambda b: hashlib.sha256(b).hexdigest()


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def source_bytes(path):
    data = (src / path).read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    require(actual == identity["blobs"][path], path)
    return data


def invoke(dir_, args, expect_rc=0, extra=None):
    proc = subprocess.run(args, cwd=dir_, env={**env, **(extra or {})}, text=True,
                          capture_output=True, timeout=20)
    processes.append(dict(cwd=str(dir_), argv=[str(s) for s in args], rc=proc.returncode,
                          expected=expect_rc, stdout=proc.stdout.strip()[:450], stderr=proc.stderr.strip()[:450]))
    require(proc.returncode == expect_rc, str(processes[-1]))
    return proc.stdout.strip()


def git(where, *args):
    return invoke(where, ["git", *args])


def read_tag(name, commit=False):
    return git(origin, "rev-parse", "refs/tags/" + name + ("^{commit}" if commit else ""))


def clone(label):
    path = temp / label
    git(temp, "clone", "-q", "--no-local", str(origin), str(path))
    return path


def check(label, ok):
    require(ok, label)
    tests.append({"case": label, "result": "PASS"})


def exercise():
    raw = source_bytes(".github/workflows/release.yml")
    workflow = yaml.load(raw.decode(), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["promote-stable"]["steps"]
    operations = [s["run"] for s in steps if "git push origin" in s.get("run", "")]
    require(len(operations) == 1, "unclear tag update")
    script = operations[0]
    require(script.count(pin) == 1 and "--force-with-lease=" in script, "lease/pin mismatch")
    require("git push origin" in script and "https:" not in script and "gh " not in script,
            "expected only local git operations and classifier")
    script_path = ".github/scripts/release_contract.py"
    git(temp, "init", "-q", "-b", "main", origin)
    (origin / ".github/scripts").mkdir(parents=True)
    (origin / script_path).write_bytes(source_bytes(script_path))
    (origin / "action").mkdir()
    tags = ["v1.0.0", "v1.0.1"]
    for tag in tags:
        (origin / "action/release-tag.txt").write_text(tag + "\n")
        git(origin, "add", ".")
        git(origin, "commit", "-qm", "fixture " + tag)
        git(origin, "tag", "-a", tag, "-m", "immutable " + tag)
    for ref in ["v1", "v0.1", "v0.1.0-alpha.6"]:
        git(origin, "tag", "-a", ref, "-m", "prior record " + ref, "refs/tags/v1.0.0^{commit}")
    preserved = {key: read_tag(key) for key in tags + ["v0.1", "v0.1.0-alpha.6"]}
    old, new = [read_tag(tag, True) for tag in tags]
    real = temp / "actual.sh"
    versioned = temp / "synthetic-predecessor.sh"
    real.write_text(script)
    versioned.write_text(script.replace(pin, old))
    values = {"TAG": "v1.0.1", "STABLE_CHANNEL": "v1", "GITHUB_SHA": new}
    before = read_tag("v1")
    client = clone("prior-client")
    invoke(client, ["bash", real], 1, values)
    check("Unmodified script rejects wrong predecessor", read_tag("v1") == before)
    invoke(client, ["bash", versioned], 1, {**values, "GITHUB_SHA": old})
    check("Reject wrong release source", read_tag("v1") == before)
    invoke(client, ["bash", versioned], 1, {**values, "STABLE_CHANNEL":"v0.1"})
    check("Reject wrong moving channel", read_tag("v1") == before)
    git(origin, "tag", "-fa", "v1", "-m", "competing tag object at the SAME commit", old)
    competing = read_tag("v1")
    check("Concurrent replacement changed the tag object only", before != competing and read_tag("v1", True) == old)
    invoke(client, ["bash", versioned], 1, values)
    check("A stale writer cannot overwrite the competing object", read_tag("v1") == competing
          and "stale info" in processes[-2]["stderr"])
    fresh = clone("fresh-client")
    invoke(fresh, ["bash", versioned], 0, values)
    moved = read_tag("v1")
    check("Fresh writer advances synthetic v1", moved != competing and read_tag("v1", True) == new)
    invoke(fresh, ["bash", versioned], 0, values)
    check("Same-release retry keeps the object unchanged", read_tag("v1") == moved)
    check("Immutable releases and other channel unaffected", all(read_tag(name) == value for name, value in preserved.items()))
    return dict(extracted_step_sha256=sha256(script.encode()), synthetic_step_sha256=sha256(versioned.read_bytes()),
                production_predecessor=pin, synthetic_predecessor=old, synthetic_candidate=new)


with tempfile.TemporaryDirectory(prefix="tag-lease-") as directory:
    temp = Path(directory)
    origin = temp / "fixture"
    env = dict(
        PATH=os.environ["PATH"], HOME=directory, LC_ALL="C", GIT_CONFIG_GLOBAL="/dev/null",
        GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1",
        GIT_AUTHOR_NAME="Offline fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Offline fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
        GIT_AUTHOR_DATE="2026-12-30T00:00:00Z", GIT_COMMITTER_DATE="2026-12-30T00:00:00Z")
    report = {"source": identity["source"], "status":"PASS", "results":tests, "processes": processes,
              "scope": "Local file-protocol Git only. The original rejects a wrong predecessor. A temporary shell copy substitutes only the old fixture commit for the public predecessor. No live channel changed.",
              "integrity":{f.name:sha256(f.read_bytes()) for f in [Path(__file__),opt.identity,
                           Path(__file__).with_name("LEASE_PREREGISTRATION.md")]}}
    try:
        report.update(exercise())
    except Exception as exc:
        report["status"]="FAIL"
        report["error"]=str(exc)
    print(json.dumps(report, indent=2).replace(directory,"<tmp>"))
    sys.exit(0 if report["status"] == "PASS" else 1)
