# P6 R4 observer and pipeline checkpoint

## Disposition

The first-imminent correction remains provisionally accepted. The original
observer action remains inconclusive. One newly authorized isolated action
passed the lifecycle-aware observer checks under the 512 MiB diagnostic
override. The independent pipeline and P3 adapter are not production-qualified.
Production defaults, budgets, the native branch, canonical artwork and
gameplay are unchanged.

## Observer assertion audit

The comparison is between `866fc2ad` and `ec0b40b` in
`root/tests_graphics/r4_browser_residency.mjs` and
`root/tests_graphics/r4_selection_ownership.test.mjs`. The replacement checks
are in the same files. Counts alone do not establish preservation.

| Original check or behavior | Replacement and disposition |
| --- | --- |
| Readiness waits for tracked queues to be idle | Waits for each available queue to be idle; missing handles no longer count as idle evidence. Stronger, intentional correction. |
| `errors.length === 0` and `tracked === 1` in the original positive fixture | Errors still fail the verdict; the two-queue workload now requires exactly its two IDs. Stronger workload-specific contract, not a one-queue invariant. |
| Ready bytes equal resident bytes | Exact projected identities, states, sizes, lease multiplicities and trace-derived cache are compared; bytes include frame reservations. Stronger accounting, with an intentional correction for charged frames. |
| Empty stale-key list, based on DOM visibility and a lease heuristic | Evaluator-painted requirements remain independent of the queue; visible resources require two priority-zero leases, other retained entries must be unleased. DOM agreement, no unfinished work and budget checks remain. Stronger than the heuristic. |
| Direct queue `active`, `queued` and peak reporting | All expected entries must be ready, active work zero, bytes and peak within budget. Equivalent or stronger; a closed reachable queue must also be empty. |
| Disposal wait and clean closed/zero-byte record | Exact expected IDs, unique records, closed state, zero entries/bytes/work and queue-scene identity are required. Stronger; eventual cleanup alone cannot establish earlier retirement. |
| Collected handle reported as collected | Missing or collected is inconclusive unless collection has directly recorded, ordered retirement evidence. Intentional correction: garbage collection alone proves neither success nor failure. |
| A throwing dereference records an error without hiding disposal | Exception test still checks the error and disposal, and now requires a non-passing observer verdict. Equivalent or stronger. |
| Original two offline tests: ready bytes, no stale entries, clean disposal; exception reporting | Replaced by exact inventory, accounting, lifecycle, disposal and exception cases. Negative fixtures cover missing/extra keys, states, priorities, active work, budget, duplicate/missing/foreign disposal IDs and incomplete traces. |
| Trace eviction and reservation checks added at `ec0b40b` | Retained, including invalid eviction and over-budget reservation negative tests. Observer errors and runtime invariant failures remain separate. |

The test-only hooks now bind queues to scene IDs with weak maps, record disposal
begin/completion on the browser monotonic clock, and snapshot the ready time.
Disposal callbacks use weak handles; collection before an observed clean
disposal remains inconclusive. The live queue must still be observed directly.
No scheduling or ownership policy is changed by these hooks.

## Retained trace

`p6-r4-evidence/observer-verification-trace.json.gz` retains SHA-256
`90f2476215a3c007857b14ebb46e58c6eb7284b14a701b7d126b663ec1687a51`.
Scene-create IDs 5 and 293 occur at 8889.8 and 9759.0 ms. Scene 5 has four
requests and ends with four drops; its final reservation release reaches zero
at 10193.7 ms. The later scene has the continuing playback events. The final
ready checkpoint is 36220.1 ms; queue 1 is directly observed with 18 entries,
477588569 charged bytes, no active work, and seven visible identities. Both
recorded disposals are clean.

The source associates a delivery scene with its queue and disposes that queue
when the scene is destroyed. The trace is consistent with queue 0 belonging to
the first scene and queue 1 to the later scene, with overlap during replacement.
It does **not** record a queue-to-scene binding or disposal begin/completion
timestamps. The trace therefore cannot prove that association or disposal
ordering at the ready checkpoint. Its recorded harness hash also differs from
the checked-in harness. No retrospective pass is assigned.

