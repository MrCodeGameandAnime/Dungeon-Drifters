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
