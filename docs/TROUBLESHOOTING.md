# ExecSurface Troubleshooting

Start with:

```bash
execsurface doctor
```

The doctor is diagnostic only. It never changes privileges, ptrace sysctls or host security configuration.

## Unsupported OS

**Symptom**

`doctor` reports a non-Linux OS.

**Action**

Use a Linux x86_64 environment. Stable `v1.0.1` does not claim macOS or Windows support.

Do not treat a compatibility layer as an officially supported observer unless it has separate evidence.

## Unsupported architecture

**Symptom**

`doctor` reports an architecture other than `x86_64`.

**Action**

Use a Linux x86_64 runner/host. No arm64 release is claimed in stable `v1.0.1`.

## ptrace restrictions

**Symptom**

`doctor` reports that the ptrace observer is unavailable or cannot produce complete evidence.

**Action**

1. Confirm you are running the command directly on Linux x86_64.
2. Confirm the environment allows a process to trace the child it launches.
3. If this is a container, review the container/runtime security policy.
4. If an organization policy intentionally blocks ptrace, use an approved runner rather than weakening the policy blindly.

ExecSurface does not automatically run as root, add capabilities, or change `kernel.yama.ptrace_scope`.

## Observer ERROR

**Symptom**

ExecSurface exits 2 or prints `ExecSurface: ERROR`.

**Action**

Read the emitted observer/comparability error first. ERROR is deliberately distinct from PASS.

Common causes include:

- incomplete observation;
- unreadable required metadata;
- unsupported platform/backend;
- baseline mismatch;
- invalid policy.

Do not convert ERROR into PASS in CI.

## Baseline schema mismatch

**Symptom**

A lockfile is rejected because its schema/digest format is not current.

**Action**

Do not hand-edit the lockfile version.

Relearn the baseline with the current binary:

```bash
execsurface learn -- /bin/bash -lc 'YOUR COMMAND'
```

Then review the new evidence before replacing the accepted baseline.

## v1 → v2 baseline migration

M6.5 changed execution-surface meaning by adding actual fd-attributed read/write effects and causal execution chains.

v1 lockfiles are intentionally **not** reinterpreted as v2.

Relearn with the current stable release and review the new surface.

See [M6.5 Schema Migration](milestones/M6_5_SCHEMA_MIGRATION.md).

## Wrapper mismatch

**Symptom**

A local baseline and GitHub Action run are incomparable or unexpectedly different.

**Cause**

The public Action executes:

```text
/bin/bash -lc <command>
```

**Action**

Learn locally with the identical wrapper:

```bash
execsurface learn -- /bin/bash -lc 'YOUR COMMAND'
```

`execsurface init --command "YOUR COMMAND" --github-actions` prints the exact matching learn/check commands.

## Policy parse errors

**Symptom**

ExecSurface exits 2 before producing a policy verdict.

**Action**

- verify valid JSON;
- verify `schema_version`;
- remove unknown fields;
- use policy v2 for `file_read` / `file_write` matchers.

Do not replace an invalid policy with an implicit allow-all rule.

## Unexpected REVIEW

**Meaning**

REVIEW means observed drift exists and the applicable policy requires review. It is not a malware verdict.

**Action**

1. Re-run only if the workload is expected to be deterministic.
2. Inspect added/removed/changed findings.
3. Identify whether the change is expected.
4. Update policy only if the behavior is intentionally allowed.
5. Relearn a baseline only when the accepted execution surface itself has intentionally changed.

Do not relearn automatically just to make REVIEW disappear.

## Evidence incomplete or truncated

**Symptom**

The observer reports incomplete evidence, an event-budget warning, or canonicalization refuses the observation.

**Action**

Treat the run as ERROR.

If the workload legitimately exceeds the supported observation envelope, preserve the evidence and report the case. Do not weaken fail-closed behavior.

### Anonymous temporary files on Linux

An open with `O_TMPFILE` supplies a directory and can return an unnamed regular
file. The kernel may show the descriptor as `#<inode> (deleted)`. The directory
and the displayed descriptor path cannot identify that file across runs.

ExecSurface 1.0.1 reports `otmpfile_identity_unrepresentable` when the observer
pairs a successful open with `O_TMPFILE` entry flags, excluding path-only opens.
The separate `side_effectful_open_identity_divergence` warning can also occur
for other reasons. A warning from an older build or a path suffix alone cannot
establish the flags used by that workload.

When this warning makes normalization fail, `learn` and `check` name `O_TMPFILE`
in the ERROR (2) diagnostic without adding the observed path. Version 1.0.0
reported a generic incomplete observation. The target may have succeeded.
Keep the accepted baseline intact and retain any raw evidence privately.

Check the recorded open flags and share only a redacted reproducer with the
platform and filesystem type. Do not normalize the file to its parent directory,
discard its writes or approve a baseline from the incomplete run.

To compare a named file with an unnamed one in a [v1.0.1 checkout](https://github.com/AETHERXGLOBAL/execsurface/tree/v1.0.1), use Bash, Python 3, a C compiler and a temporary filesystem that supports `O_TMPFILE`.

```bash
bash scripts/test-unnamed-file.sh "$(command -v execsurface)" 1.0.1
```

This test expects the writer to succeed in both cases. Only the named file
should yield an accepted baseline. Checking the unnamed case must leave the
named baseline unchanged.

The internal `m8-parity-internal` experiment samples metadata at successful
open exits in memory. It retains up to 256 samples with matching entry events
and counts missing entries or excess samples as omitted. Samples cannot prove
continuity after descriptor reuse, concurrent changes or later linking. They
grant no additional baseline or verdict authority. See [issue #195](https://github.com/AETHERXGLOBAL/execsurface/issues/195).

To reproduce the descriptor cases from a source checkout on Linux x86_64,
use a temporary filesystem that supports `O_TMPFILE` and linking through
`/proc/self/fd`. Run the tests without elevated privileges.

```bash
cargo test --locked -p execsurface-observe --features m8-parity-internal --test anonymous_open_snapshots
```

One fixture keeps a duplicate open while an ordinary file named
`#123 (deleted)` takes the original descriptor number. Two others try to
give the anonymous file a name with `linkat`. A successful link leaves the
open-time sample at zero links and adds a namespace warning. An existing
destination blocks the link and must keep its prior contents. All three
observations stay incomplete. A filesystem or tracing failure prevents
qualification of the affected case.

## CI differs from local

Common reasons:

- different executable paths or toolchain;
- different home/workspace/temp roots;
- shell startup behavior;
- different dependency/cache state;
- different Linux/runtime policy;
- different observer capabilities.

Use the same command wrapper and keep declared normalization roots deliberate.

Do not add broad wildcard normalization merely to force local/CI equality.

## Release checksum mismatch

**Action**

Do not run the binary.

Delete the downloaded files and download the release again from the official repository.

Verify the current stable release asset:

```bash
sha256sum -c execsurface-v1.0.1-x86_64-unknown-linux-gnu.tar.gz.sha256
```

Optionally verify GitHub build provenance:

```bash
gh attestation verify execsurface-v1.0.1-x86_64-unknown-linux-gnu.tar.gz \
  -R AETHERXGLOBAL/execsurface
```

An attestation proves provenance, not safety.

## GitHub Action cannot download the release

The stable Action consumes the immutable `v1.0.1` release asset.

Check:

- outbound access to `github.com`;
- `curl`, `tar` and `sha256sum` exist on the runner;
- the runner is Linux x86_64.

For repository development only, `uses: ./` uses a source build.

## Still blocked?

Read [SUPPORT.md](../SUPPORT.md) and open a focused issue without secrets, tokens, private file contents or confidential paths.
