# P6 R2 | Asset compilation assessment

**Disposition: REVISE.** The lossless atlas reduces isolated asset cost but the
tested host integration regresses first interaction. Keep production defaults and
canonical artwork unchanged. Do not adopt the prototype or close #60/#62.

## Baseline and evidence

- Source control: `0cd651cd2c568df17a08d93840d34ee231a77c4a` on `native`.
- [Execution plan](p6-r2-implementation-plan.md) and [P6 qualification](p6-qualification.md).
- [Measurement bundle](p6-r2-evidence.json.gz), SHA-256
  `a152e673cf20a7c560f0cae4e4319834a38a8634fa4388f8ea89bda8c1eba103`.
  The gzip contains JSON, source manifests, per-asset samples, paired startup
  observations, visual metrics, control identities and original-file hashes.
- [Rejected host patch](p6-r2-rejected-host.patch), SHA-256
  `0eb173978c11667eab579d37fcb2a9acc72e3a8fb75511e2c5f7e3d9ad147094`.
  This is evidence, not an enabled runtime path. The source patch applies to the
  original baseline in a disposable copy; the final tree already contains the
  benchmark-only portion. Do not apply it directly to the working tree.

Measurements used Windows 11 AMD64, Intel HD Graphics 520 (D3D11), Python
3.14.6, the existing NDK clang 18/MSVC native build, Emscripten 7.0.5 and Edge
160.0.4443.27. Native cold trials launch a fresh process with the OS cache
retained; browser trials use fresh contexts in one process and local no-store
HTTP with the OS cache retained. These are software timestamps, not physical
input latency or cold-disk measurements. No hardware GPU residency counter was
available. Texture and RGBA sizes below are logical estimates, not driver memory.

## Package decisions

| Package | Outcome |
| --- | --- |
| R2.1 | Measured 141 clips, three isolated native and browser samples per supported representation; retained frame bounds, pivots, hashes and sampled usage. The seven sampled evaluator workloads are not an exhaustive proof of every frame. |
| R2.2 | 140 distinct encoded/pixel identities. `branoc-branoc_starting_brace` and `branoc-guard` share source bytes; no duplicate upload was observed in the sampled runtime ownership traces. A general texture dedup layer is not justified. |
| R2.3 | Deterministic lossless compiler, manifest and reconstruction tests. Repeated atlas manifest matched byte-for-byte. Trim and atlas reduce logical size; raw is much larger and unsupported by the browser probe. No source artwork was rewritten. |
| R2.4 | Browser prototype tested independently: REVISE on historical and equal-work cold gates. No production browser changes retained. |
| R2.5 | Native prototype tested independently: REVISE on Branoc historical first interaction; equal-work uncertainty remains after the permitted extension. No production scheduler or runtime override retained. |
| R2.6 | Baseline native and browser smoke and focused tests passed. Full warm/soak, visible native, fresh-browser-process and physical qualification were not run after mandatory cold failures. These tracks are not qualified. |
| R2.7 | REVISE, not PROCEED. Preserve the control; investigate first-action resource preparation before another adoption decision. |

## Asset results

Sizes are MiB (2^20 bytes). Times are sums of the individual clip medians,
not elapsed scene time. They cannot be added to infer critical-path latency.

| Representation | Encoded MiB | Logical RGBA MiB | Native decode ms | Native upload ms |
| --- | ---: | ---: | ---: | ---: |
| Canonical | 224.8 | 1773.4 | 6042.5 | 843.6 |
| Lossless reencode | 216.8 | 1773.4 | 7083.2 | 846.2 |
| Lossless trim | 212.8 | 864.5 | 5448.6 | 408.0 |
| Frame atlas | 202.2 | 666.1 | 4918.2 | 332.6 |
| Raw RGBA | 1773.4 | 1773.4 | 1.2 | 813.8 |

The atlas preserves frame pixels, original registration and timing in the
manifest. Twelve matched native captures had maximum RGB mean absolute error
0.002852 and no pixels above a 16-level channel difference. Eighteen browser
captures at 1280x720 and 1920x1080 had maximum mean error 0.2873, maximum
fraction above 16 of 0.001865, and no pixels above 64. Both visual comparisons
detected the two-pixel shifted negative control. These samples do not replace
the full P6 visual, lifecycle or physical gates.

## Mandatory startup gates

