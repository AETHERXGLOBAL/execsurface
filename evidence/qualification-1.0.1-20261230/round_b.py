#!/usr/bin/env python3
"""ExecSurface 1.0.1 independent, offline release regression. Python 3.11+, PyYAML 6, git and bash."""
import argparse
import ast
import itertools
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import yaml

HERE = Path(__file__).resolve().parent
PARSER = argparse.ArgumentParser()
PARSER.add_argument("source", type=Path, help="Clean checkout or exact file selection at the tested commit")
PARSER.add_argument("identity", type=Path, help="Frozen verified-inputs.json from independent retrieval")
PARSER.add_argument("ruleset", type=Path, help="Read-only GitHub ruleset snapshot for immutable releases")
OPTS = PARSER.parse_args()
SRC = OPTS.source.resolve()
IDENTITY = json.loads(OPTS.identity.read_bytes())
RULE = json.loads(OPTS.ruleset.read_bytes())
OLD, NEW = "v1.0.0", "v1.0.1"
WF = ".github/workflows/"
TARGET = "x86_64-unknown-linux-gnu"
checks, commands = [], []
digest = lambda data: hashlib.sha256(data).hexdigest()


def expect(value, label):
    if not value:
        raise AssertionError(label)


def record(label, **data):
    checks.append(dict(case=label, result="PASS", **data))


def read(name):
    expect(name in IDENTITY["blobs"], f"unverified source path {name}")
    return (SRC / name).read_text(encoding="utf-8")


def run(*args, cwd=None, extra=None, status=0):
    argv = list(map(str, args))
    proc = subprocess.run(argv, cwd=cwd or TMP, env={**ENV, **(extra or {})}, text=True,
                          capture_output=True, timeout=30)
    commands.append(dict(argv=argv, cwd=str(cwd or TMP), rc=proc.returncode,
                         expected=status, stdout=proc.stdout.strip()[:350], stderr=proc.stderr.strip()[:350]))
    expect(proc.returncode == status, f"{argv} returned {proc.returncode} expected {status}: {proc.stderr[:250]}")
    return proc.stdout.strip()


def identity():
    pkg = tomllib.loads(read("Cargo.toml"))["workspace"]["package"]
    selector = read("action/release-tag.txt").strip()
    req = json.loads(read(".release/release-request.json"))
    expect(pkg["version"] == "1.0.1" and selector == NEW, "package/selector disagreement")
    expect((req["tag"], req["version"], req["stable_channel"]) == (NEW, "1.0.1", "v1"),
           "incorrect arming request")
    expect(type(req["request_revision"]) is int and req["request_revision"] > 0, "invalid revision")
    script = SRC / ".github/scripts/release_contract.py"
    scratch = TMP / "request.json"
    for name, diff, version, tag, rc in [
        ("correct stable request", {}, "1.0.1", NEW, 0),
        ("stale Action selector", {}, "1.0.1", OLD, 2),
        ("roll back package only", {}, "1.0.0", NEW, 2),
        ("roll back request tag only", {"tag": OLD}, "1.0.1", NEW, 2),
        ("wrong channel", {"stable_channel": "v0.1"}, "1.0.1", NEW, 2),
        ("zero revision", {"request_revision": 0}, "1.0.1", NEW, 2),
        ("leading zero", {"tag": "v1.0.01", "version": "1.0.01"}, "1.0.01", "v1.0.01", 2),
        ("prerelease label", {"tag": NEW + "-rc.1", "version": "1.0.1-rc.1"},
         "1.0.1-rc.1", NEW + "-rc.1", 2),
    ]:
        scratch.write_text(json.dumps({**req, **diff}))
        out = run(sys.executable, "-B", script, "validate-request", "--request", scratch,
                  "--package-version", version, "--release-tag-file", tag, status=rc)
        if rc == 0:
            data = json.loads(out)
            expect(data["release_kind"] == "stable" and data["is_prerelease"] is False
                   and all(data[key] == req[key] for key in req), name)
        else:
            expect(not out and "release-contract error" in commands[-1]["stderr"], name)
        record(name, exit=rc)
    alpha = json.loads(run(sys.executable, "-B", script, "classify", "--version", "0.1.0-alpha.6",
                           "--tag", "v0.1.0-alpha.6"))
    expect(alpha["is_prerelease"] is True and alpha["stable_channel"] == "v0.1", "alpha classification")
    record("Alpha.6 remains a prerelease")


