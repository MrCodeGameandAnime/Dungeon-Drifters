# P6 R4 | Architectural Diagnostics

## Disposition

**REVISE: source and offline investigation complete; Phase B remains unauthorized.**
R4 remains experimental. Production defaults, the native branch, issues #60 and
#62, the 512 MiB experimental budget, 184.32 MiB absolute soft gate, 750 ms
lookahead, 33.4 ms hold threshold, canonical assets and gameplay authority are
unchanged. No browser or native host was launched for this investigation.

The ledger is internally consistent, but is not a physical memory measurement.
The trace establishes a late request and a successful hard-room preview, not
the complete sequence of suppressed selection decisions. The browser can
potentially prepare metadata for an already resolved batch earlier than it
currently does; that is not foreknowledge of unsubmitted gameplay. Neither a
reduced allowance nor a new retention policy is justified by this evidence.

## Evidence and reproduction

Baseline: `6edbe138521966d870eac2d5202cc8eb2b85552c`. The
[resource lifetime audit](p6-r4-resource-lifetime-audit.md) and
[budget isolation report](p6-r4-resource-budget-isolation.md) retain the original
results. The [raw trace](p6-r4-evidence/residency-budget-512-trace.json.gz)
has SHA-256 `507d06058834b68eb617e1bc986976caf7c48667c924d85e565d9f8cb9ebadb3`.
The [offline analysis](../../../root/tests_graphics/r4_architectural_diagnostics.mjs)
checks its source hashes and the prior audit's trace hash. Its
[generated results](p6-r4-evidence/architectural-diagnostics.json) include the
selection timing, four opening waits and seven frozen-trace retention cases.

From the repository root:

```text
node root/tests_graphics/r4_architectural_diagnostics.mjs
```

Times below are relative to the recorded target input, not wall-clock time.
The trace has no omitted resource events or dropped presentation events, but
does not record every candidate evaluation or a batch-arrival timestamp.
Observed stage times are asynchronous elapsed times, not CPU profiles.

## P1 | Resource ownership and accounting

### Browser lifecycle

