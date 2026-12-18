# P6 | Presentation resource qualification

**Disposition:** REVISE / HOLD. The P5 baseline is
`ade4033feae9d24afe7635ee5d7cbeffc1ae060b`. P6 is an opt-in proof; production
defaults, gameplay and saves are unchanged. Later packages are not qualified by
the attribution checkpoint.

## P6.1: Attribution

The original P5 executables, package, site and asset hashes were frozen before
changing runtime behavior. [Portable measurements](p6-startup-attribution.json)
contain all control pairs, fault outcomes, raw-evidence digests and diagnostic
variants. Raw traces and captures are generated in the ignored run directory;
their digests identify the captured files, not a hosted artifact. Reproduce with
the recipes below on a new machine and retain the run directory with the evidence.

| Historical boundary, five alternating pairs | Legacy median | Proof median |
| --- | ---: | ---: |
| Browser scene startup, Chromium 153 | 309.5 ms | 330.7 ms |
| SDL hidden first present, Intel HD 520 | 516.9 ms | 655.6 ms |

The historical SDL boundary includes preparing the first action before first
present. The separate idle-then-action measurement does not: uninstrumented
median scene/action times were 464.2/42.8 ms legacy and 456.2/159.0 ms proof.
Moving work to the first action is not a startup improvement. The browser
idle-then-action controls measured 287.4/312.8 ms scene ready and 213.6/212.3 ms
to an action-specific DOM pose. DOM mutation and SDL present return are proxies,
not physical display measurements. Browser spans overlap and must not be summed
as a critical path. The proof requested the glue URL twice; the trace showed
decode overlap and one transfer per other resource.

The largest exclusive SDL span in the sampled proof run was PNG decode
(about 384 ms), followed by renderer creation (61 ms), SDL init (50 ms), upload
(40 ms) and window creation (41 ms). Reads were about 13 ms. Plan and bundle
parsing were small in this workload. The predecoded SDL diagnostic moved about
867 ms of work outside the clock and the resident diagnostic moved about 443 ms;
these are attribution controls, **not** qualifying improvements. Browser GPU
residency was not directly observable. The separate module, bundle, decoded and
resident diagnostics likewise exclude their prework.

