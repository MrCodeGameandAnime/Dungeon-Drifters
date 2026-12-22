# P6 R4 extraction and P3 qualification

## Disposition

The first-imminent investigation is **closed at the 512 MiB diagnostic
configuration**. The lifecycle-aware observer passed at `b8997583`; the earlier
inconclusive trace remains inconclusive. Neither trace qualifies the 256 MiB
production budget, playback stability, or campaign-wide readiness. The
[observer record](p6-r4-observer-resolution.md) retains the original evidence.

The independent implementations and P3 are separate from integrated adoption.
Production defaults remain unchanged; #60 and #62 remain open.

## Assertion continuity

Comparison: `ec0b40b2` to `b8997583`, including renamed files, their imports,
fixtures, and CTest entry points. The following are the removed or materially
changed expectations; the remaining assertions in the renamed tests are
unchanged. Equivalent coverage is not counted twice.

| Original contract | Replacement | Classification | Justification / resolution |
|---|---|---|---|
| `r3_deadline_schedule.test.mjs`: evaluator clip identities, speed, foreign samples and maximum horizon | `resource_adapter.test.mjs`: `plan changes, terminal seeks and speed` | Equivalent | Evaluator policy stays in the game adapter, not the generic queue. |
| `r4_delivery.test.mjs`: sub-frame first use at speed and invalid horizon | `resource_adapter.test.mjs`: `first-use scheduling preserves sub-frame evaluator boundaries` | Equivalent | Same assertions, game-specific plan input. |
| `r4_delivery.test.mjs`: selection, budget, cancellation and accounting | `delivery.test.mjs`: same assertions against `selectResourceUses` | Equivalent | Generic implementation is now the owner; adapter export identity is separately tested. |
| `r3_verified_images.test.mjs`: invalid compiled path rejected without fetch | `resource_adapter.test.mjs`: `invalid compiled image mapping cannot fetch` | Equivalent | Mapping belongs to the game adapter; generic verified-image tests retain decode, digest, cancellation and release checks. |
| `r4_delivery_test.cpp`: packed mapping loads; shared physical key differs by device | `r4_pages_test.cpp`: `check_mapping_contract` | Equivalent | Mapping is game-specific; `game_resource_mapping` runs `--mapping-only`. |
| Same test: logical frame offsets and missing frame | `check_mapping_contract` | Equivalent | Same fixture and expected geometry. |
| Same test: invalid rectangle, bundle and representation rejected | `check_mapping_contract` | Equivalent | Same three negative checks. |
| Same test: failed mapping preserves previous mapping | `check_mapping_contract` | Equivalent | Same previous-frame assertion. |
| Native policy tests | `tests_resource_pipeline/native/{deadline_policy,upload_policy}_test.cpp` | Equivalent | Only comments and paths changed. |

The generic delivery test retains shared ownership, cancellation, no stale
upload, worker quiescence, thread ownership, slot bounds, corrupt input and
zero-byte cleanup. Browser queue tests retain admission, hard limits,
deadline ordering, lease multiplicity, cancellation and eviction; image tests
retain digest, size, decode and disposal checks. New tests add preparation
room, shared staged leases, scene reconciliation and disposal. Native mapping
checks remain in the game test because the mapping is not a pipeline contract.

## Dependency and gate boundaries

- `root/web/play/resources/` imports only its own modules. The Woodland
  adapters map evaluator clips and resolved events to resource identities;
  the pipeline does not import gameplay, catalogs, Pyodide, or scene code.
- `root/native/resources/` uses standard C++, SDL and the pinned SHA source.
  `presentation/resource_pages` maps game assets outside this boundary. Native
  worker/upload ownership is platform-specific; the portable contract is
  admission, deadlines, leases, cancellation, accounting and disposal, not
  identical implementations.
- `node root/tests_resource_pipeline/run.mjs` runs independent synthetic tests.
  The standalone CMake project builds native tests with SDL3 and the pinned
  MicroPython source root; `run.mjs --native <build>` runs the CTest cases.
- `tests.yml` keeps the existing Tests, Graphics and Profile Service jobs.
  The separate Resource Pipeline job runs synthetic tests and focused adapters
  once. The native job builds against hash-verified SDL 3.4.22 and the pinned
  MicroPython revision, then runs CTest. A nonzero test/build status fails the
  job. The native game mapping check remains a game CTest, not a generic test.
  These experimental gates are not a change to protected branches.

## SHA-256 provenance

