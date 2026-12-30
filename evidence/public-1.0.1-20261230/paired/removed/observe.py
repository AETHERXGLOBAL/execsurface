"""Summarize a public release job extract, without executing the observer."""
import json
import os
from pathlib import Path
import re
import sys

record = json.loads(Path("job.json").read_text())
if "--omit" in sys.argv:
    raise SystemExit(0)
expected = {"execsurface-" + key for key in (
    "model", "observe", "normalize", "baseline", "diff", "policy", "report"
)} | {"execsurface"}
valid = {row["package"] for row in record["archives"]
         if row["package"] in expected and row["version"] == "1.0.1"
         and row["source"] == record["source"] and row["bytes"] > 0
         and row["rust_files"] > 0 and re.fullmatch("[a-f0-9]{64}", row["sha256"])}
result = {"matches": len(valid), "rows": len(record["archives"]), "missing": sorted(expected - valid)}
(Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "report.json").write_text(
    json.dumps(result, sort_keys=True) + "\n"
)
