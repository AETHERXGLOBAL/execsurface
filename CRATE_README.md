# ExecSurface

**What changed when the command ran again?** ExecSurface records a baseline for a trusted command and reports changes in observed runtime behavior. A change that starts another executable can be visible here even when the command still exits successfully.

## Try it on Linux x86_64

Use a machine that allows native `ptrace`. Install the CLI from the `execsurface` package. The other ExecSurface crates are components of the same workspace.

```bash
cargo install execsurface --version '=1.0.1' --locked
execsurface doctor
mkdir execsurface-demo && cd execsurface-demo
execsurface learn --output accepted.json -- /bin/bash -lc true
execsurface check --baseline accepted.json -- /bin/bash -lc true
execsurface check --baseline accepted.json -- /bin/bash -lc 'true; /bin/echo changed >/dev/null'
```

The unchanged command should give **PASS (0)**. The second check starts an extra executable and should return **REVIEW (10)**. That exit code is intentional. The [automated example](https://github.com/AETHERXGLOBAL/execsurface/blob/v1.0.1/scripts/try-execsurface.sh) checks that returning to the original command restores PASS without changing the baseline.

## What a result means

- A drift verdict and a target's exit status answer different questions. Keep a separate success check for the command itself.
- The target runs during observation. Use trusted commands and review reports for sensitive paths before sharing them.
- A successful anonymous temporary file operation can leave file identity incomplete. The CLI returns **ERROR (2)** in that case and refuses to learn a baseline.

[Release and build provenance](https://github.com/AETHERXGLOBAL/execsurface/releases/tag/v1.0.1) · [Action guide](https://github.com/AETHERXGLOBAL/execsurface/blob/main/docs/GITHUB_ACTION.md) · [Support boundaries](https://github.com/AETHERXGLOBAL/execsurface/blob/main/docs/COMPATIBILITY.md)

AETHER X GLOBAL · Apache-2.0
