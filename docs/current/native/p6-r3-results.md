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
