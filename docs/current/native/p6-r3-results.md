# P6 Revision 3 | Qualification results

R3 is an opt-in investigation. Production defaults and the accepted P6/R2
evidence remain unchanged. See the [execution plan](p6-r3-implementation-plan.md)
for gates and stopping rules.

## R3.1 - First-action attribution

The [trace bundle](p6-r3-trace-evidence.json.gz) contains individual samples,
span dependencies, browser resource timings, fault observations, and separate
host rankings. The archive is deterministic gzip of UTF-8 JSON. The source
identity and artifact hashes are part of the bundle.

The canonical control is the frozen a8a93ef build. The R2 patch was checked
and applied to a disposable export of 0cd651c; its native benchmark was
rebuilt with the pinned tools. Only benchmark timing hooks and the empty
Rest fixture were changed in that export. The R2 browser module and compiled
manifest were checked against the published R2 evidence. The historical
native executable and package hashes were also checked before measurement.
No generated packs or local paths are part of the source distribution.

Each host used five alternating trace/plain pairs per arm for Branoc,
Zhaivra and Woodland Rest. Native action timing used five alternating pairs
per starter. Browser timing used fresh contexts in a shared browser process;
native timing used fresh hidden SDL processes. OS caches were not flushed.
The native first pose is a changed actor clip at software present, impact is
the evaluator cue at software present, and next-ready is the first idle
present after completion. Browser pose is the first observed clip change;
impact is the feedback callback. Neither measures physical input latency.

The native trace path separates file reads and PNG decoding; the ordinary
path uses SDL's PNG loader. Trace/plain differences therefore include that
diagnostic change, not just timestamp overhead. Browser decode spans include
the browser's image-loading wait. Resource timing records are separate and
must not be added to overlapping decode/fetch spans. Exclusive native spans
subtract the union of child intervals. Browser dependency chains describe
known dependencies, not a claim that every browser scheduling wait is
observable.

### Measured results

Median uninstrumented software timings (ms); the browser and native scene
boundaries differ, so compare only within a host:

| Host / case | Canonical scene | R2 scene | Canonical first pose | R2 first pose |
| --- | ---: | ---: | ---: | ---: |
| Windows / Branoc | 519.0 | 525.0 | 186.7 | 209.4 |
| Windows / Zhaivra | 473.3 | 446.2 | 86.3 | 82.9 |
| Windows / Rest | 306.1 | 316.6 | n/a | n/a |
| Browser / Branoc | 372.1 | 471.5 | 257.2 | 267.1 |
| Browser / Zhaivra | 331.9 | 414.5 | 109.8 | 151.8 |
| Browser / Rest | 246.1 | 328.3 | n/a | n/a |

Windows uses Intel HD Graphics 520 / D3D11; the browser was Chromium
160.0.4443.27. Native Branoc impact was 1737.5 / 1760.4 ms
(canonical / R2), with completion 3187.4 / 3210.3 ms. Native Zhaivra
impact was 985.8 / 986.6 ms. Native canonical Branoc scene work was
dominated by PNG decode (290.1 ms exclusive median), followed by upload
(27.3 ms) and read (7.9 ms). Browser Branoc's summed decode spans were
1683.6 ms, overlapping rather than representing elapsed time. R2 added
verification and did not remove the first-action cost. All injected spans
were observed; the bundle includes their durations and the full traces.

The compressed evidence SHA-256 is
`7abb40ffd2ee3d254412227032c98fdfaed480af7cfd0d03846bba64f597752b`.
These five-pair diagnostics are attribution evidence, not a 20/40-pair
adoption decision.

The native Rest fixture initially failed because a null combat context
created an invalid preview actor. The benchmark now supplies an empty
roster; the original frozen executable remains unchanged. This was a
test-fixture correction, not a production change.

### Reproduction

From `root/`, build and freeze the control per the plan. Reconstruct R2 in a
disposable source export, apply the checked R2 patch and build its native
benchmark. Supply the corrected benchmark builds for Rest and action timing:

```powershell
& $py presentation/tests/r3.py trace --baseline $baseline --run $o --r2 $r2Run --r2-rebuilt $r2Benchmark --diagnostic $benchmark --host windows --faults --action-timing
& $py presentation/tests/r3.py trace --baseline $baseline --run $o --r2 $r2Run --host browser --faults
& $py presentation/tests/r3_evidence.py --windows $windowsTrace --browser $browserTrace --out $evidence
```

