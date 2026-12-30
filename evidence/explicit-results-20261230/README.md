# ExecSurface · record a result only when the reporter provides one

30 December 2026 · AETHER X GLOBAL

[Public invitation](https://github.com/AETHERXGLOBAL/execsurface/issues/118) · [Prior review](https://github.com/AETHERXGLOBAL/execsurface/tree/dd30464299c8005c0cf31659d9ca1cc51aec7c54/evidence/independent-evaluation-20261230) · [Correction](https://github.com/AETHERXGLOBAL/execsurface/pull/201) · [Manifest](manifest.json)

The invitation was pinned and the issue chooser was opened without submitting a report. The doctor selector showed PASS before any entry. Required text inputs now preserve a blank state and describe the accepted choices, including early termination. This change does not update release files.

[Observed results](record.json) include the intended negative control and the candidate result. [Initial integration](previous-push.json) records the preceding main workflow results. [Candidate checks](checks.json) records the hosted checks for this review.

## Reproduce

Run from this evidence directory with Python 3.12, PyYAML and assertions enabled. Provide trusted checkouts of the two exact commits below.

| Checkout | Commit | Expected local exit |
| --- | --- | --- |
| Before | [b03da56141ea40aeecc3d9c8edc40de593bea228](https://github.com/AETHERXGLOBAL/execsurface/tree/b03da56141ea40aeecc3d9c8edc40de593bea228) | 1 (preselected outcome) |
| Change | [7a90c271341321a7381a3776ae4470ada4ea70e7](https://github.com/AETHERXGLOBAL/execsurface/tree/7a90c271341321a7381a3776ae4470ada4ea70e7) | 0 |

```sh
python3 explicit-check.py execsurface /path/to/checkout
```

The assertion checks for required input fields without a preset value, option list or placeholder. It also checks routing, required declarations and early-stop guidance. The hosted results are structured records with job IDs. No private reports or raw user data are retained. The manifest covers the other files in this Git evidence directory.
