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
