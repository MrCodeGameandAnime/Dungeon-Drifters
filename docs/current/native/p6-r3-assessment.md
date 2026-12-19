# P6 Revision 3 | Adoption assessment

**Disposition: REVISE.** Retain the canonical production defaults. The
experiments establish feasible isolated mechanisms, not a qualified integrated
resource-delivery configuration. No finalist is approved for adoption.

## Evidence and boundaries

The frozen control is `a8a93efd4bd54e35ab0d27f4299dbeec50e63891`.
The isolated R2 atlas host was rebuilt from
`0cd651cd2c568df17a08d93840d34ee231a77c4a` plus the archived R2 and
benchmark-only Rest corrections. It is not the production renderer. The
[experiment index](p6-r3-evidence-index.json) pins each archive, patch and
measurement source; the archives retain the measured working-tree identities
and artifact hashes. The [portable summary](p6-r3-assessment.json) contains
paired ratios and 95% bootstrap intervals without machine-local paths. The
[results](p6-r3-results.md) give the collection commands and individual
qualification limitations. Source identities in the index refer to the
committed base of each measured working tree, not a claim that every experiment
was committed before measurement.

| Track | Result | Decision |
|---|---|---|
| R3.1 attribution | PNG decode dominated native first-scene work; browser decode spans overlap. | Keep the measurement boundaries; do not sum overlapping spans. |
| R3.2 browser overlap | Canonical Rest 1.272x (1.179-1.476); atlas overlap was inconsistent. | Withdraw overlap runtime patch. |
| R3.3 native workers | Two workers improved full-barrier Branoc to 0.791x (0.538-0.894) and Zhaivra to 0.790x (0.560-0.824). | Useful isolated preparation, not a first-scene or physical pass. |
| R3.4 upload pacing | Adaptive pacing reduced maximum upload work; Branoc first scene was 1.045x and Rest 1.105x versus drain. | No consistent cold benefit; diagnostic cost estimates only. |
| R3.5 demand metadata | Repeat builds matched; 8,877 native checks and 617 Wasm/native samples passed. | Static description is feasible; dynamic decisions remain with the evaluator. |
| R3.6 scheduling | Source-bound screens recorded no holds, but earlier browser prototype held three frames. | Wide intervals and uneven case results; no policy selected. |
| R3.7 grouping | Browser requests fell 17-20%, but isolated native grouped scene was 1.378x / 1.441x / 1.352x for Branoc / Zhaivra / Rest. | Reject grouping on this host. |

The native grouped-scene intervals were 1.266-1.422, 1.267-1.556 and
1.330-1.360 respectively. Logical texture bytes rose 1.359x, 1.543x and
1.922x because the isolated host uploads a shared page per clip. Logical
texture sizes are not measured GPU residency. Five-pair atlas and worker
screens and three-pair scheduling screens are not the required 20/40-pair cold
qualification. The browser and native scene boundaries differ.

## Qualification

**Architecture:** Shared evaluator and host-local ownership remain viable;
no gameplay or persistence authority moved. Optional benchmark code and inert
patches do not change ordinary builds. **Correctness:** Fresh builds, shared
core 2/2 and Windows 6/6 CTests, 56 presentation tests, 8 native Python tests,
39 battle tests, 10 projection/movement tests and 18 P6 assessor tests passed.
The built browser passed reference, lifecycle, fallback, live and packaged
smokes. The isolated atlas visual checks passed 18 browser and 12 native
captures, including the two-pixel negative control; Wasm/native parity passed
617 samples. The proof-disabled Windows journeys reached the Hub for all four
starters. See the results for the proof-host-only Azhvielle assertion limitation.

**Performance:** No single integrated configuration has passed all host,
starter and workload gates. **Physical qualification:** Not run for an R3
finalist. No physical Android, Windows controller, camera, warm/soak or
full cold pass is claimed. **Adoption:** Not ready; production defaults and
canonical artwork stay unchanged. #60 and #62 remain open for owner review.

## Reproduction and rollback

From `root/`, with the frozen control and clean build created as in the
[plan](p6-r3-implementation-plan.md), use a new output path:

```powershell
python presentation/tests/p6.py assess --run $o --baseline $baseline --self-test
python presentation/tests/r3.py assess --baseline $baseline --run $o --self-test
python presentation/tests/r3.py assess --baseline $baseline --run $o --out "$o/decision-a.json"
python presentation/tests/r3.py assess --baseline $baseline --run $o --out "$o/decision-b.json"
Get-FileHash "$o/decision-a.json", "$o/decision-b.json" -Algorithm SHA256
```

Assessment exit 1 means REVISE, 2 means missing or inconclusive evidence,
and 3 means invalid input. The current summary is
`cddea7809cec532c49e96158f95a132c5e3aeae6bd1fd4ffd5140462aba95a3c`.
The ordinary browser and Windows paths do not enable the experimental
selectors. To withdraw a local experiment, use the ordinary build and do not
apply the archived patches or package the experimental atlases. Preserve the
measurement archives and historical commits.

The smallest next decision is whether to investigate shared native page
ownership in the isolated host before considering grouped atlases again. That
would require new measured evidence; it is not authorized adoption. If a
viable finalist is later selected, bind the actual host adapter and artifact
identities to P6 collection before running cold gates, then warm, lifecycle,
soak and physical gates. Do not substitute the existing short screens.
