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
