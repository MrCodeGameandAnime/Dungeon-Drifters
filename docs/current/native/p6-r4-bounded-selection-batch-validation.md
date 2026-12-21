# P6 R4 | Bounded Selection and Batch Projection

## Disposition

**REVISE.** One isolated diagnostic action and offline projection checks are
complete. The selector mechanism is observed; the original over-threshold hold
did not reproduce. Neither a scheduling correction nor runtime batch preparation
is implemented or qualified. Phase B and production adoption remain unauthorized.
P1 accounting and P4 retention/eviction are unchanged. `native`, production
defaults, #60 and #62 remain untouched.

Baseline: `70dc2bab810af13fde40aa2f247e687d1beba61a` on
`native-experiments`. The [prior architectural diagnostic](p6-r4-architectural-diagnostics.md)
and [resource lifetime audit](p6-r4-resource-lifetime-audit.md) remain historical
evidence, not fresh qualification.

## Evidence and reproduction

| Artifact | SHA-256 |
|---|---|
| [Raw bounded trace](p6-r4-evidence/selection-diagnostic-trace.json.gz) | `bd59c13950ef9bd48356648b2f43feb83520b20e5fe31b64cbeed30c708d4e42` |
| [Selection reconstruction](p6-r4-evidence/selection-diagnostic-analysis.json) | `6f98e833b6decd939014224f80598578ce87bc14e463230d38b5132a2f0e922d` |
| [Batch projection validation](p6-r4-evidence/batch-projection-validation.json) | `55aac26b32132608563341fa9d627d212d38126c7f18f16515a4f5fa3b3010b5` |

The trace includes source and proof hashes. The offline selection script checks
both, and the batch script verifies the proof manifest, overlay and recorded
trace identity. The proof and encoded asset overlay are generated build artifacts,
not new canonical assets. Proof `present.wasm` SHA-256:
`badbf7ccffadb71a3d9a956b06a4474260ba2fea951d3265be97e9160f913925`;
encoded overlay SHA-256:
`2c5d48aa21c21e3a7c899a3effe36c204833ae0f59424f07efd7ce49419d2ded`.

From the repository root, with the matching R4 proof and overlay available:

```powershell
node --test root/tests_graphics/r4_selection_diagnostics.test.mjs root/tests_graphics/r4_delivery.test.mjs root/tests_graphics/r3_deadline_schedule.test.mjs
$proof = 'root/native/out/r4-dev/.pytest-tmp-r4-site-v7/presentation-proof'
$assets = 'root/native/out/r4-dev/r4-encoded-bundle/assets.browser.json'
$trace = 'docs/current/native/p6-r4-evidence/selection-diagnostic-trace.json.gz'
node root/tests_graphics/r4_selection_analysis.mjs $trace $proof $assets
node root/tests_graphics/r4_batch_projection.mjs $proof $assets $trace
```