The driver rejects changed frozen artifacts, changed R2 inputs, missing
faults and fallback. Timing screens are not production adoption gates.

## R3.2 - Verified browser overlap

The [screening evidence](p6-r3-browser-evidence.json.gz) records five
alternating pairs for each of four arms and three scenes, including individual
resource timings. The experiment overlaps verified metadata and first-scene
image preparation; the bounded repeat allows two simultaneous image decodes.
Corrupt glue, images, manifests and catalogs, retry and disposal were exercised
on both representations. No unverified glue executed and no duplicate
first-scene transfers occurred. Five focused lease tests passed.

Scene-ready medians in ms (control to candidate):

| Case | Canonical overlap | Atlas overlap vs serial |
| --- | ---: | ---: |
| Branoc | 714.1 to 610.3 | 500.0 to 512.9 |
| Zhaivra | 508.9 to 515.5 | 555.3 to 579.2 |
| Woodland Rest | 380.1 to 483.5 | 502.7 to 489.9 |

Canonical Rest was 1.272x control (paired bootstrap 95% interval 1.179 to
1.476). The first unbounded screen also showed a Rest regression (1.188x);
the capped repeat did not remove it. Atlas overlap did not produce a
repeatable improvement across cases. The screen is noisy and does not
satisfy the full cold gate. The runtime overlap policy was withdrawn. No
production default or package behavior changed.

The [canonical experiment](p6-r3-browser-overlap.patch) and
[R2 comparison](p6-r3-r2-overlap.patch) are inert patches. The driver applies
them only in temporary directories; the verified-image helper is test-only.
The evidence SHA-256 is
`334f981a4f5b468e065c30c28db540f65c3055af5c0ee715c8a49cdb596fcdc`.

```powershell
& $py presentation/tests/r3.py browser --baseline $baseline --run $o --r2 $r2Run --pairs 5 --faults
node --test tests_graphics/r3_verified_images.test.mjs
node tests_graphics/r2_browser_visual.mjs $r2Site "$r2Site/presentation-proof" "$o/r3-browser-visual.json"
```

The driver verifies both controls before and after collection. The visual
comparison uses the unchanged R2 representation; the overlap experiment uses
the same evaluator and has no rendering changes.

## R3.3 - Bounded native preparation

The [native screen](p6-r3-worker-evidence.json.gz) compares 0, 1 and 2 workers
with the same full-set barrier and main-thread upload order. Every job reads,
hashes and decodes the same bytes. Admission bounds the job count and a
conservative encoded, retained RGBA and scratch reservation. This is not a
measurement of allocator or GPU peak usage. Generation checks prevent stale
publication; shared leases survive release by the batch. Cancellation joins
in-flight work, including a decoder that cannot be interrupted mid-call.

| Case | 0 workers, scene ms | 1 worker | 2 workers |
| --- | ---: | ---: | ---: |
| Branoc | 1325.4 | 1297.6 | 1048.3 |
| Zhaivra | 1036.7 | 1019.7 | 819.5 |
| Woodland Rest | 500.2 | 489.3 | 459.4 |

Two workers reduced median full-set scene time to 0.791x for both starters;
the paired 95% intervals were 0.538 to 0.894 and 0.560 to 0.824. One worker
did not show a repeatable benefit. All 0/1/2-worker pixel hashes matched SDL's
original PNG loader, for all three cases. Corrupt hashes, invalid dimensions,
admission limits, cancellation, stale generations, shared leases and shutdown
were checked. Branoc's two-worker reservation was 108,519,425 bytes for
93,956,608 logical texture bytes. This full-set preloading is not a win against
the original first-scene barrier by itself; deadline scheduling remains open.
The opt-in Android proof built for arm64 and x86_64; package validation passed
for 563 assets and 16 KiB-aligned native libraries. The Windows native CTest
suite passed 4/4. This is a build/package check, not a physical-device result.

```powershell
& ./native/cmake/build-windows-game.ps1 -Build "$o/r3-worker-win" -PresentationProof
& $py presentation/tests/r3.py workers --baseline $baseline --run $o --benchmark "$o/r3-worker-win/dd-native-presentation-benchmark.exe" --counts 0 1 2 --pairs 5 --faults
& ./native/cmake/build-android-game.ps1 -Data "$o/data" -PresentationProof -ResourceExperiment -Java $java -Gradle $gradle -GradleUserHome $gradleHome
```