`root/native/resources/sha256.c` is a wrapper, not a new SHA implementation.
It includes the MicroPython v1.29.0 copy of Brad Conte's public-domain
implementation. The source and header differ from the original in naming,
private transform visibility, an include and an unsigned shift cast. The
exact revisions, blob IDs, license text and redistribution notice are in
[THIRD_PARTY_NOTICES.md](../../../root/native/resources/THIRD_PARTY_NOTICES.md).
The source is used for asset integrity, not as a cryptographic protocol.

## P3 contract

The browser adapter projects only the already accepted result batch. Temporary
evaluator plans are disposed without advancing gameplay. The next event's
opening requirements may be staged at low priority; their deadlines remain
relative until playback establishes an origin. Admission and the unchanged
absolute soft gate remain authoritative. Playback independently recreates and
compares the plan. Stage leases are released on advancement, invalidation,
reconciliation, clear, fallback and disposal. The adapter owns the batch;
generic resources never interpret gameplay. Native `PortableScene::begin`
already projects resolved batches into resource requirements.

Offline WASM comparison covers the checked reference fixtures and the retained
Goblin Lord batch against the historical sequential trace. It compares plan
metadata and input immutability, not browser rendering, resource admission,
gameplay execution, or physical memory. The deterministic scene test exercises
actual scene reconciliation and disposal with an in-flight staged lease;
these are offline cancellation results, not live cancellation evidence.

## Offline preflight

The following checks passed before the authorized browser action:

| Group | Result |
|---|---:|
| Independent Node pipeline | 22 passed |
| Adapter, observer, P3 lifecycle and evidence tests | 23 passed |
| Standalone native CTest, prebuilt and fresh pinned-source build | 3/3 each |
| Browser packaging tests | 19 passed |
| R4 evidence-tool tests | 8 passed |
| Offline WASM parity against retained trace | Pass |

The fresh native build used Visual Studio, SDL 3.4.22 and MicroPython
`0fd6c573ea815774668bbb16b8e197c8822368b2`. The existing runtime and observer
evidence is historical; this preflight did not run a browser or qualify a
production budget.

## Single P3 browser action

**REVISE.** The one authorized Goblin Lord action ran with seed 431,
1280 x 720, Chromium 153.0.8010.12, a 512 MiB diagnostic hard budget and the
unchanged 184.32 MiB absolute soft gate. No retry was run. The retained
[trace](p6-r4-evidence/p3-browser-verification-trace.json.gz) has SHA-256
`980EE37D518B12CBD8559101120697FE599C571DAEB3136F0590E38990A7464D`.
Its 13 source hashes match the tested working tree. The trace records the
baseline `b8997583f13d051297fdceec39de02ba54f518e4` plus source hashes and
proof hashes, not a clean commit SHA for the action.

The accepted result batch exactly matched the retained seeded control. Four
events played in order and completed, with no fallback, observer failure,
runtime invariant failure or omitted resource events. Both expected queue
disposals were observed closed with zero entries, active work and bytes. The
current ready inventory had 18 entries, seven visible identities and no active
work. Peak logical reservation was 534,048,661 bytes (509.31 MiB), leaving
2,822,251 bytes at the diagnostic hard limit. These are logical reservations,
not process, GPU or Wasm memory measurements.

The batch was available 34.6 ms after input and projected by 37.5 ms. The
first pose appeared at 138.6 ms; the last completion was at 14,374.8 ms. The
four opening holds were 99.9, 274.1, 122.6 and 101.6 ms. The latter three
resource requests began at 3,142.3, 7,693.3 and 10,275.9 ms respectively;
they were admitted at 3,142.9, 7,693.7 and 10,277.4 ms and prepared at
3,416.3, 7,813.3 and 10,378.2 ms. Times are relative to input. The traced
frame intervals had a 16.7 ms median, 16.9 ms p95 and 33.4 ms maximum;
this single instrumented action is not a statistical performance result.

All three next-event stage attempts for the selected action were declined.
One stage was accepted during the earlier automatic opening batch, before the
selected input; it does not qualify the selected action. The reconstructed
`preparationRoom` values for the selected attempts were 237,281,383,
200,679,514 and 241,793,403 bytes after reclaimable cache, each above the
193,273,528.32-byte soft gate and below the 536,870,912-byte hard limit.
The first two needed no new reservation; the third required 56,070,296 bytes
of additional work. The raw trace does not record the `stage` rejection reason
directly. The inference follows the queue's existing accounting rules and was
cross-checked against all nine hold-end memory snapshots without discrepancies.
Reproduce with `node root/tests_graphics/p3_admission_audit.mjs
docs/current/native/p6-r4-evidence/p3-browser-verification-trace.json.gz`.

Cancellation and scene replacement are covered by deterministic offline tests;
the live action did not cancel. No live cancellation claim is made. No pixel
comparison or production-budget qualification is established by this run.

## P3 admission reconstruction

