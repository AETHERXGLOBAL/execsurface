# crates.io Publishing

ExecSurface uses GitHub Releases as its checksum-verifiable, provenance-attested binary distribution channel and crates.io as the Rust-native installation channel.

## Current public install

```bash
cargo install execsurface --version "=1.0.1" --locked &&
test "$(execsurface --version)" = "execsurface 1.0.1" &&
execsurface doctor
```

Install [ExecSurface 1.0.1 from crates.io](https://crates.io/crates/execsurface/1.0.1) to build locally. The source requires Rust 1.82 or later. This path supports the documented Ubuntu 22.04 and 24.04 x86_64 environments with native `ptrace` available. Confirm that `execsurface --version` prints `execsurface 1.0.1`.

## Verified publication order

The [v1.0.1 release workflow](STATUS.md#v101-release-evidence) checked the [tagged source](https://github.com/AETHERXGLOBAL/execsurface/tree/v1.0.1), the [public archive](https://github.com/AETHERXGLOBAL/execsurface/releases/tag/v1.0.1), its checksum and provenance, Cargo installation from the tag, and all four immutable Action verdicts before publishing to crates.io. It installed the exact registry version in a fresh directory and exercised the CLI before promoting `@v1`. The last step verified PASS, REVIEW, BLOCK and ERROR through the moving channel.

The first stable release, [v1.0.0](releases/v1.0.0.md), used a different order. Release workflow `37771109825` verified the moving channel before registry workflow `37771295572`. Those run IDs apply only to 1.0.0.

## Publishable crate chain

All eight publishable packages share the exact release version. The workflow publishes dependencies first.

1. `execsurface-model`
2. `execsurface-observe`
3. `execsurface-normalize`
4. `execsurface-baseline`
5. `execsurface-diff`
6. `execsurface-policy`
7. `execsurface-report`
8. `execsurface`

`execsurface-bench` is internal engineering support and remains `publish = false`.

## Consumer smoke path

```bash
execsurface --version
execsurface doctor
execsurface learn -- /bin/bash -lc true
execsurface check -- /bin/bash -lc true
```

## Publication security model

The registry job uses the `crates-io` environment and passes `CARGO_REGISTRY_TOKEN` to the publication step. A publishing token must never be pasted into an issue, chat, commit, log or documentation.

The registry job checks the immutable tag and source, verifies Cargo metadata, runs source and packaging tests, and publishes dependencies in order. On retry it checks which exact versions are already visible. For v1.0.1 it also verifies all eight archive checksums, source revisions, original manifests, packaged instructions and Rust source files. A fresh install and smoke test must still pass.

## Permanence and trust boundary

crates.io versions are effectively permanent and cannot be overwritten. Registry publication proves package availability and bounded source/package identity under the release process. It does not prove that ExecSurface, or software observed by ExecSurface, is safe.
