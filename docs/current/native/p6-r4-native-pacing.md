# Native playback pacing

## Acceptance contract

R4.6 requires five paired 60-second warm runs and at least 100 actions per
arm. Compare frame p95/p99 to matched control (≤1.10×), missed refreshes
to control (+0.5 percentage points maximum), and require zero load-induced
gaps over two refresh intervals. Sample plus bridge p95 must be ≤1 ms on
desktop (≤2 ms on phone). Preserve raw gaps and flag unexplained outliers.
Interaction pose, impact, completion and next-ready p95 are also ≤1.10× the
applicable control; preserve authored timing and the completion-excess limit
of two refresh intervals. Do not average away a failed scenario.

The separate cold gate requires 20 balanced AB/BA pairs per primary scenario,
with a single extension to 40 if the 95% paired-bootstrap interval crosses 1.10.
Use 10,000 resamples, seed 604. Distinguish visible launch to scene and
interaction from dispatch to pose, impact, completion and next-ready. A fresh
process is not a cold disk. The warm probe starts after one complete action in
the same process; it includes subsequent presentation and route transitions.

The SDL probe measures present-return intervals, not physical display latency.
It records sample/bridge, draw, present and resource-wait time separately.
An active wait is one beginning during playback after opening and before a
hold; opening and scene transitions are not active animation. A frame with a
resource wait longer than two refresh intervals is counted as resource-associated
only when its present gap also exceeds that limit. Other long gaps are retained
as unattributed, not declared resource-induced. At 60 Hz, missed refresh is
estimated by intervals over 1.5 refresh periods, consistent with the existing
benchmark's 25 ms cutoff.

## Control and limitations

The pacing pair uses the same client, assets, seed and legal intent policy with
the original proof path or deadline path selected at runtime. The latter uses
two workers, canonical assets, one upload per frame and a 256 MiB budget. The
original proof has no equivalent resource-budget control, so this is a
same-work comparison, not an isolated scheduling-policy comparison. The
historical queued-full 768 MiB control is also not budget matched. The original
path does not publish the final held frame used by the deadline path; its
completion time is the return-to-ready boundary. That distinction is recorded
per action. Physical input, display, GPU residency and device qualification are
not established by these measurements.

## Focused checkpoint

The [retained historical samples](p6-r4-evidence/native-integrated-5c2d35a.json)
had two playback waits per starter and zero active waits. Their aggregate
maximum gap spans the entire probe and cannot identify a resource or stage.
New opt-in traces identify scene generation, missing resources, slot ownership,
reservation, admission, worker read/hash/decode and renderer upload on the SDL
performance counter. They perturb timing and are not performance qualification.
The [Branoc trace](p6-r4-evidence/native-pacing-406e23a/branoc-trace.log) and
[Zhaivra trace](p6-r4-evidence/native-pacing-406e23a/zhaivra-trace.log) observed
only scene-transition or opening waits, with no active wait. Branoc waits were
362.82, 97.46 and 94.40 ms; Zhaivra waits were 322.69, 35.38, 98.69 and 69.76 ms.
These new observations cannot retroactively attribute the historical waits.

The [paired run](p6-r4-evidence/native-pacing-406e23a/report.json) records the
source fingerprint, executable and manifest hashes; adjacent compressed files
retain each raw frame and action. Three Branoc pairs passed. Pair four failed
frame p99 (23.76 vs 19.80 ms), pose p95 (538.72 vs 146.92 ms) and impact p95
(2100.84 vs 1716.09 ms). All seven actions per pair had matching intents and
batch hashes. No resource-associated gap exceeded two refresh intervals in
these runs. The 538.81 ms gap had no measured resource wait; draw and present
accounted for less than 1 ms. Its remaining cause is not established by this
capture. The run stopped at the failed pair, so neither the required sample
count nor Zhaivra pacing was completed. Disposition: **REVISE**, not PASS.

The first Branoc pair was imported from direct invocations of the same built
client; the remaining pairs were collected by the driver. Reproduce from
`root/` using an isolated output directory:

~~~powershell
python -m unittest discover -s presentation/tests -p test_r4_native_pacing.py
python presentation/tests/r4_native_pacing.py --exe $exe --data $data --baseline $baseline --out $out
~~~

Build the Release `dd-native-game-smoke` target with the existing R4 experiment
and proof selectors. The driver stops on the first failed pair; it does not
qualify the final collector or change production defaults.
