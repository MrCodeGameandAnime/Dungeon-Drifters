# P6 R4 Active Resource Hold Diagnosis

## Scope and result

Baseline: `d101f68daf03c1c72c53171ab52317c6843ef7fe`, `native-experiments`.
One seeded, authoritative Goblin Lord player command was submitted and accepted once.
The browser also presented the setup events and automatic responses to that command. No
other encounter, campaign, native qualification, or repeated action was run.

The instrumented run reproduced a **213.7 ms** maximum active hold, compared with
the earlier **218 ms** observation. These are different runs; the earlier hold was
not instrumented. The traced maximum is `goblin_lord-retreat`: the sheet was
requested at first use, then spent 50.7 ms fetching, 16.8 ms verifying and 141.6 ms
in the browser decode call. Queue admission took 0.5 ms. The trace supports late
selection plus asynchronous decode/fetch latency, not a prolonged admission stall.
No scheduling correction was implemented. #60 and #62 remain open.

## Evidence

- [Raw monotonic trace](p6-r4-evidence/residency-hold-trace.json.gz), SHA-256
  `9239D1E3DD1BF9A699FB36AF474ECF23A6B9606FEDE7160FF38A8DF6E8EAEB43`.
- [Offline per-hold and memory summary](p6-r4-evidence/residency-hold-summary.json), SHA-256
  `C72BA95778F999701E815E3DFEFF536DFAF5D9DDCC65732C15ED0E2BA33B969C`.
- The trace includes source and evaluator hashes, browser version, network timing,
  queue and image lifecycle events, lease changes, priority changes, evictions,
  hold boundaries, long tasks, and resource-level high-water/hold snapshots.
- The summary includes all 26 holds. The 10 active playback holds after input are
  below; the four post-input opening waits and earlier setup waits are separate.
  Nine of the ten active holds exceed 33.4 ms. There was no fallback.

Times are milliseconds on `performance.now()`. `Late` is the request time after
the effective first-use deadline; zero means at the deadline. Fetch, verification
and decode are elapsed wall times, not CPU-time measurements. The stage totals
can differ slightly from the hold because work starts just before the hold and
includes promise, paint and instrumentation overhead.

| Clip | Hold | Late | Queue | Fetch | Verify | Decode |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `goblin_lord-hit` | 103.7 | 14.6 | 0.2 | 32.9 | 10.4 | 58.1 |
| `branoc-retreat` | 100.3 | 14.0 | 0.2 | 29.8 | 8.2 | 59.0 |
| `goblin_lord-iron_decree` | 157.2 | 2.9 | 0.5 | 52.3 | 16.8 | 84.3 |
| `goblin_lord-iron_decree-fx0` | 41.4 | 15.8 | 0.3 | 11.0 | 1.7 | 27.1 |
| `branoc-hit` | 51.7 | 1.3 | 0.1 | 18.6 | 4.0 | 26.9 |
| `goblin_lord-retreat` | 213.7 | 12.4 | 0.5 | 50.7 | 16.8 | 141.6 |
| `goblin-retreat` | 105.5 | 8.0 | 0.0 | 60.0 | 7.8 | 35.4 |
| `warrior-shieldbreaker-trail` | 28.6 | 8.7 | 0.3 | 9.7 | 0.8 | 16.4 |
| `branoc-hit` | 54.1 | 0.0 | 0.2 | 20.8 | 5.6 | 25.4 |
| `goblin_warrior-retreat` | 115.3 | 16.0 | 0.4 | 61.2 | 8.5 | 43.2 |

Every active resource was requested at or after its effective deadline with
priority 0; none had an observed queue wait for workers or memory. The trace
shows 55 to 175 painted frames since plan start or the last drop before each
request. In `presentation_delivery.mjs`, `select()` considers future resources in
first-use order but skips those exceeding its 72% soft selection limit. Given
the recorded absence of a live request on those frames, that gate explains the
late selection. The gate itself was not separately logged per frame; this is a
source-derived inference, not a measured duration. Some sheets had been evicted
earlier, including both `branoc-hit` requests.