The focused tests passed 17/17. The two offline commands emit JSON to stdout;
an optional final output path writes the corresponding artifact. They do not
launch a browser or native host. The browser command below documents the **one
already executed** diagnostic; do not repeat it without new authorization:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\Users\User\AppData\Local\Packages\OpenAI.Codex_2p2nqsd0c76g0\LocalCache\Local\ms-playwright'
$env:DD_TEST_PYTHON = 'C:\Users\User\AppData\Local\Python\bin\python.exe'
node root/tests_graphics/r4_browser_residency.mjs root/native/out/r4-dev/.pytest-tmp-r4-site-v7 docs/current/native/p6-r4-evidence/selection-diagnostic-trace.json.gz --bundle=root/native/out/r4-dev/r4-encoded-bundle --selection-diagnosis
```

## P1 | Accounting unchanged

The browser has no portable ownership boundary equivalent to the native surface
transition. Encoded, decoded RGBA, upload allowance, temporary fetch/decode,
retained-frame and per-resource charges remain in place. At this scene's
logical high water, 534,048,661 bytes (509.32 MiB), the snapshot contained:

| Charge | Bytes |
|---|---:|
| Encoded | 37,754,479 |
| Decoded estimate | 229,965,440 |
| Upload allowance | 229,965,440 |
| Resident overhead | 1,310,720 |
| Temporary fetch and overhead | 9,362,470 |
| Temporary decode | 25,690,112 |

There were 20 resource rows, zero retained-frame bytes and zero unmapped bytes
at that high water. The opening hold had 350,650,884 charged bytes and the
Plan 4 playback hold had 442,586,133, including 8,419,838 temporary bytes.
Both snapshots reconcile with zero unmapped bytes. Full per-resource rows,
including visible, incoming, outgoing, speculative and reclaimable flags, are
in the raw trace; the analysis aggregates them without treating overlapping
flags as disjoint. These are logical estimates, not physical browser, GPU,
process, JS heap or Wasm measurements. No physical-memory experiment ran.

## P2 | Selection diagnosis

[Selection tracing](../../../root/web/play/woodland/presentation_client.mjs)
is opt-in through `r4trace=1&r4resources=1&r4select=1`. The
[selector observer](../../../root/web/play/woodland/presentation_delivery.mjs)
is limited to Plan 4 playback through 1,300 ms. It records primitive snapshots,
not images, queue entries or leases. Existing preview calls are observed in
place; no extra live `preparationRoom` calls are made. Candidate order, mandatory
visible selection, strict soft comparison and marker behavior are unchanged.
Limits are 192 invocations, 16,384 candidates and queue rows each, 512 entries
per invocation, and eight priority records per queue entry. The existing resource
trace is capped at 250,000 events; the presentation ring at 16,384.

The [focused tests](../../../root/tests_graphics/r4_selection_diagnostics.test.mjs)
compare a frozen selector to unobserved and observed selection for 1,200
deterministic cases, including preview calls and order. Separate cases cover
normal consumption, successful and failed preview, bounded output and detached
snapshots. The existing delivery and deadline tests also passed. No cancellation
or disposal ownership was added to the observer.

Visible candidates are mandatory, not evaluated for the imminent exception;
their trace `near` value is false and their soft-gate result is null. Queue
priority changes, leases, admission, fetch, verification, decode and hold events
are recorded in the resource trace. The long-task observer only reports tasks
at or above the browser's long-task threshold.

The single seeded Goblin Lord action used a 512 MiB hard budget, an absolute
193,273,528.32-byte soft gate (184.32 MiB), 750 ms lookahead, deadline policy,
canonical assets, seed 431 and a 1280 x 720 viewport. The hold limit remains
33.4 ms. The browser was 153.0.8010.12, not the previous trace's
160.0.4443.27. The local proof/encoded overlay matched the recorded identities;
this browser difference limits direct performance comparison.

One intent was accepted once; no page errors, resource omissions or dropped
presentation events were recorded. The trace contains 65,097 resource events,
79 selector invocations, 948 candidate rows and 1,120 queue rows, with zero
selection omissions. Selector plus capture time totaled 3.5 ms; this includes
ordinary selector work and is not an isolated overhead estimate. Browser clock
precision, tracing and asynchronous scheduling may affect the measurement. There
was no uninstrumented control. No further browser run was performed.

### Observed sequence

Times are milliseconds relative to the target input, not wall-clock times.

| Event | This run |
|---|---:|
| Plan 4 known / playback origin | -7,590.0 / -7,476.3 |
| Hit first eligible / first observed eligible invocation | -7,026.3 / -7,023.9 |
| Hit selected / request | -6,307.2 / -6,307.0 |
| First-use deadline / actual hold start | -6,276.3 / -6,272.4 |
| Fetch start to end | -6,306.9 to -6,283.2 |
| Verification end / decode start / ready | -6,278.5 / -6,276.7 / -6,243.9 |
| Hold end / duration | -6,243.5 / 28.9 |

The prior 47.9 ms failure did **not** reproduce: 28.9 ms is below 33.4 ms,
not evidence of repeatable qualification. The selected request was admitted
without a queue wait. Fetch took about 23.7 ms, verification after fetch about
4.7 ms and decode about 32.8 ms. No long task over 50 ms was captured in the
interval; the largest sampled frame gap was 16.8 ms. These are elapsed software
timestamps, not CPU or GPU profiles.

The ordered walk consumed the marker on a normal-gate Goblin slash 25 times and
its slash effect 18 times while hit was imminent and soft-skipped. Hit first
crossed the gate on invocation 70, with 31 ms lead, and also bypassed on 71.
Earlier invocations had no imminent hit yet. The full per-invocation order,
visible set, queue state, deadlines, candidate reasons and actual previews are
in the raw trace; the analysis verifies the observed selector decisions against
those snapshots. At the 43 skipped imminent invocations, reconstructed worker
availability showed zero active loads. This is derived from admission/settlement
events, not a separately sampled worker counter.

**Established:** normal-gate candidates repeatedly consumed the marker and
prevented hit's exception in this run. Independent frozen-snapshot previews
would have fit on all 43 such invocations, adding hit without removing another
selected resource in those snapshots. At the first, the preview used 420,633,880
charged, 234,427,989 reclaimable and 21,952,253 additional bytes, for
208,158,144 projected bytes against 536,870,912. No immediate reclamation was
required to fit the hard limit. The 748 ms lead could plausibly cover the
observed processing time. This is **not** a simulated live schedule: altered
leases, evictions, requests and later contention could change the result. It
does not establish the precise cause of the prior 47.9 ms hold. Processing
variance and invocation timing remain alternatives.

### Conditional correction, not implemented

Only consume the opportunity when a candidate actually needs the soft-gate
exception. A normal-gate candidate should not consume it. A candidate that
requests an exception and passes the hard-room preview consumes it. Prefer also
consuming the opportunity on a **failed** preview for this invocation: otherwise
later candidates can repeatedly preview and jump ahead of an earlier deadline,
with more work, potential priority inversion or starvation. Retry normally on
the next invocation. Preserve mandatory visible resources, the exact soft gate,
hard-room checks and queue ownership. A future authorized test should cover all
three branches, competing deadlines and real resource lifetimes, then measure
only the affected workload before any broad qualification.

## P3 | Offline batch projection

[Battle playback](../../../root/web/play/woodland/battle.mjs#L435) validates an
accepted ordered batch before calling `scene.play` for each event. The Python
engine has already resolved this interval; no unsubmitted action is predicted.
[Delivery](../../../root/web/play/woodland/presentation_delivery.mjs#L395) creates
each plan at playback using scene ID, the current actor roster and the event.
The roster's alive flags change on reconciliation, after the batch. The same
scene, bundle, actor layout, instance IDs, visibility/alive values and exact
event payload are required for an early projection. Plan sampling and playback
can update presentation output, but do not update that roster before reconcile.
Scene replacement, fallback, clear, abort and reconciliation invalidate the
snapshot; do not project across those boundaries. A future scene that changes
roster or inputs between events must use its sequential state or an explicitly
validated read-only state projection instead.

The [offline validator](../../../root/tests_graphics/r4_batch_projection.mjs)
loads the exact shipped Wasm evaluator under Node, not a native game host.
It prepares each input early, then constructs and advances the same plans in
sequence from the fixed roster, comparing input hashes, durations, clip IDs,
resource digests and relative first-use times. It also cancels a temporary plan
and checks the projection again. Three two-event reference fixtures pass, as do
all four events of the captured accepted Goblin Lord batch. Captured resource
digests and first-use times also match the actual browser's sequential trace
for all four. No gameplay is executed; no resource queue, lease, image or
presentation owner is acquired by the offline projection. Temporary Wasm plans
are released. This does not qualify runtime memory, latency or scheduling.

### Timing and opening opportunities

First-use values are event-relative. An absolute deadline is valid only after
the actual playback origin and pause accounting are known. Opening waits delay
that origin; active holds, visibility pauses and reduced-motion behavior can
shift it again. Do not manufacture fixed batch-wide deadlines. The trace did
not timestamp batch arrival: input precedes receipt and the first plan starts at
+30.8 ms, but the exact lead and residency at receipt are unknown. At that
first-plan boundary, the three enemy approach sheets were ready; Branoc's was
absent. Each enemy sheet had been released by its own plan boundary.

| Approach | Prior wait | New observed wait | State at first plan / own plan |
|---|---:|---:|---|
| Branoc | 87.5 ms | 92.6 ms | absent / absent |
| Goblin Lord | 183.6 ms | 226.3 ms | ready / closed |
| Goblin | 93.9 ms | 91.7 ms | ready / closed |
| Goblin Warrior | 91.8 ms | 113.1 ms | ready / closed |

The four requirements are derivable from the accepted batch in this fixed-roster
case, each with relative first use zero. Earlier preparation or retention could
be considered after receipt, not before authoritative results exist. A ready
sheet at first plan does not prove it was ready at receipt or could safely stay
resident. Opening waits do not conflict with current presentation requirements;
mandatory visible resources must still be ready before painting.

### Bounded contract and memory limits

An appropriate future contract is metadata-first: accepted batch and event IDs,
scene/roster dependency snapshot, clip and resource digest, event-relative first
use, duration and logical resident/temporary costs. Keep metadata transient and
bounded to the accepted batch (the diagnostic capture limit is 256 events); reject duplicate
or invalid batches at the existing playback boundary. The delivery owner, not
the projection, decides admission, leases, eviction and hard-budget enforcement.
No unconditional pinning. Preparation hints are not promises of residency.

Invalidate on cancellation, interruption, terminal presentation completion,
scene disposal, fallback, reconciliation or session replacement. Do not reuse
metadata for a different battle or roster. Any future lease needs an explicit
delivery owner and release on every exit. Preserve the final frame until the
existing reconciliation/clear behavior releases it; do not change settlement.

The prior frozen-trace retention estimates ranged from 518.47 to 540.90 MiB
for the tested enemy combinations versus a 512 MiB budget (509.31 MiB
baseline). They hold other decisions fixed and are not feasible schedules.
Earlier knowledge can inform a later bounded decision, but cannot justify pinning
all future sheets. A future authorized runtime trial must compare early and
sequential metadata across roster/death changes, cancellation, fallback,
reconciliation and duplicate batches; measure actual admission, headroom,
opening and active holds, playback correctness, and disposal at unchanged
limits. No runtime preparation, retention policy or scheduler change was made.

## Remaining uncertainty

One action cannot establish repeatability, the cause of the earlier failed run,
physical memory use or a viable future schedule. The offline equality is limited
to the tested fixed-roster inputs and captured proof. The conditional selector
change and metadata contract require separate authorization and runtime evidence.
No native qualification or broader browser batch was run.