def rules():
    expect(RULE["id"] == 24717518 and RULE["source"] == "AETHERXGLOBAL/execsurface",
           "unexpected repository or ruleset")
    expect(RULE["current_user_can_bypass"] == "never" and RULE["bypass_actors"] == [],
           "incomplete or bypassable snapshot")
    fixture = TMP / "fixture.jsonl"
    for name, change in [
        ("frozen tag ruleset", {}),
        ("wrong target", {"target": "branch"}),
        ("disabled", {"enforcement": "disabled"}),
        ("bypass actor", {"bypass_actors": [{"actor_type": "RepositoryRole"}]}),
        ("user bypass", {"current_user_can_bypass": "always"}),
        ("missing deletion rule", {"rules": [{"type": "update"}]}),
        ("missing update rule", {"rules": [{"type": "deletion"}]}),
        ("candidate excluded", {"conditions": {"ref_name": {
            "include": ["refs/tags/v1.*"], "exclude": ["refs/tags/v1.0.1"]}}}),
    ]:
        fixture.write_text(json.dumps({**RULE, **change}) + "\n")
        rc = 2 if change else 0
        out = run(sys.executable, "-B", SRC / ".github/scripts/verify_tag_ruleset.py",
                  "--rulesets-jsonl", fixture, "--tag", NEW, status=rc)
        if not change:
            expect(json.loads(out)["protected"] is True, name)
        else:
            expect(not out and "tag-governance error" in commands[-1]["stderr"], name)
        record(name, exit=rc)


def workflow(name):
    return yaml.load(read(WF + name + ".yml"), Loader=yaml.BaseLoader)["jobs"]


def body(job):
    return "\n".join(s.get("run", "") for s in job["steps"])


def ordered(text, markers):
    pos = 0
    for marker in markers:
        i = text.find(marker, pos)
        if i < 0:
            return False
        pos = i + len(marker)
    return True


PROOFS = ["release", "binary-consumer", "cargo-tag-consumer", "immutable-action-consumer"]
EDGES = {
    "binary-consumer": ["release"],
    "cargo-tag-consumer": ["release"],
    "immutable-action-consumer": ["release", "binary-consumer"],
    "publish-crates": PROOFS,
    "promote-stable": PROOFS + ["publish-crates"],
    "stable-action-consumer": ["release", "promote-stable"],
    "publish-alpha-crates": ["release", "stable-action-consumer"],
}


def graph_ok(jobs):
    for target, needed in EDGES.items():
        job = jobs[target]
        needs = job.get("needs", [])
        if sorted(needed) != sorted(needs if isinstance(needs, list) else [needs]):
            return False
        if job.get("continue-on-error", "false") != "false":
            return False
        for step in job.get("steps", []):
            allowed = target in ("immutable-action-consumer", "stable-action-consumer") and step.get("id") in ("block", "error")
            if step.get("continue-on-error", "false") != "false" and not allowed:
                return False
            if "if" in step:
                return False
    return True


def expression(job, parents):
    # Restricted interpreter for this workflow's equality terms, job results,
    # cancellation and conjunction/disjunction. Never eval source text.
    expr = job.get("if", "")
    if not expr:
        return lambda state, maturity, cancelled: not cancelled and set(state.values()) == {"success"}
    expect(expr.startswith("$" + "{{") and expr.endswith("}}"), "unsupported conditional")
    text = expr[3:-2].strip()
    implicit = "cancelled()" not in text
    text = text.replace("!cancelled()", "running").replace("&&", " and ").replace("||", " or ")
    bindings = {}
    def bind(match):
        key, value = match.groups()
        if key != "release.outputs.is-prerelease":
            expect(key.endswith(".result") and key[:-7] in parents, "guard uses unknown dependency")
        name = "var" + str(len(bindings))
        bindings[name] = (key, value)
        return name
    text = re.sub(r"needs\.([a-z0-9.-]+)\s*==\s*'([a-z]+)'", bind, text)
    tree = ast.parse("(" + text + ")", mode="eval")
    def evaluate(node, values):
        if isinstance(node, ast.Name):
            return values[node.id]
        if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            op = all if isinstance(node.op, ast.And) else any
            return op(evaluate(child, values) for child in node.values)
        raise ValueError("unrecognized conditional syntax")
    def interpret(state, maturity, cancelled):
        values = {"running": not cancelled}
        if implicit and (cancelled or set(state.values()) != {"success"}):
            return False
        for name, (key, target) in bindings.items():
            actual = maturity if key == "release.outputs.is-prerelease" else state[key[:-7]]
            values[name] = actual == target
        return evaluate(tree.body, values)
    return interpret


