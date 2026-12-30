"""Check an exported evidence directory using the manifest hash from PR #199."""
import argparse
import hashlib
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("sha256", help="Expected manifest SHA-256 from a separate trusted record")
expected = parser.parse_args().sha256
manifest = root / "manifest.json"
if not re.fullmatch(r"[0-9a-f]{64}", expected) or manifest.is_symlink():
    raise SystemExit("Invalid digest argument or manifest file type")
data = manifest.read_bytes()
if hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit("Manifest digest mismatch")
entries = json.loads(data)["evidence"]
seen = set()
for item in entries:
    name = item["path"]
    path = root / name
    if (path.is_symlink() or not path.resolve().is_relative_to(root)
            or not path.is_file() or name in seen or path.resolve() == manifest):
        raise SystemExit(f"Invalid or missing evidence path: {name}")
    contents = path.read_bytes()
    if len(contents) != item["bytes"] or hashlib.sha256(contents).hexdigest() != item["sha256"]:
        raise SystemExit(f"Evidence mismatch: {name}")
    seen.add(name)
actual = {p.relative_to(root).as_posix() for p in root.rglob("*")
          if p != manifest and (p.is_file() or p.is_symlink())}
if not seen or actual != seen:
    raise SystemExit(f"File list differs: {sorted(actual ^ seen)}")
print(f"PASS {len(seen)} evidence files and manifest digest")
