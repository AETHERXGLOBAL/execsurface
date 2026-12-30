# ExecSurface 1.0.1 · Source qualification

30 December 2026 · [PR #197](https://github.com/AETHERXGLOBAL/execsurface/pull/197) · [source](https://github.com/AETHERXGLOBAL/execsurface/tree/bd110390fc9c2706236353a2c39dccae39a84776) · [previous evidence](https://github.com/AETHERXGLOBAL/execsurface/tree/1bd18f75940d6f34f494445360128a5a321bb4ef/evidence/anonymous-open-v1-20261230)

**Integration result** — 14 pull request workflows and 36 jobs succeeded. The installed source build now explains a specific Linux temporary-file error. File identity remains unresolved in this case. All public v1.0.0 artifacts and the Action selector stay unchanged in this change set.

| Check | Observation |
| --- | --- |
| [Source CLI](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52703933534/job/163109715631) and [released binary](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52703933682/job/163109717420) | Both learned an ordinary named write (0). An anonymous write completed successfully but learning returned ERROR (2) and left no baseline. Checking it against an existing baseline returned ERROR (2) and preserved the file. Only 1.0.1 requires a targeted O_TMPFILE message on both paths. |
| [Consumer walkthrough](https://github.com/AETHERXGLOBAL/execsurface/blob/bd110390fc9c2706236353a2c39dccae39a84776/scripts/try-execsurface.sh) | PASS (0), controlled extra executable REVIEW (10), PASS (0). The native commands succeeded and the lock bytes stayed fixed. Both the released and installed source paths passed. |
| [Observer cases](https://github.com/AETHERXGLOBAL/execsurface/blob/bd110390fc9c2706236353a2c39dccae39a84776/crates/execsurface-observe/tests/anonymous_open_snapshots.rs) | Four default and six feature integration tests passed. Live controls covered a duplicate, closure and descriptor reuse, successful linking and a pre-existing link destination. Two open-time samples agreed with independent fstat. Three unrelated clone harnesses were ignored by the default workspace command. |
| [Upgrade and rollback](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52703933425/job/163109715721) | The immutable 1.0.0 download passed the pinned checksum and attestation checks. Each version consumed the other version's ordinary baseline, detected drift and preserved bytes. Historical Alpha.6 checks remained active. |
| [Registry packaging](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52703933481) | The existing lockfile regeneration requirement detected ten transitive or direct registry version changes on [the earlier attempt](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52703339793). The [actual resolver diff](registry.patch) was applied and the unchanged packaging gate passed. The Rust 1.82 floor job passed. The full registry publication sequence was not invoked. |

## Repeat the checks

Use an ordinary Linux x86_64 account with ptrace and a filesystem supporting O_TMPFILE, Rust, Bash, Python 3 and a C compiler. In a checkout of the tested source run the commands below. Run the last two commands with the verified 1.0.0 binary as well, passing 1.0.0 as its version to the second script.

```bash
bash scripts/test-public-v1.sh
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace --all-targets
cargo clippy --locked -p execsurface-observe --features m8-parity-internal --all-targets -- -D warnings
cargo test --locked -p execsurface-observe --features m8-parity-internal --lib anonymous_open
cargo test --locked -p execsurface-observe --features m8-parity-internal --test anonymous_open_snapshots
cargo install --locked --path crates/execsurface-cli --root ./trial
bash scripts/try-execsurface.sh ./trial/bin/execsurface
bash scripts/test-unnamed-file.sh ./trial/bin/execsurface 1.0.1
```

The independent internal [assessment script](independent/rust_and_fixture.py) takes the original base checkout and tested source as arguments. The [report](independent/inspection.json) covers version pins, dependency graph, shell checks, compilation of a disposable C fixture and successful named and anonymous writes. Its process exit was 0. Rust and actual tracing ran in GitHub Actions.

## Decision scope

The separate static review found no integration blocker. The new error uses constant text without raw paths. The original guard and raw v2 meanings remain intact. In-memory samples are diagnostics with a 256-entry limit. They provide no general lifetime or cross-run identity. [Issue #195](https://github.com/AETHERXGLOBAL/execsurface/issues/195) remains open. No original external workload rerun or independent adoption is claimed.

The change builds 1.0.1 from source. It leaves the release request, immutable versions, publication privileges and stable pointer untouched. A default branch integration enables the Wednesday 04:23 UTC consumer check. The observed event was a PR. Roll back with a reviewed revert and use the prior immutable release. Keep the consumer's native command success check.

[History and job outcomes](ci-history.json) link all three heads in this phase, including the packaging failure. [Log extracts](jobs.json) preserve observed outcomes with runner prefixes removed. The exact source is `bd110390fc9c2706236353a2c39dccae39a84776`, tree `d7e0dc64220f62eec5a7bf7c32a7a11080331a2b`. The GitHub test merge tree matched. [Integrity inventory](manifest.json) lists the 29 changed files and retained evidence by size, SHA-256 and Git blob ID, excluding itself. Retain this sanitized public evidence branch and the prior linked record with the PR, independently of hosted job log expiry. No private traces are required.