The one newly authorized isolated Goblin Lord action is recorded in
`p6-r4-evidence/observer-lifecycle-verification-trace.json.gz`, SHA-256
`f196126eba6501f3f9590e0fe719ab3c0c67c888c2a6e64fdbe3ee23f5416c57`.
The run used Chromium 153.0.8010.12, seed 431, 1280x720, a 512 MiB
test-only hard limit and the unchanged 256 MiB-derived soft gate. It accepted
one input, recorded 69,540 resource events with none omitted, and had no
observer failures, runtime failures or fallbacks. Source hashes in the trace
match the working tree; its base is `ec0b40b2a1f7733c40e1acf24a0bb4a59a926965`.

Queue 0 was bound to scene 6 and disposed cleanly at 8969.8 ms, before the
45167.3 ms ready snapshot. Queue 1 was bound to scene 271 and directly
observed with 18 entries, seven visible identities, zero active work and
477588569 charged bytes. Both disposal records were clean. The old trace
remains inconclusive. This single diagnostic pass does not qualify the
256 MiB production budget or establish playback performance stability.
No retry or expanded matrix was run.

## Independent pipeline

Browser modules live in `root/web/play/resources/`; native backend sources
live in `root/native/resources/`. They own resource identities, deadlines,
admission, accounting, leases, cancellation, eviction, verified loading and
disposal. The native backend uses SDL and the pinned standalone SHA-256 source;
it does not import game presentation or gameplay. Native `resource_pages`
remains the game asset mapping. Woodland modules retain evaluator-specific
clip translation and compatibility exports. The explicit browser build list
packages both sets.

`root/tests_resource_pipeline/run.mjs` runs synthetic Node contracts without
game content or Pyodide. The standalone CMake project in
`root/native/resources/` builds native policy and delivery tests against SDL3
and a supplied SHA source root. `run.mjs --native <build-directory>` runs its
three CTest cases. The separate CI job runs the synthetic tests and focused
game adapter and observer tests. Game-specific mapping and packaging checks
remain with the game tests.

## P3

The experimental browser path is opt-in with `r4=deadline&r4batch=1`.
It projects already-resolved events with temporary evaluator plans, validates
bounded ordered resource requirements, and releases every plan without
advancing it. Playback independently recreates and compares the current plan.
Only the next event's opening requirements may be staged, with the existing
low priority, hard admission check and soft gate. Until an origin exists,
deadlines remain relative and the queue receives no absolute deadline.
Cancellation, mismatch, clear, reconciliation and disposal invalidate the
batch and release staged leases. Final painted-frame ownership stays with
the existing renderer. The native adapter already projects the resolved
batch through `PortableScene::begin` and supplies clip first-use requirements
to `resource_delivery::Delivery`.

## Focused verification

- `node root/tests_resource_pipeline/run.mjs`: 22 passed.
- `node --test root/tests_graphics/resource_adapter.test.mjs root/tests_graphics/batch_projection.test.mjs root/tests_graphics/r4_selection_ownership.test.mjs root/tests_graphics/r4_selection_diagnostics.test.mjs`: 19 passed.
- Standalone native CMake build and `node root/tests_resource_pipeline/run.mjs --native <build-directory>`: 3/3 passed.
- Native game mapping test passed. The delivery test exited 0 and printed
  `DD_R4|DELIVERY|PASS`; its intentional corrupt-file case requires the
  `Digest mismatch` worker error and asserts that no upload occurred.
- Static browser build passed; `python -m pytest web_tests/test_browser_site_build_contract.py -q -p no:cacheprovider`: 19 passed.
- `r4_batch_projection.mjs` passed against the retained WASM proof, encoded asset metadata and historical trace. This was an offline projection comparison, not a browser action.
- Offline `test_r4_browser.py` and `test_r4_gates.py`: 8 passed.

The isolated observer passed; P3 playback latency, device residency and
integrated qualification remain unqualified. Issues #60 and #62 remain open. No
production adoption or branch promotion is implied.

The subsequent [extraction audit and P3 qualification](p6-r4-extraction-audit.md)
records the first-imminent closure and later findings. The results above remain
the evidence for `b8997583`, not a retrospective production-budget pass.
