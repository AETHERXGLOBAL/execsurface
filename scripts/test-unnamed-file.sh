#!/usr/bin/env bash
# Compare the released and candidate command-line contracts on Linux.
set -euo pipefail
bin="$(realpath "$1")"
expected="$2"
test "$("$bin" --version)" = "execsurface $expected"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cd "$work"
cat > writer.c <<'C'
#define _GNU_SOURCE
#include <fcntl.h>
#include <string.h>
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc != 2) return 1;
    int named = !strcmp(argv[1], "named");
    int fd = named ? open("named.txt", O_CREAT | O_TRUNC | O_RDWR, 0600)
                   : open(".", O_TMPFILE | O_RDWR, 0600);
    if (fd < 0 || write(fd, "x", 1) != 1 || close(fd)) return 2;
    int marker = open("finished", O_CREAT | O_EXCL | O_WRONLY, 0600);
    if (marker < 0 || write(marker, "ok", 2) != 2 || close(marker)) return 3;
    return 0;
}
C
cc -Wall -Wextra -Werror writer.c -o writer
python3 - "$bin" "$expected" <<'PY'
from pathlib import Path
import json
import subprocess
import sys

exe, version = sys.argv[1:]
marker = Path("finished")
for mode in ("named", "anonymous"):
    target = ["--", str(Path("writer").resolve()), mode]
    raw = json.loads(subprocess.check_output([exe, "observe", *target]))
    assert marker.read_bytes() == b"ok"
    marker.unlink()
    assert raw["schema_version"] == 2 and raw["outcome"]["exit_code"] == 0
    codes = {w["code"] for w in raw["warnings"]}
    assert raw["complete"] is (mode == "named"), codes
    special = "otmpfile_identity_unrepresentable"
    if mode == "anonymous":
        assert "side_effectful_open_identity_divergence" in codes, codes
        if version == "1.0.1":
            assert special in codes, codes
    else:
        assert special not in codes
    path = Path(mode + ".lock")
    proc = subprocess.run([exe, "learn", "--output", str(path), *target],
                          text=True, capture_output=True)
    assert marker.read_bytes() == b"ok"
    marker.unlink()
    if mode == "named":
        assert proc.returncode == 0 and path.stat().st_size, proc.stderr
        assert json.loads(path.read_bytes())["payload"]["tool"]["version"] == version
    else:
        assert proc.returncode == 2 and "ExecSurface: ERROR" in proc.stderr, proc.stderr
        assert not path.exists() and not path.is_symlink()
        retained = Path("named.lock")
        original = retained.read_bytes()
        check = subprocess.run([exe, "check", "--baseline", str(retained), *target],
                               text=True, capture_output=True)
        assert marker.read_bytes() == b"ok"
        marker.unlink()
        assert check.returncode == 2 and "ExecSurface: ERROR" in check.stderr, check.stderr
        assert retained.read_bytes() == original
        if version == "1.0.1":
            assert "O_TMPFILE" in check.stderr and "O_TMPFILE" in proc.stderr
        print("CHECK", version, "anonymous native=0 cli=2 retained=unchanged")
    print("LEARN", version, mode, "native=0", "cli=" + str(proc.returncode),
          "baseline=" + str(path.exists()), "warnings=" + ",".join(sorted(codes)))
PY
