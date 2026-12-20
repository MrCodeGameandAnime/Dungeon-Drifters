# P6 R4 Targeted Deadline Selection Correction

## Disposition

**REVISE.** The narrow exception was feasible to implement and concealed eight
of ten control holds in one matched Goblin Lord action. It did not meet the
33.4 ms maximum: the candidate's worst active hold was **149.0 ms**. Do not
resume the residency batch or integrated qualification on this evidence.

Baseline: `f2b78f00cd26a7e9bd72bbf302615b71c4ce67ae` on
`native-experiments`. The hard cap remains 256 MiB and the soft gate remains
72% (184.32 MiB). The 71.68 MiB difference is not free space at every frame.

## Implementation review

`selectPresentationUses()` retains visible resources first and the existing
soft-gated selection for other policies and non-imminent work. Under `deadline`,
only the earliest nonvisible first use within 750 ms may cross the soft gate.
`DeadlineQueue.preparationRoom()` is a read-only, conservative preview: it counts
the current ledger, all proposed selections and their temporary reservations,
and subtracts only completed, unleased sheets outside the proposed selection.
Existing outgoing leases, in-flight work, cancelled work still charged to the
queue, and frame reservations remain counted. The existing queue admission,
eviction and lease rules still perform and enforce actual allocation. No visible
or outgoing lease is forcibly released. The evaluator still owns first-use
timing and playback progression.

The preview deliberately assumes all proposed temporary work overlaps; it can
reject a combination that might fit after later releases. It does not establish
that a different schedule is impossible. Cancellation, disposal and the original
hard-budget guard remain unchanged. No decoder, asset, gameplay or production
default changes were made.

## Controlled comparison

One player command was submitted once in each trace, with the same seeded
authoritative fixture (seed 431), 1280 x 720 viewport, Edge 160.0.4443.27, R4
site and encoded bundle. The evaluator proof hashes and overlay asset hash match.
The browser played the command's automatic responses as well. There were no
additional actions, campaign batches, native runs or physical-device tests.

| Metric | Control | Candidate |
| --- | ---: | ---: |
| Active holds | 10 | 3 |
| Holds over 33.4 ms | 9 | 3 |
| Maximum active hold | 213.7 ms | 149.0 ms |
| Peak logical reservation | 254.25 MiB | 255.00 MiB |
| First pose after input | 191.9 ms | 118.7 ms |
| Last completion after input | 15,245.8 ms | 14,640.6 ms |
| Fallbacks | 0 | 0 |

The trace uses wall time, not CPU time. The candidate adds first-use, admission
and selection snapshots and test-only queue/scene ownership observers; the
control did not have those observers. Both have substantial uncalibrated trace
overhead. Latency differences are not a repeatable performance qualification.
Logical reservations are not process, Wasm, JavaScript or GPU memory.

### Matched holds

Positive lead means time before the effective first-use deadline. `Ready lead`
is when the image became ready relative to that deadline, not the request time.
All times are ms. Plan and clip identities match the control's first-use plan.

| Plan / clip | Control hold | Candidate request lead | Candidate ready lead | Candidate hold |
| --- | ---: | ---: | ---: | ---: |
| 6 / `goblin_lord-hit` | 103.7 | 450.8 | 337.9 | 0 |
| 6 / `branoc-retreat` | 100.3 | 364.7 | 275.2 | 0 |
| 7 / `goblin_lord-iron_decree` | 157.2 | -8.8 | -157.6 | 149.0 |
| 7 / `goblin_lord-iron_decree-fx0` | 41.4 | 720.5 | 679.5 | 0 |
| 7 / `branoc-hit` | 51.7 | 77.0 | 13.2 | 0 |
| 7 / `goblin_lord-retreat` | 213.7 | -3.4 | -143.5 | 140.3 |
| 8 / `goblin-retreat` | 105.5 | 325.9 | 237.9 | 0 |
| 9 / `warrior-shieldbreaker-trail` | 28.6 | 532.8 | 498.5 | 0 |
| 9 / `branoc-hit` | 54.1 | 79.6 | 30.2 | 0 |
| 9 / `goblin_warrior-retreat` | 115.3 | 188.9 | 62.9 | 0 |

The remaining two first-use sheets were considered early but rejected by the
conservative coexistence check:

| Clip | Lead when rejected | Charged | Reclaimable | Additional | Projected / limit |
| --- | ---: | ---: | ---: | ---: | ---: |
| `goblin_lord-iron_decree` | 742 ms | 236,047,586 | 50,198,049 | 114,815,285 | 300,664,822 / 268,435,456 |
| `goblin_lord-retreat` | 714 ms | 252,406,447 | 30,215,901 | 90,312,689 | 312,503,235 / 268,435,456 |

The first rejection retained the visible approach sheet and selected speculative
leases; the second retained the visible decree and effect and an outgoing Branoc
sheet. At actual admission, after the working set changed, the sheets still
needed 148.8 and 140.1 ms respectively to prepare. Neither was queued early.
These projections establish why this exception declined them, not an absolute
lower bound for all possible schedules.

One additional 79.4 ms hold occurred on `branoc-idle` in plan 9. Its first use
had already been ready, but it was evicted unpinned at input +12,790.4 ms under
budget pressure and requested again at +12,956.4 ms. First-use deadlines do not
predict that later re-use. The eviction was valid under existing ownership.

## Ownership and visual checks

- All 38 recorded eviction requests were for ready resources with no live queue
  leases. No invalid evictions were observed.
- At the ready checkpoint the live queue had 238,963,188 resident bytes, no active
  or queued work, and no stale leases. After disposal both observed queues were
  closed with zero entries and zero charged bytes.
- Seven ready-frame layers passed source-cell offset and pixel checks. Frozen
  canvases, if present, are checked only for dimensions. This is not an
  independent full-animation or GPU-compositing pixel comparison.
- No fallback, page error, trace omission or presentation ring overflow was
  recorded. Focused queue, selection and image tests: **19 passed**.

## Evidence and reproduction

- [Raw counterfactual trace](p6-r4-evidence/residency-counterfactual-trace.json.gz),
  SHA-256 `789CCE4E16319E8FBC33A1ABE308A9308CB840687D982C020A578EF0ABC0AA57`.
- [Offline comparison](p6-r4-evidence/residency-counterfactual-summary.json),
  SHA-256 `C92550CB79D733E2F1C90BD4F54F3B11A3EC3F4C45F22F6C5319289C14C40DF8`.
- [Control trace](p6-r4-evidence/residency-hold-trace.json.gz) and
  [control diagnosis](p6-r4-active-resource-hold-diagnosis.md).
- The raw trace contains resource identities, selection and admission snapshots,
  readiness, evictions, stage timing, ownership checks and captured source and
  proof hashes. All six captured source hashes matched the tested working tree.

The comparison can be regenerated offline without another game action:

```powershell
node root/tests_graphics/r4_counterfactual_analysis.mjs docs/current/native/p6-r4-evidence/residency-hold-trace.json.gz docs/current/native/p6-r4-evidence/residency-counterfactual-trace.json.gz summary.json
```

## Next disposition

Do not adopt or qualify this candidate as passing. Review the conservative
coexistence rejection and later re-use eviction before authorizing any further
experiment. No additional correction or browser action was performed. `native`
and production defaults remain unchanged; #60 and #62 remain open.
