# G2.0 Woodland Road presentation contract proposal

> Historical pre-O0–O9 material. See the [current graphics reconciliation](operations-reconciliation.md) for operative contracts and remaining G2 decisions.

**Proposed for independent review and owner approval · December 5, 2026**

G1 closes with its accepted isolated mock foundation. G2.0 defines the smallest contract for authoritative Woodland Road. Python owns offers, legality, resource use, resolved actions, turn progression, and durable results. The browser owns tentative selection, visual event playback, focus, and asset mapping. The target modes, save format, and existing consumers retain their current semantics. See the [dependency register](g2-readiness.md) for the G0 and G1 findings.

## Qualified baseline

Verified remote `refs/heads/dungeon` at `695609f45e09b1a741606581330a05186f5601c0`. Both hosted runs completed successfully at this exact SHA. Reconfirm the approved revision and affected qualification before any future implementation or synchronization. This proposal does not advance either branch.

- [Tests run 47410808709](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47410808709)
- [Rolling engine export run 47410808599](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47410808599)

## Engine X design review

Engine X independently confirmed the baseline and concurred with a pure offer, one atomic Python commit, separate complete playback batches, and Python settlement before visual playback. Engine X identified the existing presenter affordability and target preview policy, the bounded log, and transient battle state as the reuse and ownership boundaries. The exact wire schema, expiration and save-failure behavior below remain proposals for approval.

## Recommended approach

Use a read-only offer plus one Python-owned commit entry point for the approved target-first path. Share affordability and target-preview policy from the battle presenter and input checks from the battle interaction layer. Resolve through the current action path. Attach the complete playback batch to the command receipt before releasing the final battle view to the browser. Leave the existing staged interface in place for current callers.

A browser adapter that submits each existing selection as the player navigates would reduce engine changes, but it would make a visual Back action depend on mutable Python phase, and could resolve immediate actions before the player confirms. An engine-side implementation may reuse staged handlers internally only after the full selection is validated and only when it proves no partial navigation or outcome can escape. Retain native staged inventory inspection, combinations and confirmations where offered. Do not promote each intermediate stage into an executable offer.

## Proposed interface

Names are illustrative. Negotiate the wire version, exact enum names and portable field layout at approval. Use small renderer-neutral primitives and existing projection conventions.

| Surface | Proposed minimum |
| --- | --- |
| `battle_context` projection | Battle instance ID, monotonically increasing revision, active combatant ID, optional upcoming IDs in current authoritative order, stable scene and combatant content keys, and an effect snapshot. Reuse the existing HP/MP, Super and Momentum projections. |
| `read_battle_offer(intent, target_ref?)` | Return the current battle, revision, actor, target choices or phase-specific action choices, an opaque option reference bound to that context, and stable disabled/affordability reasons. Read an initialized live battle. On no active battle, return an unavailable context without invoking lazy encounter start. Offer reads, cancel, hover and inspection must not consume RNG, change phases, spend resources, advance turns, or save. Separate immediate or self options and use any already-offered item target. |
| `commit_battle_offer(battle_id, revision, actor_id, option_ref, request_id)` | Revalidate the session, actor, context, option, target and resources before mutation. Accept one final offer, or return a typed rejection and current projection. A stale or rejected commit does not resolve an action. Keep the same request ID for retry of an uncertain response. Repeated identical IDs replay the receipt in the same live session. A reused ID with a different payload or an expired ID rejects without applying input. |
| `battle_receipt` | Return the request ID, accepted or rejected outcome, pre/post revision, action IDs, the complete ordered batch, final battle projection where applicable, and durable transition status through the existing runtime boundary. Queries and ordinary refresh do not replay batches. |
| Persistent effect view | Per combatant, stable effect identity, kind, and source where meaningful, with a typed count or remaining duration only when the engine supplies it. Treat the authoritative snapshot as a full replacement for that battle revision. Omit unavailable actor resources. |

**Identity and ordering.** Scope actor instance IDs to their battle. Keep move, scene and actor content keys independent of display labels and instance IDs. Reuse authored IDs where present, map current move selection keys in Python, and qualify content-key stability for Woodland Road. Assign a stable turn ID alongside the active actor. Group each resolved move or turn effect under a stable action ID. Assign monotonic event order within the battle and include actor and affected target IDs, outcome kind, resource delta or authoritative value when supplied, and explicit grouping where the resolver supplies it. A single command may yield several actions including enemy turns, upkeep, item effects, suppression, hazards and completion. Initial automatic actions need an attach-time batch or explicit settled initial view agreed at the contract gate. The bounded display log remains suitable for text history. Collect the complete command batch independently of that history and qualify a response larger than the log cap. Timing and clip metadata stay with graphics.