def truth_table(jobs):
    for target, parents in EDGES.items():
        actual = expression(jobs[target], parents)
        counted = allowed = 0
        for values in itertools.product(["success", "failure", "skipped", "cancelled"], repeat=len(parents)):
            state = dict(zip(parents, values))
            for maturity, cancelled in itertools.product(("true", "false", ""), (False, True)):
                counted += 1
                expected = not cancelled and set(values) == {"success"}
                if target == "publish-crates":
                    expected = expected and maturity == "false"
                elif target == "publish-alpha-crates":
                    expected = expected and maturity == "true"
                elif target == "promote-stable":
                    expected = (not cancelled and all(state[p] == "success" for p in PROOFS)
                                and (maturity, state["publish-crates"]) in
                                [("true", "skipped"), ("false", "success")])
                observed = actual(state, maturity, cancelled)
                expect(observed == expected, f"guard mismatch {target} {state} {maturity} cancelled={cancelled}")
                allowed += int(observed)
        record("Job guard bounded truth table", job=target, combinations=counted, allowed=allowed)


def lifecycle():
    promote = body(workflow("promote-release")["promote"])
    expect(ordered(promote, ["validate-request", "cargo test --locked", "verify_tag_ruleset.py",
                              "git tag -a", "git push origin", "gh workflow run release.yml"]),
           "tag validation and release dispatch order")
    jobs = workflow("release")
    expect(set(jobs) == set(EDGES) | {"release"} and graph_ok(jobs), "unsafe proof graph")
    record("Required direct dependencies for stable and Alpha releases")
    truth_table(jobs)
    for job, parents in EDGES.items():
        for parent in parents:
            changed = copy.deepcopy(jobs)
            changed[job]["needs"] = [x for x in parents if x != parent]
            expect(not graph_ok(changed), f"missed dependency removal {parent} to {job}")
            record("Reject removed dependency", parent=parent, child=job)
    for target in EDGES:
        changed = copy.deepcopy(jobs)
        changed[target]["continue-on-error"] = "true"
        expect(not graph_ok(changed), f"missed permissive failure {target}")
        record("Reject permissive proof job", job=target)
    create = body(jobs["release"])
    expect("--clobber" not in create and "gh release edit" not in create
           and ordered(create, ["gh release view", "exit 1", "gh release create", "--verify-tag"]),
           "release asset replacement")
    expect(ordered(body(jobs["binary-consumer"]), ["sha256sum -c", "gh attestation verify",
                  "tar -xzf", "doctor", "learn", "check", "ExecSurface: REVIEW"]), "binary consumer proofs")
    expect(ordered(body(jobs["promote-stable"]), ["classify", 'test "$release_sha" = "$GITHUB_SHA"',
                  "git tag", "git push", "--force-with-lease="]), "promotion source guard")
    for kind, uses in [("immutable-action-consumer", "./release-action"), ("stable-action-consumer", "./stable-action")]:
        job = jobs[kind]
        by_id = {s["id"]:s for s in job["steps"] if s.get("id")}
        expect(ordered(body(job), ["rev-parse HEAD", "PASS_VERDICT", "REVIEW_VERDICT", "BLOCK_VERDICT",
                                  "BLOCK_OUTCOME", "ERROR_VERDICT", "ERROR_OUTCOME"]), kind + " source and outcomes")
        for verdict in ["pass", "review", "block", "error"]:
            block = by_id[verdict]
            expect(block["uses"] == uses and 'test "$' + verdict.upper() + '_VERDICT" = "' + verdict + '"' in body(job),
                   kind + " verdict " + verdict)
            if verdict in ("block", "error"):
                expect('test "$' + verdict.upper() + '_OUTCOME" = "failure"' in body(job)
                       and block["continue-on-error"] == "true", kind + " failure " + verdict)
        record("Action four-verdict gate", job=kind)
    for target in ["publish-crates", "publish-alpha-crates"]:
        expect(jobs[target]["uses"] == "./.github/workflows/publish-crates.yml" and
               "needs.release.outputs.tag" in jobs[target]["with"]["release_tag"], target + " release binding")
    published = yaml.load(read(WF + "publish-crates.yml"), Loader=yaml.BaseLoader)
    expect(set(published["on"]) == {"workflow_call"}, "uncontrolled standalone registry trigger")
    publisher = published["jobs"]["publish"]
    expect(publisher["environment"] == "crates-io" and "CARGO_REGISTRY_TOKEN" not in publisher.get("env", {}),
           "registry environment or credential scope")
    token_steps = [s for s in publisher["steps"] if "CARGO_REGISTRY_TOKEN" in s.get("env", {})]
    expect(len(token_steps) == 1 and "publish_one" in token_steps[0]["run"], "unexpected credential scope")
    registry = body(publisher)
    crates = re.findall(r"^\s*publish_one ([a-z-]+)\s*$", registry, re.M)
    expected = ["execsurface-" + p for p in ("model", "observe", "normalize", "baseline", "diff", "policy", "report")]
    expect(crates == expected + ["execsurface"], "crate sequence")
    expect(ordered(registry, ["cargo publish -p execsurface-model --locked --dry-run", "publish_one execsurface-model",
                  'cargo install execsurface --version "=$version" --locked', "doctor", "learn", "check",
                  "scripts/try-execsurface.sh", "scripts/test-unnamed-file.sh"]),
           "registry install and smoke")
    record("Artifact preservation, protected registry job, exact install and smoke", sequence=crates)


