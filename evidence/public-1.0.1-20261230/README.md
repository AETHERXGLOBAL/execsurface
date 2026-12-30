# ExecSurface 1.0.1 public release record

30 December 2026 · AETHER X GLOBAL

[Release and binary](https://github.com/AETHERXGLOBAL/execsurface/releases/tag/v1.0.1) · [Rust package](https://crates.io/crates/execsurface/1.0.1) · [Build attestation](https://github.com/AETHERXGLOBAL/execsurface/attestations/88798249) · [Release workflow](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52709172156) · [Try a change](https://github.com/AETHERXGLOBAL/execsurface#try-a-change-you-can-see)

The stable tag and the moving Action channel resolved to [`7c6ff9324b7277d12ee7fd7f813150faea45c84a`](https://github.com/AETHERXGLOBAL/execsurface/commit/7c6ff9324b7277d12ee7fd7f813150faea45c84a) after promotion. The Linux archive SHA-256 is `3d79096a9de7f115fe5e7620bbd128a7a63fea6f80f01b879c15923ce4c86ad7`. [Publication metadata](publication.json) includes all eight registry digests. The previous [v1.0.0 release](https://github.com/AETHERXGLOBAL/execsurface/releases/tag/v1.0.0) is preserved.

## What was verified

1. [Product changes](https://github.com/AETHERXGLOBAL/execsurface/tree/97b8971fd0d3c25aaa3e4ed43d5755b931b4f58b/evidence/execsurface-1.0.1-20261230) provide consumer monitoring, an executable example and diagnostics for anonymous file opens. [Release preparation #198](https://github.com/AETHERXGLOBAL/execsurface/pull/198) made registry verification a prerequisite for moving the stable channel. The [separate internal qualification](https://github.com/AETHERXGLOBAL/execsurface/tree/253c9fb0b9a50e3066d1e65f972d3ad0d02d44c9/evidence/qualification-1.0.1-20261230) covered 149 offline cases and the hosted results. No independent external validation is claimed.
2. The first packaging preflight expected a local archive that the dry run did not leave behind. An explicit packaging step fixed [that check](package-preflight-correction.json). Local fixture hashes are separate from published package identities.
3. The [first registry job](registry-attempt-1.json) stopped after five HTTP 403 responses on the first upload. The stable channel stayed on 1.0.0. Resuming the failed and dependent jobs preserved the GitHub archive, attestation and immutable tag. Temporary access covered only version updates for the eight existing packages and was revoked after verification.
4. The [successful registry job](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52709172156/job/163134253066) checked the public archives, metadata, source contents and exact clean installation before promotion. All seven applicable stable workflow jobs passed. The prerelease job was skipped. The [moving Action test](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52709172156/job/163134858981) exercised PASS, REVIEW, BLOCK and ERROR, including the expected failures.
5. [Public consumer tests](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52711802572) subsequently exercised the release archive, registry installation and `@v1`. The [registry preflight](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52711802548/job/163135630129) reported the same eight published digests. [Weekly monitoring](https://github.com/AETHERXGLOBAL/execsurface/actions/workflows/public-consumer-smoke.yml) is configured for Wednesdays at 04:23 UTC. The recorded pull request and push runs do not establish a scheduled execution.

[Replay with ReproCert 1.1.0](paired) to see how the eight-record extract, a missing package row and a stale report produce PASS, FAIL and INCONCLUSIVE respectively. A second internal check matched the captured rows to the registry log, rechecked all eight evidence file hashes and verified the three certificates against the claims. The replay operates on the job extract. Archive downloads and comparison happened in the hosted job.

## Installation and boundaries

On Linux x86_64 with native `ptrace`, use Rust 1.82 or later on Ubuntu 22.04 or 24.04. Run the last line from a [v1.0.1 checkout](https://github.com/AETHERXGLOBAL/execsurface/tree/v1.0.1).

```bash
cargo install execsurface --version '=1.0.1' --locked &&
test "$(execsurface --version)" = "execsurface 1.0.1" &&
execsurface doctor &&
bash scripts/try-execsurface.sh
```

The binary and remote Action target Ubuntu 24.04 or a comparable glibc 2.39 environment. The example checks PASS → REVIEW → PASS without replacing the baseline. PASS measures behavioral drift. Check the command's own exit status separately. An anonymous `O_TMPFILE` open with incomplete identity still results in ERROR (2). The updated tool explains that condition and refuses the incomplete baseline.

[Timing data](performance.json) from [one hosted job](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52707829313/job/163122461361) covers seven trials per mode for each short workload. Tracing changed the median time from 0.160 to 0.840 seconds for the shell check, from 0.178 to 0.889 for Python and from 0.164 to 0.869 for the file workload. The ratios were 5.25×, 5.01× and 5.30×. These results describe that runner and those commands only.

## Integration results

| Stage | Hosted workflows | Jobs passed |
| --- | ---: | ---: |
| [Product changes on main](ci-product-main.json) | 8 | 22 |
| [Release preparation PR](ci-arming.json) | 12 | 36 |
| [Exact stable source on main](ci-release-source.json) | 8 | 20 |
| [Installation documentation PR](ci-docs.json) | 11 | 34 |
| [Published instructions on main](ci-docs-main.json) | 7 | 18 |

The release transaction is listed separately in [publication.json](publication.json). All 39 checks on the documentation PR passed, including analysis checks alongside the workflow jobs. The [documentation merge](https://github.com/AETHERXGLOBAL/execsurface/commit/5e96c3cf8fe259dbb2969607970f6416e0df4c5a) matches the reviewed tree. The [post-merge consumer run](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52713068789) passed all three entry points. The release tags still identify the earlier source commit.

## Reproduce the checks

The CI files link to individual workflows and job IDs. [Selected job output](selected-job-lines.json) is an extract. The [manifest](manifest.json) records repository changes by integration and evidence by relative path. The two sections have distinct source roots. Retrieve the expected manifest SHA-256 separately from [PR #199](https://github.com/AETHERXGLOBAL/execsurface/pull/199). With the exact evidence directory and a trusted copy of the verifier, run the following command before adding files. Use the recorded file bytes with LF endings.

```bash
python3 verify_record.py "${EXPECTED_MANIFEST_SHA256:?Set the digest recorded in PR 199}"
```

The verifier checks the manifest and every evidence file in this directory. To check integrations separately, compare each listed source blob at the given PR head to its recorded size, SHA-256 and Git object ID.

For the supplementary offline fixtures, use a clean parent directory and Python 3.11 or later with PyYAML, Bash, jq and Git. Inspect scripts before execution. Copy `arm-ex-verification` into the parent and copy `documentation` there as `ex-docs-verification`. Use the integration paths in the manifest to populate `arm-ex` and `ex-docs` with only the changed files at the heads of #198 and #199 respectively, preserving paths. Populate their `-base` counterparts from the corresponding base commits, omitting absent files. Put the tagged `crates/execsurface-cli/tests/v1_stable_contract.rs` at that same relative path under `ex-work`. Then run from the parent directory.

```bash
set -eu
python3 arm-ex-verification/fixture.py
python3 arm-ex-verification/order.py
python3 ex-docs-verification/docs_check.py
python3 ex-docs-verification/transition.py
```

The two fixtures each exercised 84 assertions in disposable repositories with simulated hosted metadata. The ordering test evaluates explicit workflow conditions locally. The documentation check covered 121 internal links including 18 section targets, 54 Bash examples and six YAML snippets. External pages are outside that local link check. Authoritative publication results come from the hosted release and consumer jobs.
