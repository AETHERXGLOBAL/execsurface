# ExecSurface anonymous opens and public v1 checks

30 December 2026 · [Draft PR #197](https://github.com/AETHERXGLOBAL/execsurface/pull/197) · [Tested source](https://github.com/AETHERXGLOBAL/execsurface/tree/fada6bf58f75a7ac943490471ef04ce4ff7c8f76)

**Result** — 10 of 10 pull request workflows succeeded, covering 24 of 24 jobs. The live Linux tests distinguish temporary file opens and keep ambiguous observations ineligible for a baseline. Positive baseline support for this case remains open in [#195](https://github.com/AETHERXGLOBAL/execsurface/issues/195). No release, branch protection, tag or default branch was changed.

| Evidence | What it covers |
| --- | --- |
| [Rust job extract](observer-job.json) · [original job](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700476946/job/163098388230) | Four default integration checks and three internal integration checks passed. Three focused internal unit tests passed, including two also seen in the default run. |
| [Stable consumer smoke](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700476905) · [selected logs](selected-jobs.json) | Downloaded release and checksum, attestation step, locked registry install, stable Action with expected PASS, REVIEW, BLOCK and ERROR. Stable Action resolved to `e70169b959f2163715090c371335fa6c5591e3e4`. |
| [Technical evaluation](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700476887) · [offline resolver checks](resolver.log) | Published 1.0.0 evaluation and controlled drift. Six local tag controls succeeded, including negative cases for an alpha, a branch alone, divergent commits and a missing channel. |
| [CI history](ci-history.json) · [file inventory](manifest.json) | All three PR revisions, workflow links, job IDs, outcomes and non-successful steps. Inventory includes SHA-256 and Git blob IDs of the 14 changed files and this evidence except the manifest itself. |

See [outcomes and failure extracts](outcomes.json) for the source tree, process results, scope, public access and retention.

## Interpretation

The successful `O_TMPFILE` diagnostic requires the observed full flag combination and excludes path-only opens. A failed attempt, an ordinary directory and an ordinary named create have their own controls. Under `m8-parity-internal`, the fixture compares two simultaneous unnamed descriptors to independent `fstat` results. A dropped entry cannot borrow a retained sequence. Missing metadata and overflow have explicit handling. Three existing clone harnesses were ignored by the default workspace invocation and are excluded from these test counts.

Internal metadata is limited to 256 exit samples. The snapshot has no policy authority. Shared descriptor tables may change between the stop and the read. Later reuse, links, aliases and cross-run identity require separate evidence. This work did not rerun the original external workload with a released fix or change the public raw v2 contract. Retain ERROR and the original diagnostics when observation is incomplete. Requalify the original scenario before any broader claim.

The proposed weekly consumer check runs on Wednesdays at 04:23 UTC after adoption on the default branch. The observed run used a pull request event. No scheduled invocation is claimed. The consumer tests exercise the published channel while the new observer is tested from source.

## Revision history and replay

1. [First attempt](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700080157) failed formatting at two new Rust hunks. Four workflows failed.
2. [Second attempt](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700310184) reached the existing policy boolean guard flagged by Clippy. Three workflows failed. The equivalent `is_none_or` expression passed the Rust 1.82 floor check.
3. [Final CI](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700476946) succeeded with Rust 1.100.1. The recursive tree of the observed pull request test merge `5c5045c5c5645bcd5e58ec941010b7bb487df1ec` matched head `fada6bf58f75a7ac943490471ef04ce4ff7c8f76` against base `08ded5f3d49318ea9f77bd746a7e564326ebc075`. This is a temporary test merge.

Run on a Linux x86_64 host with the repository toolchain, permitted ptrace and a filesystem supporting unnamed temporary files. Rust execution was performed in GitHub Actions. The tag resolver was also exercised locally.

```sh
bash scripts/test-public-v1.sh
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace --all-targets
cargo clippy --locked -p execsurface-observe --features m8-parity-internal --all-targets -- -D warnings
cargo test --locked -p execsurface-observe --features m8-parity-internal --lib anonymous_open
cargo test --locked -p execsurface-observe --features m8-parity-internal --test anonymous_open_snapshots
```

The excerpts retain relevant lines with timestamps and terminal formatting removed. Use the linked workflow runs for the original logs while available. The separate evidence branch descends from the tested source. Discard the candidate if the baseline guard weakens or a sample is attributed to the wrong entry.