Evidence SHA-256: `8d3b2b6a799eb705d0c9ef594fe4e039414442b6fff5034e9b82f370be633b07`.

## R3.4 - Upload pacing screen

The [upload evidence](p6-r3-upload-evidence.json.gz) contains 45 fresh hidden
SDL processes: five alternating rounds of drain, one per frame and adaptive
for each case. All use the same two-worker full-set readiness barrier and
retain a coherent previous scene. GPU handles are created on the render
thread. A 2 ms cap rejected the live indivisible uploads; the screen uses
measured frame slack (up to 13.667 ms), conservative size buckets, a 16 MiB
per-frame budget and explicit bounded early admission instead. No production
renderer default changed. The fake-clock test covers eight small jobs, an
oversized job and zero slack; native CTest passed 5/5.

Median drain to adaptive first-scene and maximum frame-work times, in ms:

| Case | First scene | Maximum work | Maximum gap |
| --- | ---: | ---: | ---: |
| Branoc | 833.7 to 871.6 | 67.6 to 11.9 | 81.7 to 24.6 |
| Zhaivra | 786.3 to 713.8 | 52.2 to 9.5 | 63.5 to 22.6 |
| Woodland Rest | 281.2 to 310.7 | 17.9 to 4.4 | 30.0 to 23.7 |

Adaptive increased queue age and did not demonstrate a reliable first-scene
gain. Branoc's paired first-scene ratio was 1.045 (95% interval 1.008 to
1.108); Rest was 1.105 (0.746 to 1.216). One Branoc adaptive frame overran
in five runs. The pacing result is a diagnostic, not a cold-gate pass.
The reference remains the ordinary rendering path until scheduling and
integrated qualification pass. Evidence SHA-256:
`d8e23ec69df9cac04b3590685e7c85d6a13660787e136f1f9884e360abbad80b`.

```powershell
& $py presentation/tests/r3.py uploads --baseline $baseline --run $o --benchmark $benchmark --replay-check $policyTest --policies drain one adaptive --replay --live --faults
```

## R3.5 - Static demand metadata

The optional `demand.v1.json` sidecar records clip and page identities,
encoded and RGBA sizes, frame rectangles, offsets, pivots and authored
windows. Placement is descriptive only: dynamic actor, hit, branch, seek and
speed decisions remain with the evaluator. Existing package manifests and
default builds are unchanged unless `--demand` is requested. Both browser
and native packages record the sidecar digest.

Two clean atlas builds produced the same manifest and sidecar. The sidecar
SHA-256 is `baddeec1b97033e85293ca1eb2ca00ba6cc1cf107657c1a697b3dd87f101e349`.
Native verification passed 8,877 sample checks including terminal holds and
a synthetic hit-only layer; the browser/Wasm comparison matched native
packets at 617 boundary and hit/miss samples. The existing visual comparator
passed 18 captures across both resolutions (maximum RGB MAE 0.288). The
native evaluator CTest passed 2/2 and R3 Python tests passed 13/13.

```powershell
& $py tools/compile_presentation_assets.py --art "$o/data/art" --keys $keys --profile atlas --out "$o/compiled-a" --demand-bundle "$o/bundle"
& $py tools/compile_presentation_demand.py --compiled "$o/compiled-a" --bundle "$o/bundle" --out "$o/compiled-a/demand.v1.json" --verify
& $py tools/package_presentation_assets.py --compiled "$o/compiled-a" --bundle "$o/bundle" --site $testSite --data $testData --demand
node tests_graphics/r3_demand_wasm.mjs $testSite $nativeChecker "$o/bundle/bundle.json"
```

## R3.6 - Browser deadline scheduling

The opt-in browser proof compares full barrier, visible-first, deadline and
prediction policies with the same evaluator and decoded inputs. It reserves
visible work, bounds workers and memory, shares leases, cancels stale work and
holds the last coherent frame on a miss. The normal browser path is unchanged.
The fake-clock suite passed 4/4. The source-bound screen contains 84 samples
across Branoc, Zhaivra and Woodland Rest, including zero dwell, wrong prediction
and 4x playback. It recorded no held frames. An earlier prototype screen, without
a frozen source identity, recorded one visible-first hold (114.6 ms) and two
deadline holds (14.6 ms total), all for Branoc. These are not discarded or
treated as qualified results.