The source rule is in `root/web/play/resources/batch_preparation.mjs`:
`preparationRoom(needs)` must fit the hard budget and its **total** required
reservation must not exceed `softLimit`. In `deadline_queue.mjs`, required is
`bytes - reclaimable + additional`; only ready, unleased entries outside the
requirements are reclaimable. The ordinary selection gate and its first-imminent
exception are separate. The trace records rejection, not its reason: the soft
rejection below is inferred from the source rule and replayed accounting.

The [per-resource reconstruction](p6-r4-evidence/p3-admission-reconstruction.json)
records costs, states, lease IDs and priorities, prior ownership, subsequent
queue events, opening holds and first-use observations for the three selected
attempts. It replays the trace in event-ID order, including equal timestamps.
Costs are taken from same-scene queue requests and checked for consistency;
the trace does not independently record each stage's requested costs. The
replayed totals match all nine hold-end snapshots. No required state was unknown.
Reproduce without a browser:

```text
node root/tests_graphics/p3_admission_audit.mjs docs/current/native/p6-r4-evidence/p3-browser-verification-trace.json.gz
```

| Stage | Ready leased / unleased / absent | Additional | Required | Proposed exception |
| --- | ---: | ---: | ---: | --- |
| `2:2` | 7 / 1 / 0 | 0 | 237,281,383 | No: unleased cache |
| `2:3` | 6 / 2 / 0 | 0 | 200,679,514 | No: unleased cache |
| `2:4` | 7 / 0 / 1 | 56,070,296 | 241,793,403 | No: new preparation |

All fit 536,870,912 bytes but exceed the 193,273,528.32-byte soft gate.
The first two stages need no new allocation at the boundary, but would newly
protect 56,094,227 and 58,578,293 resident bytes respectively. The third needs
34,571,656 resident plus 21,498,640 transient bytes. The proposed exception
requires the entire stage to be ready and already leased, so it admits none.

### Opening relevance and ownership

- `4ecdb06de09e` was ready and unleased at `2:2`. Its last prior lease release
  was at -7,640.2 ms; it was evicted at 1,693.5 ms, requested at 3,142.3,
  admitted at 3,142.9 and ready at 3,416.3. The opening hold was 274.1 ms.
- `04ac74d60e3f` was ready and unleased at `2:3`. Its last prior release was
  at -5,073.1 ms; it was evicted at 3,957.8, requested at 7,693.3,
  admitted at 7,693.7 and ready at 7,813.3. The hold was 122.6 ms.
  `4db234fc0697` was also unleased but remained resident through the opening.
- `46d7d1729f80` was absent at `2:4` after eviction at 5,624.9 ms. It was
  requested at 10,275.9, admitted at 10,277.4 and ready at 10,378.2; the hold
  was 101.6 ms. The recorded first playback use and all event IDs are in the
  reconstruction. Times are relative to selected input.

No stage would be admitted by the proposed rule, so no actual stage-only
ownership or hold improvement follows. The reconstruction also shows hypothetical
individual stage-only intervals as original leases release; these are not
live observations of a successful stage. Retaining the unleased `4ecdb06de09e`
past its observed eviction could have competed with a priority-1 admission:
the recorded reservation plus that sheet would be 543,870,356 bytes if all
other decisions stayed unchanged, 6,999,444 above the hard limit. For
`04ac74d60e3f` two such recorded admissions would exceed the limit by
6,788,360 and 6,617,945 bytes. Other evictions or changed scheduling could
alter these outcomes; this is not a prediction of an actual failure or latency.

### Disposition

Historical reconstruction: complete for the recorded stages. Admission policy:
unchanged; the proposed whole-stage sharing exception cannot admit either
zero-allocation stage. No runtime correction was implemented. The narrow
alternative for separate review is bounded retention of already-ready but
unleased next-opening cache, with explicit protected-headroom and competing
mandatory-demand checks. It would not address the third stage's new allocation;
no split-stage or new-allocation exemption is authorized.

Offline qualification: 22 independent pipeline tests, 29 adapter, observer,
P3 lifecycle and evidence tests, 8 Python evidence-tool tests, 3/3 native
resource-contract tests and offline WASM projection parity passed. The
reconstruction test checks the generated report against the retained trace.
No additional browser workload was run. P3 remains REVISE; integrated
qualification and production readiness remain unqualified. The next live action
requires separate authorization. Keep #60 and #62 open.

The subsequent bounded offline feasibility review deferred P3 optimization:
the third opening still requires new preparation, and retaining the earlier
cached sheets has no demonstrated safe headroom under competing demand. No
runtime admission rule changed. See the [native-only qualification checkpoint](p6-r4-results.md#p3-deferral-and-native-only-qualification).