def local_tag(remote, name, commit):
    run("git", "tag", "-f", "-a", name, "-m", "disposable fixture", commit, cwd=remote)


def resolve(client, wanted):
    output = run("bash", SRC / "scripts/resolve-public-v1.sh", cwd=client,
                 status=0 if wanted else 1)
    expect(output == wanted, f"selector expected {wanted!r} got {output!r}")
    return output


# No HTTP. An explicitly synthetic process and an on-disk transport double exercise
# the real installer, shell wrapper and composite enforcement separately from Rust.
CLI = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
if args == ['--version']:
    print('execsurface VERSION')
    sys.exit(0)
if args[0] == 'check':
    with Path(os.environ['CALL_LOG']).open('a') as log:
        print(json.dumps(args), file=log)
    status = int(os.environ['PROCESS_STATUS'])
    if status not in (0, 10, 20):
        sys.exit(status)
    verdict = {0:'pass', 10:'review', 20:'block'}[status]
elif args[0] == 'render-error':
    status, verdict = 0, 'error'
else:
    sys.exit(91)
for flag, text in (
        ('--json-output', json.dumps(dict(verdict=verdict, fixture=True, version='VERSION'))),
        ('--markdown-output', 'Synthetic ' + verdict)):
    Path(args[args.index(flag) + 1]).write_text(text)
sys.exit(status)
"""
CURL = """#!/usr/bin/env python3
import os, shutil, sys
from pathlib import Path
dest = Path(sys.argv[sys.argv.index('--output')+1])
expected = 'https://github.com/AETHERXGLOBAL/execsurface/releases/download/' + os.environ['SELECTED'] + '/' + dest.name
if sys.argv[-1] != expected:
    raise SystemExit(82)
