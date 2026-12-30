"""Run with ReproCert 1.1.0 in a new working copy of this folder."""
import json
from pathlib import Path
from shutil import copyfile
from subprocess import run
import sys

base = Path(__file__).resolve().parent
original = json.loads((base / "release-job.json").read_text())
runner = [sys.executable, "-m", "reprocert"]
for scenario, verdict, code in (("intact", "PASS", 0), ("removed", "FAIL", 1), ("stale", "INCONCLUSIVE", 3)):
    folder = base / scenario
    folder.mkdir()
    copyfile(base / "observe.py", folder / "observe.py")
    job = dict(original)
    if scenario == "removed":
        job["archives"] = job["archives"][:-1]
    if scenario == "stale":
        (folder / "report.json").write_text('{"matches":8,"rows":8,"missing":[]}\n')
    (folder / "job.json").write_text(json.dumps(job, indent=2) + "\n")
    command = ["python", "observe.py"]
    if scenario == "stale":
        command.append("--omit")
    checks = [("source", "job.json", original["source"]), ("job_id", "job.json", original["job_id"]),
              ("conclusion", "job.json", "success"), ("matches", "report.json", 8), ("rows", "report.json", 8)]
    claim = {"apiVersion": "reprocert.dev/v1", "kind": "ReproducibilityClaim",
             "metadata": {"id": "execsurface-release-record"},
             "spec": {"command": command,
                      "evidence": ["job.json", "observe.py", {"output": "report.json"}],
                      "checks": [{"id": k, "op": "eq", "expected": value,
                                  "source": {"type": "json", "path": path, "pointer": "/" + k}}
                                 for k, path, value in checks]}}
    (folder / "claim.json").write_text(json.dumps(claim, indent=2) + "\n")
    result = run([*runner, "run", "claim.json", "--strict-outputs", "--allow-static-input", "job.json",
                  "--allow-static-input", "observe.py", "-o", "certificate.json"], cwd=folder)
    assert result.returncode == code
    cert = json.loads((folder / "certificate.json").read_text())
    assert cert["metadata"]["tool_version"] == "1.1.0" and cert["verdict"] == verdict
    if scenario == "stale":
        assert json.loads((folder / "report.json").read_text())["matches"] == 8
    run([*runner, "verify", "certificate.json", "--claim", "claim.json", "--evidence-root", "."],
        cwd=folder, check=True)
    print(scenario, verdict, "exit", code, "verification", 0, flush=True)
