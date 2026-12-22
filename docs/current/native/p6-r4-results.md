# P6 R4 results

## R4.1: shared bounded delivery

The opt-in proof client and the scheduling benchmark now use the same native
delivery owner. Worker batches verify and decode; only the renderer thread
publishes textures. Cancellation retains the reservation until the worker is
quiescent. The shared evaluator supplies first-use boundaries without sampling
at a fixed frame interval. The original full dependency union remains intact.
Normal builds do not select this experiment.

The fresh control was built from `58aab418b54740f3c02490b255e6f9e91fc6b85d`.
Frozen controls and the historical R3 evidence index were verified before
measurement. The historical and extracted benchmark paths were exercised for
Branoc, Zhaivra and Woodland Rest under full, visible and deadline policies.
These are diagnostic replay observations, not a live performance acceptance.

Qualification:

* Native CTest: 7/7; shared evaluator CTest: 3/3.
* Delivery fault tests: pass, including cancellation, shared consumers, bounds,
  saturation, worker failure and owner-thread publication.
* The 1 ms first-use fixture and native/Wasm reference comparisons pass.
* Focused Python delivery tests and 18 historical/shared replay runs pass.
* The opt-in native proof journeys reached the Hub with Branoc and Zhaivra.
  The authored proof covers those two actors only; other selections retain
  the existing fallback and are not counted as proof coverage.

Reproduce from `root/` with a fresh build using the R4 plan's build contract:

~~~powershell
ctest --test-dir "$o/win" -C Release --no-tests=error --output-on-failure
ctest --test-dir "$o/core" -C Release --no-tests=error --output-on-failure
python -m unittest discover -s presentation/tests -p 'test_r4_delivery*.py'
python presentation/tests/r4.py delivery --run $o --baseline $baseline --replay --faults
~~~

The diagnostic result includes artifact hashes, source identity and all paired
replay observations in the ignored run output. It does not establish cold,
endurance, physical-device or adoption qualification.

## R4.2: shared physical pages

The opt-in renderer keys pages by verified digest, RGBA format, linear sampling
and renderer generation. Clip frames retain their cell, pivot and trim offset.
The delivery owner coalesces requests and retains a page until its leases are
released. The ordinary renderer remains unchanged.

The native page test reconstructed all 238 frames from 37 clips. The shifted
negative control failed as expected. Actual software-renderer texture uploads,
including one forced reset, were 38/38/35 for canonical/atlas/grouped; every
upload was destroyed once. The live Branoc journeys also reached the Hub for
both compiled representations.

Five interleaved live first-action probes per starter and representation used
the same seed and accepted intent. Median first-scene and first-pose times:

| Starter | Canonical | Atlas | Grouped |
|---|---:|---:|---:|
| Branoc | 1094 / 427 ms | 1203 / 389 ms | 1238 / 380 ms |
| Zhaivra | 1354 / 338 ms | 1190 / 302 ms | 1143 / 268 ms |

The complete catalog requires 319.0/149.7/151.0 MB of RGBA page storage,
respectively. These are logical byte counts, not GPU telemetry. The grouped
fixture saved three uploads, but increased page bytes over atlas and did not
show a consistent first-scene advantage. It is excluded from finalist selection;
the reversible probe remains available for reproduction. Atlas and canonical
continue independently.

[Portable paired observations and artifact identities](p6-r4-pages.json) include
process peak, reservations, upload and draw counts, and paired intervals.
Reproduce with `r4.py pages` and the R3 atlas/grouped build recipes. These
five-pair screens do not qualify the mandatory cold or endurance gates.

## R4.3: live native playback

The opt-in SDL client now prepares the opening packet before advancing the
visual clock. It holds the last coherent frame on a missed resource deadline;
an explicit five-second recovery skips visual playback without resubmitting the
accepted action. Worker decoding and main-thread uploads remain separate.
Normal builds retain their existing selector and behavior. The complete
Approach proof bundle includes the Lord's standard and its independently
anchored effects; the reference bundle remains unchanged.

The [native observations](p6-r4-native.json) bind the executable and game
manifest hashes to the measured working-tree delta. Branoc and Zhaivra each
completed a real zero-dwell journey to the Hub under all three policies, with
identical command, batch, view and saved-payload digests per starter and three
saved Rest checkpoints. Opening, late and timeout faults were exercised for
both starters. No fallback was observed. The queued-full control alone used a
768 MiB diagnostic budget because its full union exceeds the candidate's
256 MiB limit; this is not a matched-memory comparison.

One observation per arm (milliseconds; pose is dispatch-to-first-action-packet,
impact, completion and next-ready are launch-relative):

| Starter | Policy | First scene | Pose | Impact | Complete | Next ready |
|---|---|---:|---:|---:|---:|---:|
| Branoc | queued-full | 1498 | 532 | 2066 | 5983 | 6000 |
| Branoc | visible | 1597 | 153 | 1827 | 6166 | 6183 |
| Branoc | deadline | 1313 | 156 | 1716 | 5616 | 5633 |
| Zhaivra | queued-full | 1616 | 437 | 1333 | 4183 | 4200 |
| Zhaivra | visible | 1694 | 173 | 1153 | 4383 | 4400 |
| Zhaivra | deadline | 1426 | 156 | 1067 | 3916 | 3933 |

These are diagnostic software timestamps, not a performance pass. Deadline
playback still held eight and six times respectively; that interruption is a
qualification risk. Peak texture bytes were 146,188,800 and 131,475,968;
reservation high-water marks and process peaks are retained in the observations.