The P6 ceiling is 1.10x matched control. Interleaved AB/BA pairs use 10,000
paired bootstrap resamples, seed 604. A crossing interval receives one extension
from 20 to 40 pairs; uncertainty is not a pass. Selected results:

| Workload / metric | Control median ms | Candidate median ms | Ratio (95% interval) |
| --- | ---: | ---: | --- |
| Native Branoc historical scene | 463.65 | 465.40 | 1.004 (0.977-1.041) |
| Native Branoc historical interaction | 509.44 | 665.04 | 1.305 (1.276-1.335) |
| Native Branoc equal-work interaction | See bundle | See bundle | 1.070 (1.052-1.119), 40 pairs |
| Native Zhaivra historical interaction | 452.33 | 503.02 | 1.112 (1.092-1.134), 40 pairs |
| Browser historical scene | 320.25 | 425.40 | 1.328 (1.276-1.399) |
| Browser historical interaction | 576.90 | 675.45 | 1.171 (1.119-1.214) |
| Browser equal-work scene | 314.25 | 408.30 | 1.299 (1.257-1.371) |
| Browser equal-work interaction | 529.25 | 652.10 | 1.232 (1.192-1.304) |

Control/control drift remained near 1.0. Native first interaction is the
software time to SDL presentation, and browser interaction is the measured
first action/pose path; neither is a substitute for physical input testing.
The atlas saves isolated work but does not meet the user-facing startup gate.
Do not shift the cost into first action or playback to improve scene time.

## Qualification and stopping boundary

The unchanged native baseline rebuilt successfully; CTest passed 4/4. Both
native Branoc and Zhaivra isolated-profile journeys reached the Hub with SDL
dummy video. The restored browser smoke passed Wasm parity, 100 lifecycle
cycles, background and late fallback, and live Branoc/Zhaivra journeys.
Presentation Python tests passed 31, native game tests passed 8, focused battle
operations passed 39, and focused JavaScript projection/movement tests passed
10. Python compilation passed. R2 compiler and host tests are included in the
presentation count. Browser and native visual comparisons passed their sampled
negative controls; they are not full P6 qualification. The initial visual
harness failed on URL-encoded file names; the isolated server was corrected
and rerun successfully. No production behavior was changed to make it pass.

The cold failures stop the candidate before five warm runs, three 30-minute
soaks, visible Windows, fresh browser processes, Android and physical input
qualification. Those results remain **not run**, not passed. Historical P6
qualification remains separate. GPU residency, physical-device behavior and
long-run retention for the candidate remain unmeasured.

## Reproduction

Use a disposable export of the baseline for the archived host patch. Build with
the pinned tools and controls in the [execution plan](p6-r2-implementation-plan.md).
The current source retains only the test benchmark addition; in a clean
baseline export apply the complete patch first, then overlay the R2 tools from
this commit. Never replace a user's working tree or publish generated packs.
Build the patched native executable and browser site separately, and package the
atlas into fresh copies of the baseline data and site. The plan gives the
compiler, inventory, packaging and collector commands. A collector exit code
of 1 is the expected measured REVISE, not a successful qualification.

From `root/`, after creating the controls and candidate artifacts:

```powershell
& $py -m unittest discover -s presentation/tests -p 'test_*.py'
& $py -m unittest discover -s native/tests_game -p 'test_*.py'
node --test tests_graphics/projection.test.mjs tests_graphics/movement.test.mjs
node tests_graphics/presentation_wasm_smoke.mjs "$o/.pytest-tmp-site" "$o/wasm" "$o/baseline-smoke" --require-built-module
node tests_graphics/r2_browser_visual.mjs "$o/.pytest-tmp-r2-site" "$o/r2-host/.pytest-tmp-site/presentation-proof" "$o/r2-browser-visual.json"
& $py presentation/tests/r2_stats.py --run $o --out "$o/r2-statistics.json"
& $py presentation/tests/r2_evidence.py --run $o --out "$o/r2-evidence.json.gz"
```

The evidence bundler requires the exact run layout named in `r2_evidence.py`;
new timing runs produce different evidence hashes. The committed bundle is
the original measured result, not a regenerated benchmark. Follow-up work
should target the measured first-action cost and requalify both hosts without
relaxing P6 thresholds. No additional runtime integration or default change
is recommended until those gates pass.
