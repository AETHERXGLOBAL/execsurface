# ExecSurface 1.0.1 · Internal Round B and critical review

**[INTERNAL REVIEW] IQ9 decision — INTERNAL_RELEASE_AUTHORIZED**  
30 December 2026 · Scope limited to the controlled release transaction for [PR #198](https://github.com/AETHERXGLOBAL/execsurface/pull/198). The reviewer did not author the candidate or operate the release. This assessment requires the protected merge to preserve the reviewed tree and every subsequent release gate to succeed.

**[NOT EXTERNALLY VALIDATED]** Independent external validation is not claimed.

## Reviewed source

| Identity | Value |
| --- | --- |
| Candidate | `6c1d517bd51f339c800399919b576e3ba6fdec2b` |
| Protected base | `83b37334462a7f6f0d032520d28cb5e84afff23b` |
| GitHub test merge | `5a3309a5b56f2d0c499a69152e5cd661aac40c44` |
| Candidate and test merge tree | `097dbcde2cef2d693e52a6d6eddd58568d53c695` |

The two recursive trees matched across 976 entries, including 842 blobs. The independent test selection verified 51 Git blobs, including all 16 changed paths. This delta adjusts packaging, documents, tests, the request and release controls. Runtime implementation files are unchanged from [the product review](https://github.com/AETHERXGLOBAL/execsurface/tree/97b8971fd0d3c25aaa3e4ed43d5755b931b4f58b/evidence/execsurface-1.0.1-20261230).

## Evidence and decision

**[EXECUTABLE INTERNAL EVIDENCE]** All 41 check reports succeeded. These comprise 36 jobs in 12 pull-request workflows, four dynamic analyses and one CodeQL report. The [qualification run](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52707829313) includes the two source platforms, Rust 1.82, upgrade and rollback, destruction rounds, performance and tag governance. The [arming preflight](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52707829215/job/163122461007) saw all eight versions available, checked eight README bindings and inspected **one** actual locally built model archive. Its VCS commit is the GitHub test merge. The published archives require their own verification.

The previous [failed job](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52707619480/job/163121804477) on `22e5b9717cb9aef6880271b3e6a0d6e0b79387a7` could not find the assumed dry-run archive. The corrected job explicitly builds it in a separate target directory. The original error, corrected output and selected CI excerpts are in `iq9-hosted.json`. The previous 127 offline records at `dc6d4fd18f673a7be8e8ad699abe7981a699f7f0` are retained separately. They predate the README fix and do not qualify this candidate.

After all hosted checks succeeded, the reviewer ran and replayed **149 passing records** on the candidate. The offline fixtures use local Git, synthetic transport, CLI responses, package metadata and archives. The checks exercise the reviewed controls directly.

| Suite | Records | Outcome |
| --- | ---: | --- |
| Round B | 70 | Seven job guards matched the expected policy across 8,016 direct-dependency combinations. Removed prerequisites and permissive failure mutations were detected. |
| Moving-channel lease | 8 | A competing replacement of the tag object on the same commit blocked a stale writer. A fresh update and idempotent retry preserved both immutable tags and the Alpha channel. |
| Request | 10 | The valid request passed. Wrong selectors, duplicate keys, incorrect revision and other invalid requests failed. |
| Registry | 49 | All eight single-package collisions, wrong source identities and stale packaged instructions were rejected. Retry and archive checks behaved as expected. |
| Packaging shell | 12 | A valid model archive could not hide one wrong README path on any of the eight packages. Missing package, absent archive and edited bytes also failed. |

One new cross-layer test combined a cached newer binary, a channel rollback, a wrong-version archive with a valid fixture checksum, and a missing required custody pin. The mismatched binary was rejected. With the correct binary the missing pin prevented the target check, produced a separate ERROR/2 report and left the prior PASS, baseline and policy unchanged. The reviewed lease test initially uses the unchanged shell. For its synthetic positive and racing transitions only, it substitutes the fixture predecessor commit. Expression tests are bounded checks of the job guards. Only the live release can verify hosted transaction behavior.

The stable release policy requires immutable binary, Git install and Action evidence before registry publication, followed by exact registry install and smoke before moving the channel. Both Action checks require PASS, REVIEW, BLOCK and ERROR. Alpha retains its separate ordering. The test updates preserve the historical release and environment limits. No weaker acceptance threshold or expanded runtime claim was identified.

## Bounds and remaining checks

The supported runtime is Linux x86_64 with native ptrace. The hosted anonymous-file observation returned ERROR/2, preserved an existing baseline and refused a new one. It does not establish full anonymous-file identity. Alpha.5 profile 3 rejects a profile 4 comparison as expected. Fixed workloads on one runner showed median observed-to-native ratios of 5.01–5.30 across seven repeats each. These data do not support a general performance claim.

Verify the protected merge and its applicable checks, then verify the immutable version, actual archive, checksum, attestation, Git installation, immutable Action, all eight public crate archives and exact registry installation. Verify the leased moving channel and four Action outcomes before announcing completion. Rollback here was a local rehearsal. This review supplies no evidence of a completed public rollout, external adoption, production reliability or a live rollback.

## Replay

Use Python 3.11 or newer, PyYAML 6, Bash, Git and standard Linux tools. Use a clean local source checkout at the listed commit. From this evidence directory run

```sh
python3 -B replay.py /path/to/6c1d517
python3 -B replay.py --superseded /path/to/dc6d4fd
```

The second command is optional and targets the older source only. The runner expands exact protocol and input bytes from `iq8-inputs.json` into a temporary directory, verifies source blobs and recorded harness hashes, and checks the observed case names and results against the retained records. The historical replay uses the two differing inputs in `iq8-superseded.json`. These offline commands do not invoke GitHub or publish anything.
