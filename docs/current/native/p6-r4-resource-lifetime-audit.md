# P6 R4 Resource Lifetime and Retention Audit

## Disposition

Phase A is complete. The 512 MiB trace reconciles exactly, but it does not establish a safe production retention policy or a minimum budget. No production change or Phase B experiment is recommended yet. Five of ten reloads have a plausible *local, hindsight-only* alternative eviction set; the other five do not under the conservative test below. These alternatives overlap and cannot be combined into a savings estimate.

The measured target action had no active playback holds after input. It still had four opening waits, and setup had a 47.9 ms active hold before input. This is not a claim of universally uninterrupted playback.

Baseline: `native-experiments` at `d8d4f9f5a6d26efa280da97d24e7dac6cc6b777e`. No browser or native run, scheduling change, budget change, asset change, or production-default change was made. `native`, #60 and #62 remain outside this audit.

## Evidence and reproduction

- [Detailed inventory, lifetimes, eviction alternatives and holds](p6-r4-evidence/residency-budget-512-lifetime-audit.json)
- [512 MiB trace](p6-r4-evidence/residency-budget-512-trace.json.gz), SHA-256 `507d06058834b68eb617e1bc986976caf7c48667c924d85e565d9f8cb9ebadb3`
- [Existing comparison](p6-r4-evidence/residency-budget-512-summary.json) and [prior trace](p6-r4-evidence/residency-counterfactual-trace.json.gz)
- [Budget isolation report](p6-r4-resource-budget-isolation.md)
- [Offline reconstruction](../../../root/tests_graphics/r4_lifetime_audit.mjs)

From the repository root:

```powershell
node root/tests_graphics/r4_lifetime_audit.mjs docs/current/native/p6-r4-evidence/residency-budget-512-trace.json.gz audit.json
```

The script checks both trace hashes against the existing summary, verifies the seven captured source hashes byte-for-byte, reconciles every recorded ledger change, and asserts the ready inventory. Output paths are optional; without one it prints JSON. A checkout with different line endings may fail the source-byte check. No browser is launched.

Implementation references: [queue admission, leases, LRU and disposal](../../../root/web/play/woodland/deadline_schedule.mjs), [selection, presentation and reservation accounting](../../../root/web/play/woodland/presentation_delivery.mjs), and [verified image lifecycle](../../../root/web/play/woodland/verified_images.mjs).

All times below are milliseconds relative to the target input, not wall-clock timestamps. A MiB is 1,048,576 bytes. The JSON includes exact byte counts, content paths and digests, admission and image readiness, stage durations, lease intervals, observed uses, plan evidence, later requests, waits, and per-eviction alternatives. Times are rounded to 0.1 ms for display.

## Ready-state ledger

At +14,459.9 ms, 18 ready resources account for all 477,588,569 bytes (455.46 MiB). There were no temporary or retained-frame charges at this checkpoint. Headroom was 59,282,343 bytes (56.54 MiB). The trace high water was separately 534,048,661 bytes (509.31 MiB), leaving only 2.69 MiB then; neither figure is physical GPU memory.

| Charged component | Bytes | MiB |
| --- | ---: | ---: |
| Encoded image blobs | 35,352,409 | 33.71 |
| Decoded RGBA estimate | 220,528,256 | 210.31 |
| Upload allowance | 220,528,256 | 210.31 |
| Per-resource overhead, 18 x 65,536 | 1,179,648 | 1.13 |
| Total | 477,588,569 | 455.46 |

The decoded estimate and upload allowance are separate obligations in the existing ledger, not measured duplicate GPU allocations. Temporary fetch/decode charges are separate during loading. No unmapped charge remains at ready.

## Inventory and retention

R = required ownership (priority-zero leases); V = observed reuse valuable within the same residency; U = unclassified future retention value. Each R entry had two live leases at the checkpoint. No other ready entry had a lease, and no imminent or speculative lease was present. Unleased means eligible for eviction, not unnecessary. The V classification is retrospective: `branoc-hit` was observed in plans 7, 8 and 9. The U entries have observed uses and measurable preparation costs, but the trace does not establish whether retaining them beyond the last observed use is valuable. Prior eviction/reload shows reuse, not that retention would have been the best choice.

