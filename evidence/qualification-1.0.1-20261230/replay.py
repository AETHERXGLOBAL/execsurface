#!/usr/bin/env python3
"""Recheck and replay the independent offline record against an exact local source checkout."""
from pathlib import Path
import argparse
import json
import hashlib
import subprocess
import sys
import tempfile

p = argparse.ArgumentParser()
p.add_argument("source",type=Path)
p.add_argument("--superseded",action="store_true")
o = p.parse_args()
source = o.source.resolve()
here = Path(__file__).resolve().parent
inputs = json.loads((here/"iq8-inputs.json").read_bytes())
saved = json.loads((here/("iq8-superseded.json" if o.superseded else "iq8-results.json")).read_bytes())
inputs.update(saved.get("changed_inputs",{}))
identity = json.loads(inputs["verified-inputs.json"])
for path, expected in identity["blobs"].items():
    data = (source/path).read_bytes()
    obj = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if obj != expected:
        raise ValueError("wrong source at " + path)
print("source",identity["source"],len(identity["blobs"]),"verified Git blobs")
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for suite in saved["suites"]:
        script = suite + ".py"
        if script not in inputs:
            inputs[script] = (here/script).read_text()
    for name, content in inputs.items():
        if Path(name).name != name:
            raise ValueError("bad evidence filename")
        (folder/name).write_bytes(content.encode("utf-8"))
    for suite, original in saved["suites"].items():
        for name, expected in original["integrity"].items():
            if hashlib.sha256((folder/name).read_bytes()).hexdigest() != expected:
                raise ValueError("wrong input " + name)
        cmd = [sys.executable,"-B",suite+".py",str(source),"verified-inputs.json"]
        if suite == "round_b":
            cmd.append("ruleset-24717518.json")
        result = subprocess.run(cmd,cwd=folder,stdout=subprocess.PIPE,timeout=180)
        rows = json.loads(result.stdout)
        def core(data):
            return [(r["case"],r["result"]) for r in data["results"]]
        if result.returncode != 0 or rows["status"]!="PASS" or core(rows)!=core(original):
            print(result.stdout.decode(),file=sys.stderr)
            raise SystemExit("different result for " + suite)
        print(suite,len(rows["results"]),"PASS")
