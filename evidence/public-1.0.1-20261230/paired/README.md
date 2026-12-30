# Check a public release record with ReproCert 1.1.0

This offline demonstration starts from the eight VERIFIED rows in the [ExecSurface 1.0.1 registry job](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52709172156/job/163134253066). See [the job extract](release-job.json), [release metadata](../publication.json) and [selected CI output](../selected-job-lines.json). The records agree on eight archives, 140,443 compressed bytes and 16 Rust files.

| Input | Expected and observed claim | Run exit | Certificate verification exit |
| --- | --- | ---: | ---: |
| [Eight matching package records](intact) | PASS | 0 | 0 |
| [CLI row removed](removed) | FAIL | 1 | 0 |
| [Earlier positive report beside the claim, no new output](stale) | INCONCLUSIVE | 3 | 0 |

The observer checks package membership, version, source revision, positive sizes and file counts, and digest format. The claim checks the source, job ID, conclusion and both counts. It declares the report as a fresh output and explicitly allows only the two static inputs. The stale case exits normally without writing the report in the fresh directory. An application that copies old values into a new file can still misrepresent their age.

The hosted release job downloaded and checked the archives. This replay reads the captured record offline. It does not fetch packages, execute the Rust observer, recompute the archive digests or authenticate the producer. A valid certificate can preserve a failing or inconclusive result. See [ReproCert distribution evidence](https://github.com/AETHERXGLOBAL/reprocert/tree/3a7fb40c63546dfe55c4ec0a5f98f4e7671c7331/evidence/public-1.1.0-20261230).

## Verify the saved records

Run the following commands from this folder with a fresh Python 3.11–3.14 environment. Inspect the scripts before running them. The original run used [the tagged ReproCert source](https://github.com/AETHERXGLOBAL/reprocert/tree/e308e98bd07e577870f78ee968205047ad256516). The equivalent install command pins the public distribution.

```bash
set -eu
python -m pip install "aetherx-reprocert==1.1.0"
for scenario in intact removed stale
do
  (cd "$scenario" && python -m reprocert verify certificate.json --claim claim.json --evidence-root .)
done
```

## Recreate all three scenarios

Use a clean directory for each replay. Leave Python assertions enabled. Only the following three files are inputs. The script creates scenario directories, checks exit codes and verdicts, then verifies each certificate.

```bash
set -eu
demo="$(mktemp -d)"
cp observe.py replay.py release-job.json "$demo/"
(cd "$demo" && python replay.py)
```

Compare the observed outcomes to [replay.log](replay.log). Expect new run directory names and certificate digests. Git does not track empty directories. The missing output in the stale case is intentional.