| Resource / clip | Base bytes | Admitted | First / last observed use | Admission to image-ready | Class |
| --- | ---: | ---: | ---: | ---: | --- |
| goblin_warrior-idle | 21,746,188 | -13,581.4 | -13,403.5 / 14,206.4 | 177.8 | R |
| lord-battlefield-environment-master | 20,213,517 | -13,581.3 | -13,336.3 / 12,223.6 | 244.9 | R |
| battle-standard | 2,517,458 | -13,403.5 | -13,331.5 / 12,223.6 | 71.8 | R |
| goblin_lord-idle | 30,215,901 | -13,336.3 | -13,219.5 / 12,223.6 | 116.8 | R |
| goblin-idle | 17,516,211 | -13,331.5 | -13,186.5 / 12,223.6 | 144.8 | R |
| entrydust | 9,005,946 | -13,219.5 | -13,099.6 / 12,223.6 | 37.3 | R |
| branoc-idle | 15,007,674 | -13,186.6 | -13,099.6 / 12,139.6 | 86.1 | R |
| branoc-hit | 13,532,415 | -7,408.6 | -7,322.7 / 12,223.6 | 85.0 | V |
| goblin_lord-approach | 56,094,227 | 3,126.2 | 3,309.4 / 3,840.9 | 182.6 | U |
| goblin_lord-retreat | 55,816,187 | 5,525.1 | 6,240.0 / 6,240.0 | 178.7 | U |
| goblin-approach | 28,362,392 | 7,575.2 | 7,668.0 / 7,774.7 | 92.6 | U |
| goblin-enemy_goblin_move_slash | 25,629,236 | 7,668.0 | 8,540.0 / 8,874.0 | 106.5 | U |
| goblin-enemy_goblin_move_slash-fx0 | 15,991,368 | 7,774.7 | 8,840.0 / 8,874.0 | 36.5 | U |
| goblin-retreat | 28,200,483 | 8,873.9 | 9,207.0 / 9,207.0 | 87.1 | U |
| goblin_warrior-approach | 34,571,656 | 10,125.7 | 10,217.0 / 10,224.8 | 90.9 | U |
| goblin_warrior-enemy_goblin_warrior_move_shieldbreaker_chop | 40,586,767 | 10,224.7 | 11,606.6 / 12,223.6 | 118.1 | U |
| warrior-shieldbreaker-trail | 28,531,488 | 11,606.8 | 12,139.6 / 12,223.6 | 35.7 | U |
| goblin_warrior-retreat | 34,049,455 | 12,223.6 | 12,806.4 / 12,806.4 | 131.7 | U |

Required: 116,222,895 bytes (110.84 MiB); reuse valuable: 13,532,415 (12.91 MiB); unclassified: 347,833,259 (331.72 MiB). The table covers 13 actor animations, one environment, one prop and three effects. Paths, dimensions, individual charge components and subsequent requests are in the JSON.

### Lifetimes and evidence limits

A queue request is evidence of selection; admission reserves base plus temporary bytes; image fetch, verification and decode precede readiness; leases protect the entry until release. A ready unleased entry remains cached until pressure evicts it or disposal closes the queue. A later request may prepare it again. The trace records 41 queue requests, 40 image preparations, 18 budget evictions and 10 completed reloads. One additional queue request was cancelled before admission. All 18 evictions were of ready unleased entries and matched the recorded least-recently-used ordering. No invalid eviction or ledger mismatch was observed.

`branoc-idle` bridged two measured zero-lease intervals of 364.3 and 365.0 ms, then reacquired priority-zero ownership without reloading. This is demonstrated beneficial retention. The initial `battle-standard` request in the setup scene has no first-use/visible-sample marker, but the ready-frame pixel check passed for the prop; its target-scene instance held required leases and has observed uses. It is not evidence of waste. The cancelled Shieldbreaker request never loaded. Both queues closed with zero charged bytes, entries and active work.

First-use probes and memory snapshots are sampled observations, not a record of every painted frame. A last observed use is not a proven last use. The seven pixel checks cover selected source cells, not every frame or GPU output. No resource is proven potentially unnecessary; no defensible memory-saving target follows from the 331.72 MiB unclassified total. The trace does not demonstrate duplicate simultaneously charged identities or redundant retained frames. The additive upload allowance is intentional. Browser-managed memory, GPU residency and process memory are not reconstructed from this ledger.

## Churn: all ten completed reloads

Each eviction was caused by an actual budget admission, not an invalid lease removal. The shortfall is the remaining logical shortage immediately before that eviction, not the victim's size. Other unleased capacity existed at each point, but its future value was not known. The known plan had no later first-use deadline for the victim at eviction; the next action's plan was not yet available. A prior use is not a reliable prediction of another use.

