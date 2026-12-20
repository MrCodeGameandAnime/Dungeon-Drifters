# P6 R4 Resource Budget Isolation

## Disposition

The 512 MiB experimental hard budget removed the three previously observed
active-playback holds in the single matched Goblin Lord action. The maximum
observed active hold after the target input was 0 ms, versus 149.0 ms at 256 MiB.
The observed peak was 509.31 MiB, leaving 2.69 MiB of logical headroom.

This is preliminary feasibility, not a production budget or release qualification.
Opening waits still occurred between automatic actions, and the increased capacity
does not establish a reuse-aware eviction policy or a minimum viable budget.
No further runs or changes to scheduling were authorized. `native`, production
defaults, #60 and #62 remain unchanged.

Baseline: `a52c5b3d5b246202ed5a74bc9602ce76832dcf23` on `native-experiments`.

## Isolated configuration

| Parameter | Previous candidate | This experiment |
| --- | ---: | ---: |
| Hard resource budget | 268,435,456 bytes | 536,870,912 bytes |
| Absolute soft selection gate | 193,273,528.32 bytes | 193,273,528.32 bytes |
| Effective soft percentage | 72% | 36% |
| Imminent lookahead | 750 ms | 750 ms |
| Policy / representation | Deadline / canonical | Deadline / canonical |
| Active hold limit | 33.4 ms | 33.4 ms |

The selection comparison remains `bytes + next.bytes > 256 * MiB * .72`.
The decimal threshold is not rounded before comparison; integer byte counts at
or below 193,273,528 pass the normal gate. The existing imminent-use exception
and hard-budget admission checks remain unchanged. The optional hard-budget
argument is supplied only by the isolated browser harness; the application
continues to use 256 MiB. There are no decoder, asset, concurrency, eviction,
gameplay, evaluator, or production-default changes.

## Matched action

The authoritative Pyodide fixture used seed 431, Edge 160.0.4443.27, a 1280 x 720
viewport, the same built site, canonical assets and evaluator proof. One player
command was submitted once; its automatic responses also played. Browser,
viewport, seed, evaluator proof and asset-overlay hashes match the prior trace.
The new run adds test-only image, queue and process-memory observers. Their
overhead is uncalibrated, so latency differences are not a repeatable speedup.

| Metric | 256 MiB | 512 MiB |
| --- | ---: | ---: |
| Active holds after target input | 3 | 0 |
| Active holds above 33.4 ms | 3 | 0 |
| Maximum active hold | 149.0 ms | 0 ms |
| First-use readiness misses after input | 2 | 0 |
| First pose after input | 118.7 ms | 118.0 ms |
| Last completion after input | 14,640.6 ms | 14,206.9 ms |
| Peak logical reservation | 255.00 MiB | 509.31 MiB |
| Fallbacks | 0 | 0 |

Active means a resource wait during playback after the first pose, matching the
existing qualification definition. Opening waits are distinct: the 512 MiB
trace recorded 87.5, 183.6, 93.9 and 91.8 ms for the four action openings after
input. They are not included in the active-hold metric. A 47.9 ms active hold
also occurred during encounter setup **before** the target input; it is not
evidence of universally stall-free playback. The pre-input median frame interval
was 16.7 ms. During the measured input window, frame interval median/p95/max
were 16.7/16.9/33.3 ms, versus 16.7/16.9/50.0 ms in the prior trace. These are
browser animation-frame observations, not display or GPU timing.

## Previously blocked resources

Times below are relative to the target input. A positive lead is before the
recorded first-use deadline. Both 256 MiB selections were rejected despite
early consideration; at 512 MiB the same projected working sets fit.

| Resource | 256 MiB rejection lead / projection | 512 MiB selection / projection | Request / admission | Ready / deadline | Remaining hold |
| --- | --- | --- | --- | --- | ---: |
| Iron Decree | 742 ms / 300,664,822 B | 750 ms / 300,664,822 B | +3,840.3 / +3,840.9 ms | +4,030.0 / +4,589.4 ms | 0 ms |
| Retreat | 714 ms / 312,503,235 B | 707 ms / 312,503,235 B | +5,523.5 / +5,525.1 ms | +5,703.8 / +6,229.4 ms | 0 ms |

Iron Decree prepared in 189.7 ms (fetch 53.0, verify 34.2, decode 98.8 ms);
Retreat prepared in 180.3 ms (fetch 56.7, verify 16.2, decode 102.9 ms).
Their readiness leads were 559.4 and 525.6 ms. The prior run requested them
8.8 and 3.4 ms after their deadlines and held for 149.0 and 140.3 ms. The
projected coexistence figures are conservative logical estimates, not proven
minimum physical memory requirements.

The prior `branoc-idle` resource was evicted at +12,790.4 ms, requested at
+12,956.4 ms and held for 79.4 ms on reuse. At 512 MiB it remained resident through the
observed subsequent uses: no idle eviction or new queue request during the
target action. The pressure-induced reload was avoided in this trace; future
reuse is not predicted by the scheduler.