## Memory and hypothesis disposition

The logical high-water mark was **266,602,159 bytes** (254.25 MiB), leaving
1,833,297 bytes (1.75 MiB) of the unchanged 256 MiB budget. It occurred during
opening, not the longest active hold. At that instant the ledger contained:

| Disjoint ownership category | Bytes |
| --- | ---: |
| Visible | 144,406,724 |
| Outgoing | 17,516,211 |
| Speculative | 0 |
| Reclaimable, unpinned | 13,532,415 |
| Other, including active incoming work | 91,146,809 |

The same total comprises 19,243,097 encoded, 97,156,736 decoded,
97,156,736 upload allowance, 655,360 overhead, 13,592,918 fetch temporary and
38,797,312 decode temporary bytes. Retained frames and unmapped bytes were zero
at the high-water mark. These are ledger charges, not measured process, JS, Wasm
or GPU residency. Full resource identities and overlapping visibility flags are
in the raw snapshots.

| Hypothesis | Finding |
| --- | --- |
| Late scheduling | Supported: all ten active requests were created at or after first use. The soft selection gate is the likely reason they were not prefetched. |
| Queue contention / incorrect priority | Not supported for active holds: priority 0, 0.0-0.5 ms request-to-admission, no recorded worker wait for those requests. Worker waits occurred during setup. |
| Memory pressure | Not the long active stall. One 0.5 ms memory wait occurred during opening at input +8296 ms: 91,146,809 bytes needed, 82,863,959 available; eviction made admission possible. Several active holds also evicted unpinned entries promptly. |
| Fetch | Contributes 9.7-61.2 ms. For the longest hold, browser network completion preceded the fetch callback by 21.6 ms. |
| Integrity verification | Contributes 0.8-16.8 ms, but is not the largest stage in the longest hold. |
| Decode | Contributes 16.4-141.6 ms; dominant in the longest hold. Decode wall time includes browser scheduling and callback delivery. |
| Readiness / paint | Image-ready to hold-end was 0.3-1.3 ms for these holds. No evidence of a long post-ready block. |
| Main thread | No Long Tasks API entry overlaps an active hold. This does not exclude sub-50 ms work or callback scheduling delays. No CPU or GPU profiler was used. |

## Instrumentation and limits

`r4trace=1&r4resources=1` enables the bounded diagnostic stream. The normal
presentation policy, queue ordering, memory budget and gameplay remain unchanged.
The trace recorded 64,910 events with none omitted. Per-frame lease and priority
churn produces many events; trace allocation, snapshots and browser event delivery
can perturb timings. Overhead was not separately calibrated. No repeat run was
performed to estimate it. Use the result for attribution, not release performance
qualification. The Long Tasks API only exposes tasks of at least 50 ms.

The offline analyzer is `root/tests_graphics/r4_resource_hold_analysis.mjs`.
To regenerate the summary without running the game:

```powershell
node root/tests_graphics/r4_resource_hold_analysis.mjs docs/current/native/p6-r4-evidence/residency-hold-trace.json.gz summary.json
```

The capture uses `r4_browser_residency.mjs --bundle=<existing R4 bundle>
--diagnose-hold` with the existing built R4 site and seeded Python fixture. The
output path must not already exist; the mode submits exactly one command. The raw
trace records the specific source and proof hashes. Fifteen focused in-process
queue/image tests passed before capture; no additional browser qualification ran.

## Proposed correction, not implemented

First evaluate a narrow change to `select()`: allow the earliest imminent required
resource to be prefetched ahead of the 72% soft selection gate when the existing
hard-budget reservation and eviction rules permit it. Keep speculative work
subordinate, preserve the hard 256 MiB cap and existing leases, and do not change
the assets or evaluator. This is a hypothesis for a later focused test, not a
qualified fix; the visible working set may still preclude early admission.
Stop here for review before changing scheduling or resuming qualification.