shutil.copyfile(Path(os.environ['ARCHIVES']) / dest.name, dest)
"""


def install(tag, version, expected=0):
    package = f"execsurface-{tag}-{TARGET}"
    payload = CLI.replace("VERSION", version).encode()
    archive = TMP / "archives" / (package + ".tar.gz")
    with tarfile.open(archive, "w:gz") as bundle:
        member = tarfile.TarInfo(package + "/execsurface")
        member.size, member.mode = len(payload), 0o755
        bundle.addfile(member, io.BytesIO(payload))
    checksum = digest(archive.read_bytes())
    Path(str(archive) + ".sha256").write_text(f"{checksum}  {archive.name}\n")
    action = TMP / "consumer"
    (action / "action/release-tag.txt").write_text(tag + "\n")
    environment = TMP / "github-env"
    environment.write_text("")
    result = run("bash", SRC / "action/install.sh", extra={
        "SELECTED": tag, "ARCHIVES": str(archive.parent), "GITHUB_ACTION_PATH": str(action),
        "GITHUB_ENV": str(environment),
    }, status=expected)
    if expected:
        expect(not environment.read_bytes() and "release identity mismatch" in result, "stale binary accepted")
        record("Stale binary rejected even with matching synthetic checksum", tag=tag, exit=expected)
        return
    binary = Path(environment.read_text().strip().split("=", 1)[1])
    expect(package in str(binary) and run(binary, "--version") == f"execsurface {version}", "wrong install")
    record("Synthetic archive routed through real installer", tag=tag, reported_version=version)
    return binary


def action_case(binary, process_exit, strict, missing, verdict, reported, enforced):
    action = yaml.load(read("action.yml"), Loader=yaml.BaseLoader)
    wrapper = next(s for s in action["runs"]["steps"] if s.get("id") == "execsurface")
    enforcement = next(s for s in action["runs"]["steps"] if s["name"] == "Enforce ExecSurface verdict")
    expect(wrapper["run"].endswith("/action/run.sh"), "unexpected wrapper")
    expect("inputs.require-custody" in wrapper["env"]["EXECSURFACE_REQUIRE_CUSTODY"] and
           "steps.execsurface.outputs.exit-code" in enforcement["env"]["EXECSURFACE_EXIT_CODE"],
           "missing custody or status propagation")
    result = TMP / "github-output"
    result.write_text("")
    calls = TMP / "check-calls"
    before = len(calls.read_text().splitlines())
    env = {
        "GITHUB_OUTPUT": str(result), "GITHUB_STEP_SUMMARY": str(TMP / "summary"),
        "EXECSURFACE_ACTION_BIN": str(binary), "EXECSURFACE_COMMAND": "true",
        "EXECSURFACE_BASELINE": str(TMP / "user baseline.json"),
        "EXECSURFACE_POLICY": str(TMP / "user policy.json"), "EXECSURFACE_REQUIRE_CUSTODY": "true",
        "EXECSURFACE_EXPECTED_BASELINE_DIGEST": "sha256:" + "b" * 64,
        "EXECSURFACE_EXPECTED_POLICY_SHA256": "" if missing else "sha256:" + "a" * 64,
        "CALL_LOG": str(calls), "PROCESS_STATUS": str(process_exit),
    }
    run("bash", SRC / "action/run.sh", extra=env)
    invoked = len(calls.read_text().splitlines()) - before
    expect(invoked == (0 if missing else 1), f"unexpected check invocation count {invoked}")
    data = dict(line.split("=", 1) for line in result.read_text().splitlines())
    expect((data["verdict"], data["exit-code"]) == (verdict, str(reported)), "wrong Action output")
    report = Path(data["report-json"])
    expect(json.loads(report.read_bytes())["verdict"] == verdict and
           Path(data["summary-markdown"]).read_text() == "Synthetic " + verdict, "stale report")
    run("bash", "-c", enforcement["run"], extra={
        "EXECSURFACE_EXIT_CODE": data["exit-code"], "EXECSURFACE_FAIL_ON_REVIEW": strict}, status=enforced)
    record("Composite enforcement using synthetic process", process_exit=None if missing else process_exit,
           missing_required_pin=missing, strict_review=strict, check_invocations=invoked,
           verdict=verdict, output_exit=reported, enforced_exit=enforced)
    return report


def rollback():
    remote, client = TMP / "remote", TMP / "client"
    for folder in [remote, client]:
        run("git", "init", "-q", "-b", "main", folder)
    run("git", "remote", "add", "origin", remote, cwd=client)
    (remote / "action").mkdir()
    commits = {}
    for tag in (OLD, NEW):
        (remote / "action/release-tag.txt").write_text(tag + "\n")
        run("git", "add", "action/release-tag.txt", cwd=remote)
        run("git", "commit", "-qm", "fixture " + tag, cwd=remote)
        commits[tag] = run("git", "rev-parse", "HEAD", cwd=remote)
        local_tag(remote, tag, commits[tag])
        local_tag(remote, "v1", commits[tag])
        resolve(client, tag)
        record("Resolve annotated synthetic channel", expected=tag)
    run("git", "fetch", "--quiet", "--tags", "origin", cwd=client)
    run("git", "commit", "--allow-empty", "-qm", "same selector, different commit", cwd=remote)
    local_tag(remote, "v1", "HEAD")
    resolve(client, "")
    record("Reject wrong commit advertising the correct selector")
    local_tag(remote, "v1", commits[NEW])
    (TMP / "archives").mkdir()
    (TMP / "consumer/action").mkdir(parents=True)
    (TMP / "check-calls").write_text("")
    (TMP / "bin/curl").write_text(CURL)
    (TMP / "bin/curl").chmod(0o755)
    user_files = {TMP / ("user " + category + ".json"): ('{"fixture":"' + category + '"}\n').encode()
                  for category in ("baseline", "policy")}
    for path, content in user_files.items():
        path.write_bytes(content)
    newest = install(resolve(client, NEW), "1.0.1")
    first = action_case(newest, 0, "false", False, "pass", 0, 0)
    preserved = first.read_bytes()
    local_tag(remote, "v1", commits[OLD])
    stale = run("git", "rev-parse", "refs/tags/v1^{commit}", cwd=client)
    expect(stale == commits[NEW], "no newer client cache")
    selected = resolve(client, OLD)
    expect(newest.is_file(), "newer binary cache unavailable")
    record("Roll back despite cached newer channel and binary", selected=selected)
    install(selected, "1.0.1", expected=2)
    prior = install(selected, "1.0.0")
    expect(prior != newest and newest.is_file(), "rollback overwrote newer install")
    reports = [first]
    for case in [
        (0, "false", True, "error", 2, 2),
        (137, "false", False, "error", 2, 2),
        (10, "false", False, "review", 10, 0),
        (10, "true", False, "review", 10, 10),
        (20, "false", False, "block", 20, 20),
    ]:
        reports.append(action_case(prior, *case))
    expect(len({p.parent for p in reports}) == len(reports), "evidence directory reused")
    expect(first.read_bytes() == preserved, "prior PASS was overwritten")
    expect(all(p.read_bytes() == v for p, v in user_files.items()), "user evidence changed")
    for tag, sha in commits.items():
        expect(run("git", "rev-parse", f"refs/tags/{tag}^{{commit}}", cwd=remote) == sha,
               "immutable fixture changed")
    record("Fresh reports, prior PASS, user inputs and both exact releases preserved", distinct_dirs=len(reports))
    run("git", "branch", "v1", commits[NEW], cwd=remote)
    run("git", "tag", "-d", "v1", cwd=remote)
    resolve(client, "")
    record("Reject branch-only selector despite populated local tag cache")


def floor_ok(pkg, jobs, release, doc):
    return (
        pkg["rust-version"] == "1.82"
        and set(jobs["iq4-source-environment"]["strategy"]["matrix"]["os"]) == {"ubuntu-22.04", "ubuntu-24.04"}
        and "cargo +1.82.0 check --locked" in body(jobs["iq4-msrv"])
        and all(release[name]["runs-on"] == "ubuntu-24.04" for name in ("release", "binary-consumer"))
        and all(phrase in doc for phrase in [
            "PASS on Ubuntu 24.04 x86_64", "FAIL on Ubuntu 22.04", "GLIBC_2.39",
            "exact-version local build/install", "target outcome is not verdict-bearing",
            "Incomplete, ambiguous, unsupported or lost required evidence cannot silently become PASS",
            "Alpha.5 profile-3", "Alpha.6 profile-4",
        ])
    )


def claims_ok(text):
    disallowed = ("independently validated", "externally certified", "proven in production",
                  "industry validated", "universally production-ready")
    return not any(phrase in text.casefold() for phrase in disallowed)


def docs():
    pkg = tomllib.loads(read("Cargo.toml"))["workspace"]["package"]
    release, qualification = workflow("release"), workflow("v1-rc1-internal-qualification")
    contract = read("docs/COMPATIBILITY.md")
    expect(floor_ok(pkg, qualification, release, contract), "environment and claims boundary")
    bad = copy.deepcopy(release)
    bad["release"]["runs-on"] = "ubuntu-22.04"
    expect(not floor_ok(pkg, qualification, bad, contract), "missed build image change")
    expect(not floor_ok(pkg, qualification, release, contract.replace("FAIL on Ubuntu 22.04", "PASS on Ubuntu 22.04")),
           "missed erased floor failure")
    record("Source/prebuilt split, MSRV, historical incompatibility, target outcome and two floor mutations")
    notes = read("docs/releases/v1.0.1.md")
    status = read("docs/STATUS.md")
    readme = read("README.md")
    policy = read("docs/SUPPORT_POLICY.md")
    expect("1.0.1" in notes and "O_TMPFILE" in notes and "ptrace" in notes.lower(), "scope missing in notes")
    expect("external" in notes.lower() and "validation" in notes.lower(), "missing validation boundary")
    expect("Public release: " + chr(96) + OLD + chr(96) in status and OLD in readme and
           "Previous public Alpha" in status, "published state or rollback history lost")
    expect("only after" in policy and "last qualified immutable" in policy, "missing rollback policy")
    expect(all(claims_ok(doc) for doc in [readme, status, notes]), "maturity overclaim")
    expect(not claims_ok(notes + "\nThis is independently validated."), "missed validation overclaim")
    record("Candidate release notes, prior public status, rollback history and validation mutation")


def verify_inputs():
    expect(IDENTITY["repository"] == "AETHERXGLOBAL/execsurface", "wrong repository")
    expect(re.fullmatch("[0-9a-f]{40}", IDENTITY["source"]), "invalid source")
    for name, want in IDENTITY["blobs"].items():
        data = (SRC / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        expect(blob == want, "source mismatch: " + name)
    record("Frozen Git input selection verified", files=len(IDENTITY["blobs"]))


with tempfile.TemporaryDirectory(prefix="independent-iq8-") as tmp:
    TMP = Path(tmp)
    (TMP / "bin").mkdir()
    ENV = dict(
        PATH=str(TMP / "bin") + os.pathsep + os.environ["PATH"], HOME=tmp, RUNNER_TEMP=tmp,
        LC_ALL="C", PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
        GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file", GIT_AUTHOR_NAME="Offline fixture",
        GIT_AUTHOR_EMAIL="fixture@example.invalid", GIT_COMMITTER_NAME="Offline fixture",
        GIT_COMMITTER_EMAIL="fixture@example.invalid", GIT_AUTHOR_DATE="2026-12-30T00:00:00+0000",
        GIT_COMMITTER_DATE="2026-12-30T00:00:00+0000",
    )
    verify_inputs()
    for group in (identity, rules, lifecycle, rollback, docs):
        try:
            group()
        except Exception as exc:
            checks.append(dict(case=group.__name__, result="FAIL", reason=f"{type(exc).__name__}: {exc}"))
    success = all(c["result"] == "PASS" for c in checks)
    output = {
        "repository": IDENTITY["repository"], "tested_source": IDENTITY["source"],
        "scope": "Offline Git fixtures and synthetic transport/CLI with actual candidate controls. No registry, public binary, live rollback or runtime validation.",
        "status": "PASS" if success else "FAIL",
        "runtime": {"python": platform.python_version(), "platform": platform.system(), "arch": platform.machine(),
                    "pyyaml": yaml.__version__, "git": run("git", "--version"), "bash": run("bash", "--version").splitlines()[0]},
        "integrity": {p.name: digest(p.read_bytes()) for p in [
            Path(__file__), HERE / "PREREGISTRATION.md", HERE / "ORDERING_ADDENDUM.md", OPTS.identity, OPTS.ruleset]},
        "results": checks, "processes": commands,
    }
    print(json.dumps(output, indent=2).replace(str(SRC), "<source>").replace(str(TMP), "<tmp>"))
    sys.exit(0 if success else 1)