[VerifiedImages](../../../root/web/play/woodland/verified_images.mjs#L41)
fetches an ArrayBuffer, checks its digest, makes a Blob URL and awaits
`HTMLImageElement.decode()`. The pooled promise resolves to the image; leases
retain the entry until the last release. The fetch buffer is not explicitly
stored as a separate long-lived application field. The Blob and image backing
are browser-managed; their precise copies and lifetime cannot be established
from JavaScript references. The [painter](../../../root/web/play/woodland/presentation_wasm.mjs#L198)
holds source images, and creates DOM image clones for displayed layers.
Removing a layer, deleting maps and revoking the URL release application
ownership; none proves immediate release of decoded pixels or GPU memory.
There is no application-owned GPU texture handle or upload-completion fence.

The [delivery adapter](../../../root/web/play/woodland/presentation_delivery.mjs#L124)
charges a resident sheet at 4 bytes per pixel for decoded RGBA, another 4
bytes per pixel for upload allowance, encoded bytes and 65,536 bytes of
overhead. It charges a further 4 bytes per pixel plus twice the encoded size
plus 65,536 bytes while loading. The [queue](../../../root/web/play/woodland/deadline_schedule.mjs#L129)
owns admission, reclaimable entries and release. Its accounting is not an
allocation API. Optional frozen-frame canvases have a separate reservation;
the [painter](../../../root/web/play/woodland/presentation_wasm.mjs#L231)
replaces the layer with a canvas when that path is used.

### Reservation lifecycle matrix

| Component | Obligation and beginning | End and observability | Overlap, basis and possible narrowing |
|---|---|---|---|
| Encoded asset | Acquisition and Blob URL for the verified image; charged on admission | Last pool lease drops the URL and aborts outstanding work; application release observable, browser reclamation not observable | Overlaps decoded and upload estimates. Encoded file size is known, physical copies are not. No evidence to remove while the URL/image is retained. |
| Decoded RGBA | Decode and image-backed rendering; resident charge begins at admission | Last application image/DOM references can be removed; browser may keep or evict backing independently | 4 x width x height is an estimate, not measured allocation. Source image and clones may need decoded data again. No observed point proves backing is no longer needed during residency. |
| Upload allowance | Conservative allowance for browser-managed graphics residency while an image can be displayed; charged at admission | No portable upload or GPU-release signal; release with resident charge | Same size as RGBA by policy, not evidence of duplicate allocation or a temporary-only cost. Narrowing requires resource-correlated GPU evidence and a reliable lifetime boundary. |
| Temporary fetch | ArrayBuffer, hash and fetch overlap; charged at admission | Released when load settles, including cancelled work once settled | Estimate of twice encoded size plus overhead; overlaps resident, decode and upload allowances. Async stages are observable, actual browser copies are not. Narrow only with measured peak and completion evidence. |
| Temporary decode | Decode scratch during preparation; charged at admission | Released at load settlement, not at a separately measured scratch-free event | One RGBA-sized estimate. Overlaps fetch and resident estimates; decode completion is observable, scratch lifetime is not. A narrower boundary needs allocation evidence. |
| Retained frame | Independent canvas backing and displayed copy on snapshot | Released on replacement, reconciliation or disposal; application canvas removal is observable | Per-layer 8 x cell pixels plus 65,536 bytes. May coexist with full sheets during transition; no observed redundant retained frame in the audit. Physical copies remain opaque. |
| Per-resource overhead | Fixed bookkeeping allowance per resident resource, plus a separate temporary allowance | Removed with the associated charge | 65,536 bytes is a conservative constant, not a measured object size. No measured basis to reduce it; profile many small resources and allocator costs first. |

The ready-state 455.46 MiB is 33.71 encoded, 210.31 decoded estimate, 210.31
upload allowance and 1.13 overhead. The two pixel allowances are about 92.4%
of the total. The prior audit reconciled 18 resources; it did not establish
that 331.72 MiB of unclassified future reuse was waste. At the 509.31 MiB logical
high water, temporary charges were present. Post-disposal queue charge was zero,
not proof of immediate physical reclamation.

### Native comparison

[Resource jobs](../../../root/native/presentation/resource_jobs.cpp#L130)
read encoded bytes into a local vector, verify and decode to an SDL surface.
The worker retains a shared surface until its lease is released. The
[delivery owner](../../../root/native/presentation/resource_delivery.cpp#L175)
creates the texture through the
[SDL sink](../../../root/native/presentation/scene_renderer.cpp#L346),
resets the surface and reduces its logical charge to the texture-size estimate.
The renderer destroys the texture on erase; cancellation remains charged until
work is quiescent. The initial native reservation is 3 x RGBA-sized pixels plus
encoded bytes and 65,536 bytes. SDL surface pitch/format and driver allocation
may differ from the estimate. Texture creation returning does not prove GPU
work has completed. The legacy benchmark's optional
[`p6::decoded` cache](../../../root/native/tests_game/p6_trace.hpp#L18)
is diagnostic-only; it must not be mistaken for normal production retention.

Native has an explicit surface-to-texture ownership boundary. The browser
does not expose an equivalent boundary. Common ownership and scheduling do not
require identical accounting; a platform-specific budget model is defensible
only when its obligations are measured. Keep the existing conservative browser
charges and thresholds for now. No source evidence establishes a safe reduction.

### Physical evidence and validation

The previous 512 MiB experiment recorded CDP JS heap 16.85 MiB at baseline,
23.95 sampled peak and 17.25 after disposal; the scene-mount Wasm linear memory
was 16.125 MiB, with no independent post-disposal reading. The Windows process
working-set sum was 1,698.23 MiB at baseline, 1,947.78 sampled peak and
1,787.99 after disposal; private-byte sums were 999.17, 1,188.41 and 1,035.66
MiB respectively. These process sums can double-count shared pages, and
private bytes are not resident RAM. The prior trace's blob and RGBA values
are separate observations/estimates. Peaks need not coincide and must not be
summed. No reliable physical GPU counter was captured.

If the allowance becomes a material blocker, request a controlled single-image
lifetime capture with browser GPU-process/allocator tracing and correlated
acquire, decode, paint, release and idle markers. Browser-specific tracing is
not a portable per-resource guarantee. Compare repeated lifecycle captures
with the same image and viewport, recording JS, Wasm, process and GPU evidence
separately. A source-only reference count cannot validate a physical-memory
reduction.

## P2 | Selection diagnostics

Plan 4 was known at -8,690.9 ms; playback began at -8,583.2 ms. The
[selector](../../../root/web/play/woodland/presentation_delivery.mjs#L15)
always selects visible resources, then walks uses sorted by first use and
digest. Its soft comparison is strictly `bytes + next.bytes > softLimit`.
Only the first non-visible imminent candidate can bypass the gate, after a
hard-room preview. The first-imminent marker is consumed even if that candidate
fits the soft gate or its preview fails. The adapter's absolute gate remains
based on 256 MiB, not the experimental hard budget.

| Plan 4 resource | First use in plan | Deadline relative to input |
|---|---:|---:|
| Goblin slash | 860 ms | -7,723.2 ms |
| Slash effect | 1,160 ms | -7,423.2 ms |
| Branoc hit | 1,200 ms | -7,383.2 ms |
| Goblin retreat | 1,530 ms | -7,053.2 ms |

Branoc hit enters the 750 ms window at -8,133.2 ms. The earlier slash and
effect can precede it in the ordered walk while they are non-visible and
imminent. At -7,408.8 ms the recorded bypass selected hit with 186,205,891
bytes already selected and 13,532,415 candidate bytes, above the
193,273,528.32-byte soft gate. The hard preview fit: 420,633,880 charged,
234,427,989 reclaimable, 21,952,253 additional, projected 208,158,144 within
536,870,912. This was a preview, not a reservation of all future work.

The request followed at -7,408.7 ms; first use was -7,370.7 ms, ready
-7,323.6 ms. Preparation included fetch 29.1, verification 6.0 and decode
48.1 ms, plus other overhead; only the final 47.9 ms was spent holding
playback. No queue wait was recorded for this request.
The request preceded its deadline by only 25.5 ms. A hard-budget admission
block is not demonstrated at that point.

**Established:** the gate can suppress hit despite its known deadline; the
ordering and single-imminent rule provide a plausible mechanism. **Not
established:** which candidate consumed the exception on each earlier frame,
the exact visible/selected byte totals at those frames, or whether earlier
hard-room previews would have fit. The trace records changed exception
decisions, not all skips. Worker contention, processing variance and
main-thread delay cannot be fully excluded for the earlier interval; the
recorded request itself shows no queue wait.

If approved, add a bounded, opt-in diagnostic for plan 4's setup only: frame
time, ordered key and first-use deadline, visible/ready/leased state,
selected bytes, normal-gate result, imminent and first-imminent identity,
exception consumption, skip reason, coexistence preview and admission/ready
times. Include scheduling and main-thread timing, and record trace overhead.
Do not change selection or launch a browser before approval. If the trace
confirms that a normal-gate candidate consumes the exception, the smallest
candidate correction is to consume the exception only when actually used;
verify edge cases and retain the exact gate and hard-room check. This is a
hypothesis, not an implemented or qualified correction.

## P3 | Information availability and preparation

| Boundary | Available information and limits |
|---|---|
| Encounter initialization | Scene, initial actors and authoritative initiative/opening batch after engine initialization. Before initialization, later actions and results are unknown. |
| Player command selection | Offered actions and targets are read-only options. A selected target/move can suggest conditional presentation requirements; it is not a committed outcome. |
| Accepted submission | The engine executes the action and automatic progression to the next input boundary. The returned ordered batch contains authoritative results for that interval. |
| Automatic enemy actions | Python selects moves and resolves effects using its RNG and current state. Death, status, target and affordability can change the sequence. Beyond the returned batch the next action is not authoritative. |
| Browser playback | [battle.mjs](../../../root/web/play/woodland/battle.mjs#L435) validates the batch then calls `scene.play` in order. [Delivery](../../../root/web/play/woodland/presentation_delivery.mjs#L360) constructs each plan at its own opening, using the current roster snapshot. Reconciliation follows the batch. |
| Native playback | [game_main.cpp](../../../root/native/presentation/game_main.cpp#L1202) passes the resolved event batch to `begin_proof`; [portable_scene.cpp](../../../root/native/presentation/portable_scene.cpp#L101) exposes clip uses. The native host already receives batch information. |
| Completion / next dispatch | Presentation cues and completion do not select gameplay. The next unsubmitted action remains conditional or unknown; never advance the engine or consume RNG to prefetch. |

[Battle advancement](../../../root/src/app/combat/battle.py#L423) and
[enemy move selection](../../../root/src/app/combat/battle.py#L48) remain
authoritative. The [shared evaluator](../../../root/presentation/src/evaluator.cpp#L234)
derives plans from supplied results; it does not decide combat. Its
[clip-use projection](../../../root/presentation/src/evaluator.cpp#L445) is
conservative, not proof that every listed clip is continuously visible.

**Classification:** current means the active plan's visible/required set;
established future means a later result already present in a validated batch;
common prerequisite means a resource shared by all applicable alternatives
under explicitly stated conditions; conditional means only some alternatives
require it; unknown means no authoritative result yet. Scene layers and actor
idle are conservative plan dependencies, not unconditional future visibility.
For a living actor with a distinct target, a valid nonzero route and authored
approach/retreat, the evaluator uses approach for melee. Goblin and Warrior
have melee-only authored attack options, so approach is common *if* they
actually take such an attack. Stun, death, skipped turns and encounter end
invalidate that premise. Lord also has a non-melee option; its approach is
conditional. A selected Branoc melee intent is similarly conditional until
execution. Do not equate a possible animation with a guaranteed next turn.

### Four opening waits

The trace has one accepted target input, then four damage plans. Source order
supports the inference that these results were already in the returned batch
before plan 6, but the trace has no batch-arrival timestamp. The first plan
became known at +30.3 ms; later plans were only constructed at their individual
openings. All times and sizes below are from the retained trace.

| Clip | Plan known | Opening hold | Prior eviction | Base / temporary bytes | Assessment |
|---|---:|---:|---:|---:|---|
| Branoc approach | +30.3 ms | 87.5 ms | none | 26,856,927 / 16,489,406 | Not resident at first plan. The resolved result could support earlier preparation only after the batch arrives; pre-input preparation is conditional. |
| Lord approach | +3,125.5 ms | 183.6 ms | +1,673.9 ms | 56,094,227 / 35,052,582 | Resident at first plan; a known later result could inform a bounded lease before eviction. No safe capacity guarantee. |
| Goblin approach | +7,574.8 ms | 93.9 ms | +3,840.4 ms | 28,362,392 / 17,337,648 | Same established-batch opportunity; retaining it competes with other admissions. |
| Warrior approach | +10,124.5 ms | 91.8 ms | +5,523.6 ms | 34,571,656 / 21,498,640 | Same opportunity; its retention has a particularly high frozen-trace peak. |

There were no recorded worker or memory waits on these requests. Fetch /
verify / decode respectively took 29.6/7.5/46.8 ms, 53.9/24.2/99.7 ms,
35.5/9.2/45.7 ms and 34.4/9.8/44.8 ms. These are elapsed stages, not additive
proof of CPU cost. The three cached approaches together charge 145,885,202
base bytes; their loading temporaries total 90,378,276 bytes if all overlap.
The queue limits concurrency, so this is a bound, not a measured simultaneous
allocation.

### Retention implications

All ten recorded reloads had no known future first use in the then-current
plan at eviction. At those boundaries the recorded later plan was not yet
constructed. The three approach clips above are candidates for knowledge from
the already returned batch; the other reloads require their own identity and
deadline checks, not an assumption that all can be pinned.

| Reloaded clip | Eviction -> reload (ms) | Prior / later plan | Opening hold |
|---|---:|---:|---:|
| Lord retreat | 116.9 -> 5,523.5 | 3 / 7 | no |
| Lord approach | 1,673.9 -> 3,125.5 | 3 / 7 | yes |
| Goblin retreat | 3,125.9 -> 8,873.3 | 4 / 8 | no |
| Goblin approach | 3,840.4 -> 7,574.9 | 4 / 8 | yes |
| Goblin slash | 3,840.7 -> 7,575.0 | 4 / 8 | no |
| Slash effect | 3,840.7 -> 7,575.0 | 4 / 8 | no |
| Warrior shieldbreaker trail | 3,840.8 -> 11,606.7 | 5 / 9 | no |
| Warrior retreat | 4,673.5 -> 12,222.9 | 5 / 9 | no |
| Warrior approach | 5,523.6 -> 10,124.5 | 5 / 9 | yes |
| Warrior shieldbreaker | 5,524.1 -> 10,224.2 | 5 / 9 | no |

The offline sensitivity calculation retains each named original approach
until its recorded reload, removes that reload and leaves all other recorded
charges and evictions fixed. Peak logical MiB:

| Retained | Peak |
|---|---:|
| Lord | 518.68 |
| Goblin | 518.47 |
| Warrior | 538.14 |
| Lord + Goblin | 518.68 |
| Lord + Warrior | 538.14 |
| Goblin + Warrior | 540.90 |
| All three | 540.90 |

These are frozen-trace counterfactuals, not feasible schedules or measured
savings. Even one retained sheet can exceed the cap in this model. Different
evictions or timings could change the result; the model does not simulate
those decisions. Do not pin all sheets or use hindsight as a live policy.

### Proposed bounded preparation contract

After an accepted result batch, derive read-only per-event clip identities and
relative first-use deadlines using the same scene, roster snapshot and shared
evaluator that current playback uses. Associate them with the batch/event
identity; release the metadata and any bounded leases on cancellation,
reconciliation or completion. Do not treat a relative deadline as an absolute
one until playback timing is established. Keep resource admission and
eviction in the delivery owner, with current visible resources mandatory and
the existing cap enforced. A later result can justify a future-use hint, not
an unconditional reservation. Measure planning cost, memory and first-pose
latency before adopting it. Native already receives a batch; no native
implementation or qualification is proposed here.

## Ranked next steps

1. Review the bounded P2 instrumentation proposal. Obtain approval before
   another isolated browser action. Its purpose is to distinguish the actual
   gate consumer from other causes, not to requalify a known failure.
2. Review batch-derived preparation hints for P3. First verify exact plan
   equivalence and cancellation ownership offline, then evaluate one approved
   isolated workload if needed. Do not pre-execute gameplay or preload every
   possible action.
3. Keep P1 accounting and current retention policy unchanged until a
   resource-correlated measurement or a demonstrated feasible schedule
   justifies a narrower obligation. Defer P4 policy work until P1-P3 review.

No scheduler, allowance, asset, native, gameplay or production-default changes
were made. No additional browser or native runs, campaign batches, or broad
qualification were performed. Issues #60 and #62 remain open. Stop for
independent review; Phase B and P4 are not authorized.