**Existing targeting.** Current authored move types are `ENEMY` and `SELF`. Preserve offered self/defense actions, no additional selection for automatic targets, and existing friendly healing through the engine's item flow. Present grouped outcomes only when the engine supplies them. Do not add arbitrary friendly/group move selection, reorder enemy decisions, or treat the G1 mock target choices as engine capabilities. Separate Super activation follows `activation_offered`, including a full meter that is unavailable. Preserve `MomentumView.enabled` independently of meter position and faction.

**Lifecycle and durability.** Serialize commit requests inside the runtime, and deduplicate a retry before applying revision checks. Advance the revision whenever a legacy or graphical command changes offer-relevant state. Invalidate the context when the battle or runtime is replaced. Keep receipts bounded per live runtime, including a terminal receipt across the battle-to-route transition. Propose a runtime epoch and monotonic request sequence with an applied-attempt high-water mark. Keep recent receipts by sequence and reject already-seen IDs outside retention, so expiry cannot turn a retry into a new mutation. Terminal retries remain addressable until that bounded retention expires. Track whether a mutation passed the applying boundary and whether the durable save succeeded. A save failure must not permit a second combat resolution. Use existing storage recovery and return a clear uncertain/failed durability state where applicable. This scope guarantees single application and settlement within the live runtime and verifies persisted progress through the existing reload behavior. It adds no persisted combat, receipt ledger, or cross-crash exactly-once delivery guarantee. The browser plays each batch once, reconciles from the post-revision snapshot after skip/interruption, and may hold the final battle view while `OverworldSession` and `BrowserRuntime` own route and save settlement. On normal success the final response is returned only after Python settlement and save. Poll, duplicate delivery, animation completion, Back, and reload never submit gameplay on their own.

## Minimum change set and ownership

| Owner | Proposed work after authorization |
| --- | --- |
| Engine X on `dungeon` | Extract or reuse read-only action, move, item, and target policy. Add one complete-selection command envelope and synchronous runtime receipt handling. Project existing turn sequence state, stable IDs, authored content keys and typed status state. Publish a per-dispatch collection of already-resolved outcomes outside the bounded log and keep current completion, save and projection behavior available to legacy callers. |
| Graphics on `graphics` | Consume the proposal after qualifying the exact engine change. Bind selection to engine offers, submit once, handle rejected or stale responses and restore focus. Map authored keys to existing canonical assets. Queue and deduplicate resolved playback, reconcile snapshots and release on scene exit. Keep the G1 mock lab isolated and retain normal shell and terminal support. |
| Joint approval | Agree schemas and examples for first attach, no-target, item target, denied, multi-outcome and completion. Resolve content-key ownership and completeness, batch and receipt bounds, terminal receipt retention, and save-failure recovery before implementation. Scope stays in Woodland Road. |

## Proposed qualification and entry criteria

1. Approve expected payloads, engine/graphics file ownership and candidate baseline. Demonstrate that offer reads and local cancel leave RNG, battle phase, HP, MP, items, statuses, initiative and persisted progress unchanged.
2. Verify self, defense, enemy, and engine-offered friendly item selection, no selection for automatic targets, and actual authored multi-outcome results. Verify repeated enemy archetypes, availability and affordability, invalid target, defeated target, stale revision, two competing requests, identical retry, and altered request ID reuse. Confirm each accepted command resolves once.
3. Compare a complete ordered response to authoritative combat results, including automatic actions, suppression/upkeep, status application/removal, current initiative, resource deltas, final defeat/victory and more events than fit in the display log. Check disabled and neutral Momentum separately and Super as a distinct accepted activation.
4. Run real BrowserRuntime target-first and existing browser/terminal phase flows. Verify skip/interruption, repeated payloads and refresh, missing asset recovery, single route/save settlement, simulated response loss and storage failure, plus reload from existing durable checkpoint. Measure full-application readiness, animation cadence, and memory with Python active when instruments are available. Keep G1 physical hardware limitations visible.
5. Run authored content, generated catalog and dataclass manifests, Python/terminal/save and browser suites, browser build and locked Playwright smoke. Run Engine X's applicable portable export and pinned MicroPython semantic/memory probes for shared-path changes. Scope profile PostgreSQL/migration checks with Engine X if touched and retain exact-SHA hosted evidence. Owner reviews the results before any expansion.

## Source anchors at the confirmed baseline

- [Battle presenter target and offer projection](../../../root/src/app/presentation/battle_presenter.py) and [current phase eligibility policy](../../../root/src/app/combat/battle_interaction.py).
- [Battle turn order](../../../root/src/app/combat/battle_turn_sequence.py), [battle projections](../../../root/src/app/presentation/battle_models.py), [typed outcomes](../../../root/src/app/combat/result.py), and [bounded display history](../../../root/src/app/presentation/battle_session.py).
- [Overworld session settlement](../../../root/src/app/game/overworld_session.py), [browser bridge](../../../root/web/python/dd_bridge.py), and [browser command decoder](../../../root/src/app/browser/commands.py).

**Planning exit.** Deliver this proposal for independent review. Engine X and the owner approve the shared surface before authorizing implementation.
