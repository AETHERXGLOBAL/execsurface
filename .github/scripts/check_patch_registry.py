"""Check the eight ExecSurface 1.0.1 publications using the public sparse index."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import time
import tomllib
from urllib.request import urlopen

PACKAGES = ("execsurface-model", "execsurface-observe", "execsurface-normalize",
            "execsurface-baseline", "execsurface-diff", "execsurface-policy",
            "execsurface-report", "execsurface")
VERSION = "1.0.1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fetch(url):
    with urlopen(url, timeout=30) as response:
        require(response.status == 200, url)
        return response.read()


def record(name):
    lines = fetch(f"https://index.crates.io/ex/ec/{name}").splitlines()
    rows = [json.loads(line) for line in lines]
    require(all(row["name"] == name for row in rows), f"{name} index identity")
    require(any(row["vers"] == "1.0.0" for row in rows), f"{name} missing history")
    found = [row for row in rows if row["vers"] == VERSION]
    require(len(found) <= 1, f"{name} duplicate")
    return found[0] if found else None


def verify(name, source):
    row = record(name)
    require(row is not None and row["yanked"] is False, f"{name} unavailable")
    prefix = f"{name}-{VERSION}"
    data = fetch(f"https://static.crates.io/crates/{name}/{prefix}.crate")
    verify_archive(name, source, data, row["cksum"])


def verify_archive(name, source, data, checksum):
    prefix = f"{name}-{VERSION}"
    digest = hashlib.sha256(data).hexdigest()
    require(digest == checksum, f"{name} checksum")
    directory = Path("crates") / ("execsurface-cli" if name == "execsurface" else name)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        names = archive.getnames()
        require(len(names) == len(set(names)), f"{name} duplicate archive entries")

        def read(path):
            member = archive.getmember(f"{prefix}/{path}")
            require(member.isfile(), f"{name} expected ordinary file {path}")
            return archive.extractfile(member).read()

        vcs = json.loads(read(".cargo_vcs_info.json"))
        require(vcs["git"]["sha1"] == source and vcs["git"].get("dirty", False) is False,
                f"{name} source identity")
        require(vcs["path_in_vcs"] == directory.as_posix(), f"{name} source directory")
        package = tomllib.loads(read("Cargo.toml").decode())["package"]
        require((package["name"], package["version"]) == (name, VERSION), f"{name} manifest")
        require(read(package["readme"]) == Path("CRATE_README.md").read_bytes(),
                f"{name} packaged README")
        require(read("Cargo.toml.orig") == (directory / "Cargo.toml").read_bytes(),
                f"{name} original manifest")
        expected = {p.relative_to(directory).as_posix() for p in (directory / "src").rglob("*.rs")}
        actual = {p[len(prefix) + 1:] for p in names
                  if p.startswith(f"{prefix}/src/") and p.endswith(".rs")}
        require(expected and actual == expected, f"{name} Rust source set")
        for path in expected:
            require(read(path) == (directory / path).read_bytes(), f"{name} {path}")
    print("VERIFIED", name, VERSION, digest, len(data), source, len(expected), flush=True)


def main(mode):
    if mode == "preflight":
        pending = "PUBLICATION PENDING" in Path("docs/releases/v1.0.1.md").read_text()
        for name in PACKAGES:
            row = record(name)
            if pending:
                require(row is None, f"{name} version already allocated")
                print("AVAILABLE", name, VERSION)
            else:
                require(row is not None and row["yanked"] is False, f"{name} unpublished")
                print("PUBLISHED", name, VERSION, row["cksum"])
    elif mode == "verify":
        source = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        for name in PACKAGES:
            for attempt in range(6):
                try:
                    verify(name, source)
                    break
                except (OSError, ValueError) as exc:
                    if attempt == 5 or (isinstance(exc, ValueError) and str(exc) != f"{name} unavailable"):
                        raise
                    print("Waiting for registry visibility", name, exc, flush=True)
                    time.sleep(20)
    else:
        raise SystemExit("expected preflight or verify")


if __name__ == "__main__":
    main(sys.argv[1])