Native CTest passed 7/7 and evaluator CTest 3/3. The complete-scope compiler
and standard-effect anchor regressions passed. The opt-in Android package
built and verified 563 assets and 16 KiB-aligned arm64/x86_64 libraries; APK
SHA-256 `02e478222d5127f8da3a8f2cd0c93fdb16a9db03692e1b116f95017c5e0b459d`.
No device was installed or physically qualified by this build check.

Reproduce from `root/` with the full Approach bundle and the R4 build contract:

~~~powershell
python presentation/tests/r4.py native --run $o --baseline $baseline --data $data --live --starters branoc zhaivra --zero-dwell --faults
python presentation/tests/r4.py export-native --input $nativeRun/native.json --out $portableOutput
~~~

## R4.4: live browser delivery

The opt-in browser selector shares the verified image owner and uses the
existing Wasm evaluator. The original proof and legacy loader remain selectable;
no default changed. The bounded trace records continuous animation-frame gaps,
resource waits, fetch/hash/decode, evaluator work and DOM publication on the
browser clock. A DOM pose is a software proxy, not a physical display time.

Live and packaged deadline smoke passed for Branoc and Zhaivra, with matching
accepted outcomes. Both exercised the injected main-thread block, delayed
image and corrupt image; the block was detected at 99.9 ms, the delayed image
held for at least 250 ms, and corruption produced one explicit fallback without
resubmission. Reload, cancellation, skip, disposal and background restoration
also passed. These are functional smoke results, not a pacing pass: the runs
include resource waits and cannot establish zero load-induced gaps.

| Site | Starter | Scene ready | First DOM pose | Next ready | Maximum rAF gap |
|---|---|---:|---:|---:|---:|
| Live | Branoc | 1604 ms | 390 ms | 7242 ms | 34.1 ms |
| Live | Zhaivra | 619 ms | 165 ms | 4759 ms | 33.4 ms |
| Packaged | Branoc | 1010 ms | 184 ms | 6648 ms | 17.2 ms |
| Packaged | Zhaivra | 824 ms | 156 ms | 4758 ms | 17.1 ms |

[Portable browser observations](p6-r4-browser.json) include raw frame gaps,
fault results and module hashes. Five focused Python tests and eleven Node
delivery tests passed. The built-module parity suite passed 68 reference
samples and three cues, 100 lifecycle cycles, background and late fallback;
shared pivot/timing mutations passed. Cross-host visual comparisons passed at
1280x720 and 1920x1080, including the two-pixel shifted negative control.

~~~powershell
node --test tests_graphics/r3_deadline_schedule.test.mjs tests_graphics/r3_verified_images.test.mjs tests_graphics/r4_delivery.test.mjs
python -m unittest discover -s presentation/tests -p 'test_r4*.py'
python presentation/tests/r4.py browser --run $o --baseline $baseline --site $site --live --packaged --trace-gaps --faults
python presentation/tests/r4.py export-browser --input $browserRun/browser.json --site $site --out $portableOutput
~~~

## P3 deferral and native-only qualification

The single offline feasibility assessment used the retained
[stage reconstruction](p6-r4-evidence/p3-admission-reconstruction.json).
The first two stages could reuse unleased cached sheets, but would newly
protect 56,094,227 and 58,578,293 bytes. At recorded competing admissions,
retaining the relevant sheets with all other decisions unchanged would exceed
the hard budget by up to 6,999,444 bytes. Different evictions might help, but
the trace does not demonstrate that they preserve mandatory delivery. The
third opening resource was absent and needed 56,070,296 bytes of new preparation;
cached retention cannot address it. No bounded correction covering the observed
failure is demonstrated. P3 optimization is deferred, with no runtime policy,
budget, production default or asset changes. Its previous REVISE stands.

Native-only functional qualification was rebuilt and run on clean source
`5c2d35ae75ea6b4db9c543c2120493f84027d938`, against frozen control
`58aab418b54740f3c02490b255e6f9e91fc6b85d`. The
[exported results](p6-r4-evidence/native-integrated-5c2d35a.json) bind the
executable (`207b480156da9b2306449bd77581a84c2612e3e8ef1de080b7a9ededb8ff3904`)
and game manifest (`30f1c45de50edb012e20dcddcb739be1aa21926679b785a5cd425da47480df2e`).
The Windows CTest suite passed 8/8. Branoc and Zhaivra each reached the Hub
with matching commands, batches, view and saved payload across queued-full,
visible and deadline policies. All six journeys saved three Rests and had no
fallback. Six live samples and six opening/late/timeout fault checks passed;
timeout recovery did not resubmit the action.

One deadline sample per starter, in milliseconds:

| Starter | First scene | Pose | Next ready | Blocked | Max gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Branoc | 1267.45 | 121.47 | 5599.70 | 364.68 | 246.92 |
| Zhaivra | 1219.81 | 109.16 | 3899.74 | 369.97 | 220.73 |

The deadline samples each recorded two playback waits. These are functional
samples, not a cold, pacing or endurance pass. Queued-full used its historical
768 MiB diagnostic limit; it is not a matched-budget comparison. Native release
qualification remains incomplete: the final `r4.py qualify` collector is
explicitly deferred, and cold/warm, endurance and physical input/device gates
have not been qualified at this source. No browser workload was run. Neither
production adoption nor closure of #60 or #62 is implied.

From `root/`, with absolute paths for `$run`, `$baseline` and `$data`:

~~~powershell
ctest --test-dir "$run/win" -C Release --no-tests=error --output-on-failure
python presentation/tests/r4.py native --run $run --baseline $baseline --data $data --live --zero-dwell --faults
~~~