## Pressure and ownership

| Trace-wide count, including setup | 256 MiB | 512 MiB |
| --- | ---: | ---: |
| Queue requests | 62 | 41 |
| Image requests | 56 | 40 |
| Eviction requests / completions | 38 / 38 | 18 / 18 |
| Memory waits | 1 | 0 |
| Logged coexistence rejections | 10 | 0 |
| Reloads after eviction, same queue | 24 | 10 |

After the target input, eviction requests were 24 versus 16; memory waits were
1 versus 0 and logged coexistence rejections 5 versus 0. The 512 MiB trace has
11 repeated queue requests in the same scene and 10 repeated image requests
within a scene. Evictions remain active: capacity did not eliminate resource
churn. The [offline comparison](p6-r4-evidence/residency-budget-512-summary.json)
lists each evicted resource and the next observed request/use where available.
Use timestamps cover first-use observations, not every repeated frame.

All 18 eviction requests were for ready, unleased entries; no invalid eviction
or stale lease was observed. Both observed queues closed with zero entries,
active work and charged bytes. All 40 image requests had a corresponding drop;
observed object-URL bytes returned to zero. Seven ready-frame layers passed the
existing source-cell offset and pixel check. Frozen canvases are checked for
dimensions only; this is not a full-animation or GPU-compositing comparison.

## Memory observations

The exact logical high water was 534,048,661 bytes: 498,996,079 base resource
reservation bytes plus 35,052,582 temporary bytes, with zero unmapped or retained
frame bytes at that sample. The base reservation includes 37,754,479 encoded,
229,965,440 decoded RGBA estimate, 229,965,440 upload allowance and 1,310,720
overhead bytes. Temporary fetch and decode estimates were 9,362,470 and
25,690,112 bytes. These are accounting components, not measured GPU allocations.

| Sample | Baseline | Sampled peak | Ready | After disposal |
| --- | ---: | ---: | ---: | ---: |
| Logical reservation, MiB | 455.46 | 509.31 | 455.46 | 0 |
| Resident reservation, MiB | 455.46 | see high water above | 455.46 | 0 |
| Temporary reservation, MiB | 0 | 33.43 at high water | 0 | 0 |
| Observed image blob bytes, MiB | 33.71 | 36.57 | 33.71 | 0 |
| Decoded RGBA estimate, MiB | 210.31 | 227.19 | 210.31 | 0 |
| CDP JS heap used, MiB | 16.85 | 23.95 | 23.95 | 17.25 |
| Windows process working-set sum, MiB | 1,698.23 | 1,947.78 | 1,864.71 | 1,787.99 |
| Windows process private-byte sum, MiB | 999.17 | 1,188.41 | 1,112.93 | 1,035.66 |

The logical high water comes from queue instrumentation; other peaks are
periodic samples, not continuous maxima or simultaneous measurements. CDP
reported 16.125 MiB of Wasm linear memory at scene mount; no independent
post-disposal Wasm measurement was captured. Process sums cover the isolated
browser's reported process IDs. Working sets can double-count shared pages,
private bytes are committed virtual memory, and one periodic sample missed an
exiting process. Neither is a unique physical RAM total. Browser-managed caches,
allocator retention and GPU residency cannot be inferred from queue disposal.
No reliable GPU-memory counter was available. No unrelated peaks are summed.

## Evidence and reproduction

- [Raw 512 MiB trace](p6-r4-evidence/residency-budget-512-trace.json.gz),
  SHA-256 `507D06058834B68EB617E1BC986976CAF7C48667C924D85E565D9F8CB9EBADB3`.
- [Offline summary](p6-r4-evidence/residency-budget-512-summary.json),
  SHA-256 `C06D7D67E69E085669EDE98157FAC5316F92BA7097C6AFE7B6A1DD68235ED2AE`.
- [Prior 256 MiB trace](p6-r4-evidence/residency-counterfactual-trace.json.gz).
- Focused queue, image and selection tests: 20 passed. The exact original
  soft-gate boundary is covered by a regression test.

Reproduce the comparison without launching another browser:

```powershell
node root/tests_graphics/r4_budget_analysis.mjs docs/current/native/p6-r4-evidence/residency-counterfactual-trace.json.gz docs/current/native/p6-r4-evidence/residency-budget-512-trace.json.gz summary.json
```

The raw trace records resource stages, selection, admission, ownership, frame
events, memory samples, and source/proof hashes. All seven captured source hashes
matched the tested working tree. No campaign, native, endurance or physical-device
qualification was run.

## Next disposition

Review this isolated feasibility result before authorizing a representative
workload and platform-memory qualification. Do not infer a production budget,
campaign stability, reuse-aware eviction correctness or adoption approval.
The result establishes that capacity can be a limiting factor without proving
that 512 MiB is necessary or suitable for every target.