The three-pair first-scene ratios for visible/deadline/predict were
0.858/0.910/0.978 for Branoc, 1.084/0.969/1.034 for Zhaivra and
1.047/1.203/1.170 for Rest. Intervals are wide; Rest deadline's 95% interval
was 1.034-1.340. Prediction did not establish a consistent benefit. These are
short diagnostic screens, not the 20-pair cold gate or physical measurements.
No policy was adopted as the production default.

[Browser raw screens](p6-r3-browser-schedule.json.gz) include the preliminary
rows, frozen source identity and paired summaries. SHA-256:
`ee88ed63a14aca9e8e3f7fefd56442324412e08d3a19fd64941e28cb2bf9de3b`.

```powershell
node --test tests_graphics/r3_deadline_schedule.test.mjs
& $py presentation/tests/r3.py schedule --baseline $baseline --run $o --host browser --zero-dwell --wrong-prediction --faults
```

## R3.6 - SDL deadline scheduling

The opt-in SDL proof uses the same scene needs and a bounded worker pool.
Renderer preparation and release are explicit; stale jobs can finish without
publishing to a newer generation. The native policy test covers ordering,
admission and cancellation. Six native CTests and the 15 R3 Python tests passed.
The scheduling screen ran 84 fresh hidden processes with one upload per frame
and another 84 with adaptive upload. Neither screen recorded a hold. These
are separate screens, not paired upload-policy trials.

First-scene ratios to the full barrier, by visible/deadline/predict:

| Upload | Branoc | Zhaivra | Woodland Rest |
| --- | --- | --- | --- |
| One | 1.025 / 1.085 / 1.069 | 1.040 / 0.996 / 1.026 | 1.009 / 0.983 / 0.987 |
| Adaptive | 0.849 / 0.721 / 0.734 | 1.059 / 0.986 / 0.964 | 1.004 / 1.049 / 1.009 |

Each cell uses three paired runs; individual intervals and action timings are
in the raw evidence. For example, Branoc adaptive deadline was 0.721 with a
0.684-0.934 interval, while Zhaivra adaptive visible-first was 1.059 with a
1.016-1.656 interval. The adaptive proof uses a diagnostic cost estimate, not
a qualified production upload model. There is no consistent cross-case win or
physical qualification. Keep the original default; do not infer a cold pass.

[One-upload evidence](p6-r3-native-schedule-one.json.gz) SHA-256
`04d89dcebed4ce2573ef38a174f9101f1dcc2afcd21d92192da473e5d6597d0a`.
[Adaptive evidence](p6-r3-native-schedule-adaptive.json.gz) SHA-256
`e8094f7866ae3a775ddc812c8f2e16922a3879d92f297778a4a861db268004f7`.

```powershell
& ./native/cmake/build-windows-game.ps1 -Build "$o/r3-upload-win" -PresentationProof
& $py presentation/tests/r3.py schedule --baseline $baseline --run $o --host windows --benchmark $benchmark --policy-test $policyTest --upload one --zero-dwell --wrong-prediction --faults
& $py presentation/tests/r3.py schedule --baseline $baseline --run $o --host windows --benchmark $benchmark --policy-test $policyTest --upload adaptive --zero-dwell --wrong-prediction --faults
```

## R3.7 - Atlas demand and bounded grouping

The evaluator was sampled at every millisecond for startup, hit/miss actions
and 5,120 ms of scene idle. Each trimmed rectangle counts once per window;
overlapping rectangles use their union. The page accounting separates padding,
unused cells and entirely unused required pages. A sparse 1,024-square control
with one 8-square rectangle detected 16,384x amplification. The 256 MiB LRU
replay is a model of logical page demand, not observed GPU residency. No
evictions or reloads occurred in these bounded traces.

| Window | Original decoded / needed MiB | Amplification | Grouped decoded MiB |
| --- | ---: | ---: | ---: |
| Branoc startup | 28.3 / 18.3 | 1.54x | 28.8 |
| Branoc hit | 51.3 / 44.2 | 1.16x | 51.8 |
| Zhaivra startup | 25.8 / 17.9 | 1.44x | See evidence |
| Woodland Rest startup | 16.4 / 9.4 | 1.75x | 17.2 |

