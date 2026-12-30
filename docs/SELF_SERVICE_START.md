# ExecSurface — Self-Service Start

No signup, meeting, API key, or AETHER X approval is required.

Stable `v1.0.1` support: **Linux x86_64**.

## Install — recommended path (no Rust required)

Use Ubuntu 24.04 x86_64 or a comparable glibc 2.39 environment with native `ptrace`. For Ubuntu 22.04, use the [Cargo installation](CRATES_IO_PUBLISHING.md#current-public-install).

```bash
VERSION=v1.0.1
TARGET=x86_64-unknown-linux-gnu
ASSET="execsurface-${VERSION}-${TARGET}.tar.gz"

curl -fLO "https://github.com/AETHERXGLOBAL/execsurface/releases/download/${VERSION}/${ASSET}" &&
curl -fLO "https://github.com/AETHERXGLOBAL/execsurface/releases/download/${VERSION}/${ASSET}.sha256" &&
sha256sum -c "${ASSET}.sha256" &&
tar -xzf "${ASSET}" &&
mkdir -p "$HOME/.local/bin" &&
install -m 0755 "execsurface-${VERSION}-${TARGET}/execsurface" "$HOME/.local/bin/execsurface" &&
export PATH="$HOME/.local/bin:$PATH" &&
test "$(execsurface --version)" = "execsurface 1.0.1" &&
execsurface --version &&
execsurface doctor
```

Do not run the binary if checksum verification fails.

## Alternative install — crates.io

```bash
cargo install execsurface --version "=1.0.1" --locked &&
test "$(execsurface --version)" = "execsurface 1.0.1" &&
execsurface --version &&
execsurface doctor
```

Confirm that `execsurface --version` prints `execsurface 1.0.1`. See [crates.io](https://crates.io/crates/execsurface/1.0.1) for the exact package.

## Start in your project

```bash
execsurface init --command "cargo test --locked" --github-actions
execsurface learn -- /bin/bash -lc 'cargo test --locked'
execsurface check --policy execsurface-policy.json -- /bin/bash -lc 'cargo test --locked'
```

`init` creates starter files but does not run your command or silently create a baseline. Review the generated policy and learned baseline before committing them.

## Fast controlled proof

Follow [`QUICKSTART_5_MIN.md`](QUICKSTART_5_MIN.md) for PASS followed by controlled REVIEW drift.

## Independent evaluation

Follow [`INDEPENDENT_EVALUATION.md`](INDEPENDENT_EVALUATION.md). Negative, partial, unsupported, usability, and performance-problem results are welcome.

## If something fails

Run `execsurface doctor`, then use [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md). ExecSurface does not automatically elevate privileges, change ptrace sysctls, or weaken host security settings.

## Product boundary

Stable v1.0.1 supports the documented Linux x86_64 boundary with native `ptrace` as the correctness-reference backend. ExecSurface reports observed runtime execution-surface drift; it does not prove software is safe and is not antivirus, EDR, malware detection, or a sandbox.