The 50 ms read, decode, plan, upload/paint and first-action injections were
detected. Missing end markers are rejected. Instrumented timings are diagnostic:
the median browser probe difference exceeded 2%, so uninstrumented controls are
used for performance. The SDL probe splits file read from decode only when
enabled. The controlled modified-glue test reproduced execution before digest
rejection; [#61](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/61)
tracks the opt-in integrity fix. [#58](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/58)
and [#60](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/60) remain
open; [#59](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/59) is
closed and its layout coverage remains required.

The next change should obtain initial dependencies from the evaluator, then move
PNG decoding and uploads into bounded host-owned lifetimes. Reject a change that
merely shifts the same stall to the first action or protects unused textures.

From `root/`, build a fresh run using the commands in the
[execution plan](p6-presentation-resource-management.md), then freeze the original
controls before rebuilding the instrumented benchmark:

~~~powershell
python presentation/tests/p6.py freeze --run $o
python presentation/tests/p6.py freeze-assets --run $o
# Rebuild the benchmark with its test-only probes in the run's win directory.
python presentation/tests/p6.py trace --run $o --baseline $o --host browser --faults
python presentation/tests/p6.py trace --run $o --baseline $o --host windows --faults
~~~

Use `summarize-trace --help` to regenerate the portable summary from the four
recorded inputs. `test_p6.py` checks percentile, bootstrap and span validation;
the full presentation and client controls are still required at later gates.
The detected DualSense is not a completed controller journey; no physical Android
device was connected during attribution.

## Legacy playback correction (#58)

The original queue regression reproduced a missing `battle-1:result:8:2`
victory. The corrected queue retains ordered events, including terminal kinds
without an action key and repeated actions on distinct targets. It rejects
duplicate IDs, gaps, foreign battles and the immediately repeated batch. The
renderer uses the actor's win/down clips for terminal poses. The queue never
submits gameplay commands.

Separate non-proof SDL builds completed Branoc and Zhaivra to the Hub with
94/84 batches and eight terminal events each. The proof builds also reached the
Hub, but a diagnostic found that the original bounded P5 bundle rejects
unlisted actions and scenes. Its eight accepted batches are not evidence of
complete Approach playback; this limitation must be accounted for before P6
adoption. The original frozen binaries remain unchanged.

## P6.2: Shared dependency query

The browser now reads the evaluator's bounded, sorted dependency list rather
than reconstructing it from event types. The existing picture allocation is
reused for clip IDs. Native and Wasm agreed on 12 cases and 56,949 sampled
pictures, including absent targets, terminals, multi-beat and varied rosters.
Removing a visible clip fails the coverage check. Cancellation and cursor
independence, short buffers and invalid handles remain covered.

Three fresh SDL asset probes measured read, decode and upload separately.
The serial visible-first/conservative-background simulation had no estimated
late first use in the sampled cases. Initial decoded sets ranged from 24.9 to
66.8 MiB; background unions reached 85.7 MiB, with up to 13.6 MiB never sampled.
These are logical PNG RGBA bytes and a sampled schedule estimate, not measured
GPU residency or proof of runtime deadlines. A temporal ABI is not justified by
these results; re-evaluate the bounded policy under P6.3 budget pressure.

The portable result digest is
`2006368b552be1fb9cb12457bc703f406379edd7f78debca662546d37e41592f`.
The Wasm SHA-256 is
`ffd29b60ca30e70971c9ed0aee2d216b154424646ba5247dea4b473e29b2a0ba`.
Regenerate with `p6.py dependencies --run <fresh-run> --baseline <frozen-run>`;
the run needs `core/dd-present-check.exe`, `wasm`, and the built site. The
test-only SDL benchmark can be supplied with `--benchmark`. Raw probes and
asset lists are retained in the run's `results/dependencies` directory.

## P6.3: Verify executable glue before import (#61)

The earlier loader imported the module URL while its separate digest check
was still running. The loader now imports a Blob made from the verified bytes;
the bounded module cache is keyed by the digest. Failed imports are evicted.
The diagnostic warm-module control uses the same verified path. A Playwright
response mutation now rejects `present.mjs` without executing its injected
marker. Packaged relative loading and reload pass. Blob imports require a CSP
that permits `blob:` scripts; if disallowed, the existing Classic fallback
remains available. No production defaults changed.

## P6.7: REVISE

The staged-resource candidate is not adopted. The retained runtime is
`10e3fe044dcb5a00074b1b66c06f0335140bc502` (including #58 and #61), plus
test and evidence changes. No production default, gameplay or save contract
changed. The candidate is identified by that base and the inert
[resource experiment](p6-resource-experiment.patch), SHA-256
`73ab956e3925dab53a0087a61321bb65f0d70664aa8ba414d3735ad97ca69bbb`.
The separate [startup overlap experiment](p6-startup-overlap-experiment.patch)
has SHA-256 `9daf5ce14256c3cffba4e12ffa05c1f2a70a937e3634619772b9f96dff627afc`.
Both patches were checked against the base; neither is applied to the runtime.

### Matched results

Fresh SDL processes retained OS cache. Browser runs used fresh contexts in a
shared Chromium 153 process with no-store HTTP. Windows used D3D11 on Intel
HD 520; primary size was 1280x720. Scene and interaction are software proxies,
not external display or input timings. Ratios use medians and 10,000 paired
bootstrap resamples (seed 604). The visible interval crossed 1.10 at 20 pairs,
so it was extended to 40. Controls and per-pair values are in the
[portable report](p6-qualification.json).

| Host and comparison | Control | Candidate | Ratio and 95% interval |
| --- | ---: | ---: | ---: |
| Browser historical scene | 291.5 ms | 376.8 ms | 1.293 [1.220, 1.339] |
| Browser historical interaction | 535.1 ms | 620.7 ms | 1.160 [1.118, 1.212] |
| Browser equal-work scene | 297.2 ms | 369.5 ms | 1.243 [1.196, 1.313] |
| Browser equal-work interaction | 523.9 ms | 593.2 ms | 1.132 [1.104, 1.184] |
| Windows hidden historical scene | 453.9 ms | 422.1 ms | 0.930 [0.910, 0.949] |
| Windows hidden historical interaction | 494.6 ms | 569.0 ms | 1.151 [1.118, 1.168] |
| Windows visible historical scene | 677.0 ms | 632.9 ms | 0.935 [0.881, 1.011] |
| Windows visible historical interaction | 727.8 ms | 795.0 ms | 1.092 [1.040, 1.190] |

Browser and hidden rows use 20 pairs; visible rows use 40. The visible
interaction interval remains inconclusive. Logical Windows texture bytes were
62,630,400 control versus 73,025,248 candidate, above the 68,893,440 limit.
These are logical bytes, not measured GPU residency. Matched process peak and
idle retention were not established. The original 10% gates remain binding.
The retained instrumented control executable has SHA-256
`5e0f5ef9e5e41d7f35f3914f4d54f80f4659846eb0ff2db08cd2167d2a385483`.
Its identity was recorded during report preparation; the original timing files
did not embed a per-run executable hash. New collectors bind it before and
after collection.

The independent overlap experiment initialized verified glue and Wasm in
parallel with data verification. Five exploratory pairs measured 285.7 ms
legacy versus 344.0 ms proof scene readiness; same-work medians were 290.4 ms
frozen versus 294.3 ms candidate. This is not a 20-pair qualification. It did
not establish a sufficient historical gain, so it was removed. Its raw
`browser-cold.json` SHA-256 is
`720e62f6d7514d2fab3d49f4b5d221230cdc16f5414ebe17871e6e2466dded10`.

### Correctness and platform limits

The rejected resource candidate passed its 100-cycle image ownership test,
bounded browser lifecycle/background/fallback and live playback checks,
packaged reload, six visual comparisons and the shifted-actor negative control.
The #58 legacy queue correction remains separate and closed. Both starters
reached the Hub in the proof and legacy smoke journeys; proof accepted only
eight bounded batches per starter and used fallback for 77 Branoc and 84
Zhaivra batches. This is not full-Approach proof playback. #59 remains closed
with the existing layout coverage. #61 remains closed with the verified-glue
regression. #60 remains open.

The restored runtime passed clean legacy and proof Windows builds and both
starters' Hub journeys. It also passed 23 presentation tests, eight native
tooling tests, 39 battle-operation tests and ten browser projection/movement
tests. Built-module browser smoke, packaged reload and shared-edit mutations
passed. Timed-harness and cold-collector smoke checks were diagnostic only.

The candidate APK packaged 563 assets and passed arm64/x86_64 16 KiB alignment
checks. Isolated API 35 reported 4 KiB pages but its captured screen remained
on the preparing splash; API 36 reported 16 KiB pages and System UI ANR
prevented reliable focus. Neither establishes a touch journey. No physical
Android handset was available through ADB. A DualSense was detected, but no
physical controller journey or calibrated high-speed recordings were made.
No emulator result is substituted for hardware qualification.

P6.4/P6.5 full staged-resource lifecycle, matched process memory, five paired
60-second warm runs, three paired 30-minute soaks, fresh-browser-process
qualification and physical latency remain unqualified. Browser and SDL
presentation correctness checks do not establish those gates. The collector
and assessor retain missing evidence as HOLD; the observed failures make the
overall decision REVISE. No production adoption or campaign migration is
authorized.

### Reproduction

Export the base with `git archive` into an isolated scratch directory and apply
the selected patch there after checking its SHA-256. Install the pinned build
dependencies described in the [execution plan](p6-presentation-resource-management.md).
Build the candidate and frozen controls in separate output roots. Copy the
current diagnostic collectors into the scratch source if the older patch does
not contain them. From `root/`, the collection commands are:

~~~powershell
python presentation/tests/p6.py resources --run $candidate --baseline $baseline --host browser
python presentation/tests/p6.py resources --run $candidate --baseline $baseline --host windows
python presentation/tests/p6.py qualify --run $candidate --baseline $baseline --host browser --pairs 20 --warm 5 --seconds 60
python presentation/tests/p6.py qualify --run $candidate --baseline $baseline --host windows --pairs 20 --warm 5 --seconds 60
python presentation/tests/p6.py stress --run $candidate --baseline $baseline --host browser --cycles 100 --soaks 3 --minutes 30
python presentation/tests/p6.py stress --run $candidate --baseline $baseline --host windows --cycles 100 --soaks 3 --minutes 30
python presentation/tests/p6_cold.py --run $candidate --baseline $baseline --host browser --output $newBrowser
python presentation/tests/p6_cold.py --run $candidate --baseline $baseline --host browser --fresh-process --output $newProcess
python presentation/tests/p6_cold.py --run $candidate --baseline $baseline --host windows --output $newHidden
python presentation/tests/p6_cold.py --run $candidate --baseline $baseline --host windows --visible --output $newVisible
python presentation/tests/p6.py assess --run $candidate --baseline $baseline --self-test
python presentation/tests/p6.py assess --run $candidate --baseline $baseline --output $newDecision
~~~

The cold collector uses 20 pairs and adds 20 on a crossing interval. The
resource and stress commands require a staged adapter; they reject the retained
runtime because no such candidate passed. Timed collection retains missing
action, process, GPU, visual and physical metrics as gaps. The assessor requires
identity-matched, hash-verified records under `results/qualification/`; without
complete evidence it returns HOLD, never a pass. `p6.py physical` validates a
physical recording directory and its hashes. Complete P6.4/P6.5 measurement
coverage and a successful staged-resource implementation remain outstanding. The portable
report's raw input digests are browser
`7858cecad66b70fda8c137bcd79bc06874ce7de0277b7219c13df1d63e5009af`,
hidden `95754ae0ae29dcd9a0b70f7e099d8d2fe1a5c13720cb16b133e48a0f1424f965`,
and visible `e2a006a8062dadaee301e392f77a8f30408c4b6e021fe66c76e9e4f5209cae34`.
The report was regenerated twice with SHA-256
`88f04ec63db22ec03e1cb8108feb87b1cd2c103dbe0462f1c3d779b6e6986014`.