| Victim | Evict | Next completed request | Gap | Prepare after admission | Shortfall MiB | Admission requiring room | Local alternative MiB |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Lord retreat | 116.9 | 5,523.5 | 5,406.6 | 178.7 | 5.4 | Crestgrave | none |
| Lord approach | 1,673.9 | 3,125.5 | 1,451.6 | 182.6 | 6.7 | Branoc retreat | 54.0 |
| Goblin retreat | 3,125.9 | 8,873.3 | 5,747.4 | 87.1 | 24.2 | Lord approach | 47.9 |
| Goblin approach | 3,840.4 | 7,574.9 | 3,734.5 | 92.6 | 73.4 | Iron Decree | 47.9 |
| Goblin slash | 3,840.7 | 7,575.0 | 3,734.3 | 106.5 | 46.3 | Iron Decree | 25.6 |
| Goblin slash FX | 3,840.7 | 7,575.0 | 3,734.3 | 36.5 | 21.9 | Iron Decree | 22.3 |
| Shieldbreaker trail | 3,840.8 | 11,606.7 | 7,765.9 | 35.7 | 6.6 | Iron Decree | none |
| Warrior retreat | 4,673.5 | 12,222.9 | 7,549.4 | 131.7 | 11.7 | Iron Decree FX | none |
| Warrior approach | 5,523.6 | 10,124.5 | 4,600.9 | 90.9 | 40.6 | Lord retreat | none |
| Warrior Shieldbreaker | 5,524.1 | 10,224.2 | 4,700.1 | 118.1 | 7.6 | Lord retreat | none |

Names abbreviate the exact clip IDs in the inventory and JSON. The Warrior Shieldbreaker request at +10,124.5 was cancelled before admission; the completed request came at +10,224.2. Preparation is elapsed time from admission to image-ready, excluding queue wait. Goblin slash waited 92.8 ms for a worker; slash FX waited 92.8 ms behind the head and 106.7 ms for a worker. Both were ready before their observed uses. The Lord approach, Goblin approach and Warrior approach reloads contributed to the 183.6, 93.9 and 91.8 ms opening waits respectively. Other reloads had preparation cost but no observed hold.

The local alternative test substitutes currently unleased ready entries totaling at least the victim's base charge, which remain resident and do not reacquire a lease until the victim's next observed use in the frozen trace. It chooses the fewest entries, then the smallest excess. It is a retrospective feasibility check, not a runnable policy:

- Lord approach: slash FX plus Warrior Shieldbreaker (54.0 MiB).
- Goblin retreat and Goblin approach: Branoc approach plus Crestgrave (47.9 MiB each).
- Goblin slash: Branoc approach (25.6 MiB).
- Goblin slash FX: Crestgrave (22.3 MiB).

These choices overlap. They could displace other future needs, change admission order, or cause later reloads; none is a proven global improvement. For the other five victims, no set met this conservative frozen-trace test. The full JSON lists alternatives at each eviction, later lease/drop times and the known plan. There is no justified additive memory or latency saving.

## Opening and setup waits

| Phase | Wait | Missing resource | Evidence |
| --- | ---: | --- | --- |
| Opening, after input | 87.5 | Branoc approach | New plan known at +30.3; requested +30.4, no prior eviction. Fetch / verify / decode 29.6 / 7.5 / 46.8 ms. |
| Opening, after input | 183.6 | Lord approach | Evicted +1,673.9; plan known +3,125.5 and requested immediately. Fetch / verify / decode 53.9 / 24.2 / 99.7 ms. |
| Opening, after input | 93.9 | Goblin approach | Evicted +3,840.4; plan known +7,574.8, requested +7,574.9. Fetch / verify / decode 35.5 / 9.2 / 45.7 ms. |
| Opening, after input | 91.8 | Warrior approach | Evicted +5,523.6; plan known +10,124.5, requested immediately. Fetch / verify / decode 34.4 / 9.8 / 44.8 ms. |
| Playback, before input | 47.9 | Branoc hit | Plan known -8,690.9; request -7,408.7, deadline -7,383.2, ready -7,323.6. Fetch / verify / decode 29.1 / 6.0 / 48.1 ms. |

The four opening requests had no recorded queue waits or admission blockage. Their plan became available at the next dispatch, near the prior completion; three also needed previously evicted sheets. Preparation dominated the wait. The trace does not show that the next authoritative plan could have been known earlier. The pre-input hit was known much earlier but was selected through the soft-gate bypass with only 26 ms lead. The bypass fit the hard budget and admission was immediate. The source permits only the first imminent bypass; the trace does not record every suppressed selection, so the exact earlier competing selection is unproven. Startup and other pre-input opening waits are separately recorded in the JSON, not included in the four after-input waits.

## Decision and next evidence

No retention-policy correction is justified yet. The observed local swaps expose a potential cost of LRU but require knowledge of later actions; a blanket keep-or-evict rule could displace an earlier useful resource. Likewise, changing the budget or releasing accounting allowances would not establish efficiency.

If further diagnosis is authorized, capture per-frame selection decisions for the single pre-input hit, including the first imminent candidate and why each candidate is skipped, and capture which future plan information actually exists at each eviction. This would distinguish a live, reusable prediction from hindsight. A later isolated experiment must preserve the 512 MiB hard budget, 184.32 MiB absolute soft gate, 750 ms lookahead, deadline policy, canonical assets and 33.4 ms threshold. Do not begin Phase B without review and authorization. Opening fixes, representative workloads, native/device qualification and production adoption remain deferred.