The bounded alternative groups at most two whole pages with identical observed
co-use and 250 ms first-use buckets, compatible color metadata, at most
4,096 pixels per side and 10% layout overhead. Two clean manifests matched.
All source page pixels, frame offsets and registration were reconstructed.
This cannot remove unused frames within an indivisible clip page. It reduced
browser image requests by 17-20%, but slightly increased encoded bytes.

Five alternating fixed-barrier pairs per case did not establish a browser
startup win: Branoc scene 1.017x (95% interval 0.830-1.145), Zhaivra 0.938x
(0.924-1.129), Rest 1.035x (1.002-1.133). Browser pose ratios were 0.983x
and 0.914x. The archived SDL atlas host uploads a shared page per clip, so
grouping increased logical texture bytes by 36%, 54% and 92% respectively;
first-scene ratios were 1.378x, 1.441x and 1.352x. The native action figure
is the first action frame, not a separately measured pose. Reject this grouping.

The initial archived SDL executable crashed for Rest even on canonical input.
The isolated rebuild applies the archived R2 patch and the benchmark-only
[Rest fixture correction](../../../root/presentation/tests/fixtures/r3-atlas-rest.patch),
using an empty roster instead of a null combat object. Neither patch is applied
to production. The corrected host passed the Rest screen. The first browser
visual run used the canonical painter and was discarded; the verified
atlas-capable painter passed 18 captures (maximum RGB MAE 0.210). Native passed
12 captures (maximum MAE 0.00331). Both detected the two-pixel negative control;
Wasm/native evaluator parity passed 617 samples.

[Raw demand, timings and visual metrics](p6-r3-atlas-demand.json.gz), SHA-256
`2553fd19612cdb1cf4d3991876c3a2cdb9988cf87f745d21a5d318f1612a0971`.
The atlas host is an isolated R2 experiment, not the production renderer. The
original source is `0cd651cd2c568df17a08d93840d34ee231a77c4a`; the archived
R2 patch SHA-256 is `0eb173978c11667eab579d37fcb2a9acc72e3a8fb75511e2c5f7e3d9ad147094`.
No generated atlas or binary is committed.

```powershell
& $py presentation/tests/r3.py amplification --baseline $baseline --run $o --checker $nativeChecker --bundle "$o/bundle/bundle.json" --compiled "$o/r3-demand-compiled-a" --sparse-control --compare-if-warranted
& $py tools/compile_presentation_groups.py --source "$o/r3-demand-compiled-a" --traces $trace --out "$o/r3-group-a"
& $py presentation/tests/r3.py amplification --baseline $baseline --run $o --checker $nativeChecker --bundle "$o/bundle/bundle.json" --compiled "$o/r3-demand-compiled-a" --grouped "$o/r3-group-a" --sparse-control --compare-if-warranted
node tests_graphics/r3_atlas_screen.mjs $atlasSite $groupSite "$o/group-browser-screen.json"
```

## R3.8 - Integrated qualification and assessment

Fresh browser, shared-core, Wasm, packaged-data and Windows builds completed.
The Windows build was repeated without `-PresentationProof` to verify the
ordinary default. Frozen control and clean workload identities matched.
Shared-core CTest passed 2/2 and Windows CTest 6/6. The presentation suite
passed 56 tests, native Python 8, battle operations 39 and projection/movement
10. The P6 assessor suite passed 18. Browser reference verification passed
four cases; built-module parity, 100-cycle lifecycle, background, fallback,
live journeys, packaged reload and shared-edit controls passed.

The proof-disabled Windows smoke reached the Hub for Branoc, Azhvielle,
Joruun and Zhaivra. An extra Azhvielle proof-host run reached the Hub but
failed the proof-specific playback assertion: that assertion only exercises
Branoc and Zhaivra. The frozen control failed identically. The two prescribed
proof-host journeys passed. This does not qualify physical input or a new
resource-delivery policy.

The assessor verifies indexed artifact and patch hashes, source identities
and recomputed screen summaries. Synthetic assessor controls cover startup
regression, retained pins, delayed actions and dropped effects. Separate
checks reject a changed authored-reward snapshot and a two-pixel visual shift.
Two builds of the decision produced identical SHA-256
`cddea7809cec532c49e96158f95a132c5e3aeae6bd1fd4ffd5140462aba95a3c`.
The result is REVISE: the grouped native atlas regressed all three scene
intervals. No integrated finalist was frozen, so the full cold, warm, soak and
physical gates were not run. See the [assessment](p6-r3-assessment.md) and
[portable summary](p6-r3-assessment.json).
