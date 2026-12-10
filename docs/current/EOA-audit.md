# Dungeon Drifters | Engine Operations Architecture

**Project:** Dungeon Drifters / 404 Builds / 404 Engine  
**Audit date:** 2026-12-05  
**Branch:** `dungeon`  
**Pinned revision:** `695609f45e09b1a741606581330a05186f5601c0`  
**Status:** Preliminary independent audit complete within inspected scope; 
**Authorization:** Read-only investigation and planning. No implementation, branch creation, repository edits, integration or release authorized by this document.

## 1. Executive conclusion

The engine already contains substantial separation of gameplay rules, state and domain services. Its principal architectural limitation is the public interaction surface: gameplay operations are frequently accessed through presentation-dependent orchestration, mutable menu selections and interaction phases. In several cases, presentation-generated eligibility participates in authoritative validation. View retrieval can also initialize or advance combat and conditionally attempt settlement.

The agreed architectural direction is **comprehensive engine-wide coverage with surgical, evidence-driven implementation**. Preserve correctly separated domain services and the resolver. Extract or expose operations only where necessary to eliminate client-navigation dependencies. Graphics must not become intertwined with combat mechanics, the resolver or other gameplay services.

A combat-only integration fix would leave comparable dependencies in the Hub, equipment, advancement and expeditions. Conversely, the evidence does not support rewriting every subsystem. Scope and implementation depth must be determined per subsystem after independent audit.

The intended outcome is an interface-agnostic public operations layer over authoritative game state. Terminal, browser, graphics and future clients can choose different navigation sequences while using identical gameplay operations and validation. Public operations are Python interfaces, not necessarily HTTP endpoints or network services.

## 2. Baseline and project boundaries

| Item | Verified or recorded status |
|---|---|
| Remote `dungeon` HEAD | `695609f45e09b1a741606581330a05186f5601c0` |
| Exact-SHA hosted Tests | Run `47410808709`, success |
| Exact-SHA rolling engine export | Run `47410808599`, success |
| R0–R12 sealed implementation | `0ca551a281d4a7a0f5d58908ffeb80227be9f3ad`, hosted qualification `46296216765` |
| Git ancestry | Current HEAD is 25 commits ahead and 0 behind the sealed R0–R12 revision; merge base is that sealed revision |
| B2 | B2.4 and B2.4A qualification complete; roadmap records B2 open pending B2.5 review and owner disposition |
| Graphics | G0–G1.3 accepted; G1.4 reviewed with deferred hardware checks and final candidate evidence/closeout requirements |
| G2 | Not started or authorized for implementation |

R9–R12 were possible prerequisite initally.R0–R12 need not be reopened merely because new requirements emerged from graphics.

The existing graphical interaction design is owner-approved: **Commands → Targeting → Abilities → Execution**. Terminal ability-first navigation must remain supported. The graphical workspace must not introduce an independent gameplay engine or force new targeting rules. Existing B2 balance, content and portable-runtime behavior remain preservation baselines.

This audit uses the committed remote revision, not a local working-tree snapshot. No repository changes were performed by either reviewer. Confirm local working-tree and exact candidate status before any implementation plan is approved.

## 3. Investigation method and evidence status

The remote branch, Git ancestry, hosted workflow outcomes, and more than 25 relevant source files or source ranges were inspected. Combat and session orchestration were tracted, then checked the cited evidence in successive reconciliation passes. 

Source verification, independent corroboration and runtime reproduction are distinct categories. A source-derived conditional path is not an observed production failure. Existing passing CI does not constitute execution of the newly proposed characterization tests.

Unless explicitly prefixed with `root/tests/`, Python source paths in this document are relative to `root/src/app/`. Line references refer to the pinned SHA, not future revisions. The browser bridge resides at `root/web/python/dd_bridge.py`.

| ID | Finding | Source verification | Independent source verification | Runtime characterization |
|---|---|---|---|---|
| E01 | Read-induced initialization, settlement and retry | Confirmed | Confirmed, including early returns and cleanup placement | Pending |
| E02 | Combat navigation and eligibility coupling | Confirmed | Logic confirmed; full cited ranges not independently counted | Pending |
| E03 | Equipment workflow screen/selection coupling | Confirmed | Not inspected | Pending |
| E04 | Advancement screen/selection coupling | Confirmed | Confirmed | Pending |
| E05 | Hub/vendor screen coupling | Confirmed | Confirmed | Pending |
| E06 | Expedition pending-selection coupling | Confirmed | Session coupling confirmed; service launch range not inspected | Pending |
| E07 | Route-specific persistence policy differences | Confirmed | Surface and Rest findings confirmed; fallback internals subsequently inspected | Pending |

Verification remains pending for all entries. The six original claims were source-verified. E07 was added upon discovery of the Surface settlement durability distinction.

## 4. Current architectural structure

| Component | Existing responsibility | Assessment |
|---|---|---|
| `combat/battle.py` (~1,195 lines) | Battle orchestration, turn progression, interaction and presentation | Significant orchestration coupling |
| `combat/resolver.py` (~1,546 lines) | Combat rule validation and resolution | Substantially independent; retain internal authority |
| `combat/combat_state.py` (~444 lines) | Encounter-local state and effects | Reuse |
| `combat/battle_targeting.py` (~61 lines) | Target selection helpers | Reuse and extend eligibility boundary |
| `combat/battle_turn_sequence.py` | Multi-combatant initiative and dexterity ordering | Reuse; expose authoritative projection |
| `combat/result.py` | Typed `MoveResult` and `CombatOutcome` | Extend existing results, do not duplicate |
| `presentation/battle_presenter.py` (~955 lines) | Views, formatting, availability previews | Remove authoritative legality dependencies |
| `game/overworld_session.py` (~3,915 lines) | Campaign orchestration, screens, workflows, battle settlement | Substantial public-operation/lifecycle coupling |
| Domain services | Equipment, Hub, alchemy, respec, expeditions, rewards | Often already independently callable; preserve |
| Browser/terminal adapters | Input decoding, rendering, navigation | Preserve functionality; migrate onto common operations |

Line counts are approximate source inventories, not architectural quality metrics. The critical evidence is the dependency and execution behavior.

The existing `submit(SessionInput)` boundary is valuable as a compatibility entry point, but a typed command boundary alone does not make the underlying operations independent of navigation. The browser bridge projects `self._session.current_view()` and `self._session.submit(_command_to_input(command))` (`root/web/python/dd_bridge.py:150–169`). It therefore inherits the current session behavior.

## 5. Detailed evidence register

### E01. Read-induced initialization, settlement and recovery

**Sources:** `game/overworld_session.py:268–275`, `324–340`, `530–567`, `604–611`, `2259–2298`, `2765–2959`, `2960–3076`, `3233–3239`, `3596–3602`, `3679–3694`; `combat/battle.py:263–267`, `306–355`.

`OverworldSession.current_view()` contains:

```python
def current_view(self) -> SessionView:
    if self._active_battle is not None:
        battle = self._active_battle
        view = battle.current_view()
        if battle.is_complete:
            self._finalize_active_battle()
        return self._with_expedition_status(view)
    return self._build_view()
```

`Battle.current_view()` calls `_ensure_started()`, which may initialize initiative, consume RNG and advance automatic actions. Some constructors start immediately; deferred initialization remains a relevant contract distinction. The normal session command paths start and finalize battles eagerly, including encounter entry, retry, tutorial, expedition launch and floor entry.

The settlement path is not merely an unreachable fallback. `_persist_outing_terminal_state()` can return `None` on failed persistence. Several finalizers return early before clearing `_active_battle` and `_active_battle_context`:

| Path | Source range |
|---|---|
| Floor I boss victory | `3596–3602` |
| Floor I defeat | `3679–3685` |
| Standard dungeon defeat | `2960–3076` |
| Floor V approach defeat | `3233–3239` |
| Floor I normal cleanup | `3692–3694` |

A completed battle can therefore remain active after persistence failure. The next view retrieval can retry finalization; the terminal loop explicitly requests a view after displaying a completed battle. Normal successful cleanup clears the active battle. The examined candidate-based retry paths provide important safeguards against repeated reward application. However, comprehensive retry safety, candidate isolation, shared run-event state, RNG/timestamp behavior and save-port failure semantics have not been runtime-characterized.

A separate smaller read-side mutation exists in `_build_view()` at `604–611`: when companion selection has no available recruitment event, it resets the screen and adventure text.

**Disposition:** Explicit initialization, automatic advancement, completion and settlement/recovery boundaries. Queries must not start or advance gameplay, attempt persistence or mutate navigation. Preserve existing recovery; do not simply delete the implicit retry path without replacing its behavior. Keep resolution and settlement separate. No reward duplication defect has been demonstrated.

### E02. Combat eligibility and navigation dependence

**Sources:** `combat/battle.py:269–304`, `789–958`, `1043–1085`; `presentation/battle_presenter.py:705–887`; `combat/battle_targeting.py:1–61`; `combat/resolver.py:91–185`, `654–662`; `combat/result.py:98–134`.

`Battle.submit()` constructs a view and validates against it. Attack changes the interaction phase to `REGULAR_MOVES`; a move selection may set `_selected_move_key` and `_originating_move_phase`, entering `TARGETS`; a subsequent target selection resolves the action. Self-target and single-enemy paths may execute earlier. Super, items and potions have related phase-dependent flows.

`_target_rejection_reason()` requires `InteractionPhase.TARGETS`, retrieves the pending move, builds the originating menu view and checks both move and target enablement. The presenter itself filters moves by phase and computes affordability and prepared-infusion availability.

The resolver validates owned moves, target type, resource costs and other mechanics independently. Its effective resource-cost calculation uses combat/passive context while the presenter's affordability check uses the authored cost. This is a potential eligibility discrepancy; no actual gameplay failure from it has been established. Consolidation must characterize existing behavior, not silently expand eligibility.

The resolver is not a safe unrestricted public endpoint: its `TargetType.ENEMY` check requires `target is not actor`, but battle-level opponent membership, active turn and encounter authority are enforced elsewhere. Public execution must retain these checks.

`MoveResult` already contains typed `CombatOutcome` entries. Battle orchestration currently converts those results to `BattleLogEntry` and records lifecycle events through a bounded presentation session. A complete ordered battle/action result is still needed; do not create a parallel combat outcome system.

**Disposition:** Extract authoritative target and ability discovery, eligibility and complete intent execution from the menu state machine. Keep the resolver internal. Preserve the current target modes, Super rules and automatic action order. Extend existing result types at the battle orchestration boundary.

### E03. Equipment workflow coupling

**Sources:** `game/overworld_equipment_workflow.py:66–135`; `game/equipment.py:32–130`.

`EquipmentWorkflow.perform_action()` maps Equipment, Blacksmith and Enchanter screens to operation sets, requires matching selected equipment and Drifter identifiers in the view, and checks enabled presentation actions before dispatch.

`EquipmentService.equip()` already accepts explicit game state, Drifter ID and equipment instance ID. It validates actual campaign restrictions (Hub, safe Rest, active party membership where applicable), slot compatibility and instance identity, then saves a candidate before returning it for publication.

**Disposition:** Preserve the service. Separate domain eligibility and transactional execution from the current equipment screen and selection. Individually audit Blacksmith/Enchanter preview and confirmation workflows; retain specialization, contextual restrictions and save semantics. Do not rewrite the equipment model.

### E04. Character advancement coupling

**Sources:** `game/overworld_session.py:815–870`; `player/player_state.py:429–440`.

`_perform_advancement_action()` requires `OverworldScreen.SKILLS` and the selected Drifter to match the submitted ID. It checks the view's advancement options before calling `purchase_advancement()` or `equip_normal_move()`.

`PlayerState.purchase_advancement()` already delegates purchase validation to advancement state, deducts GP and records the purchase. Loadout assignment also delegates to the underlying state.

**Disposition:** Provide independently queryable advancement eligibility and complete purchase/equip operations while preserving campaign restrictions and progression mechanics. The presentation screen is not the authority for eligibility.

### E05. Hub and vendor coupling

**Sources:** `game/overworld_hub_workflow.py:104–174`; `game/hub_economy.py:19–98`. The workflow's buy/sell flags and Blacksmith selected-target gating.

`HubWorkflow.perform_economy_action()` derives the buyback `vendor_id` from the current presentation screen and checks the displayed offer. Alchemy similarly requires the Alchemist screen and presented recipe. Existing `HubVendorService.buyback()` accepts explicit vendor ID, sale ID, quantity and expected transaction sequence.

`HubEconomyService` already provides `buy`, `sell`, `load` and `unload` operations and validates actual Hub or Party Ready state, item properties, funds, inventory and carrying capacity.

**Disposition:** Expose explicit vendor and transaction parameters, domain eligibility and structured transaction results. Retain revision checks, vendor specialization, save-before-publish where already required, inventory constraints and transaction semantics. Do not use this refactor to alter the economy.

### E06. Expedition pending-selection coupling

**Sources:** `game/overworld_session.py:652–765`; `game/expeditions.py:151–245` (initial launch validation); service methods also include `eligible_destinations`, `current_energy`, `settle_outing` and `claim_report`.

`_select_expedition_plan()` stores destination/category in `_expedition_pending`. `_confirm_expedition_launch()` requires that selection plus `_expedition_outing_floor_id`. Report claims are gated by the Expeditions screen and presented report.

`ExpeditionService.launch()` already accepts game state, outing floor ID, destination floor ID, category and confirmation. It validates unlocks, assignment conflicts, permitted outings, destination/category eligibility and Hub state. Successful launch is followed by session orchestration that creates the active encounter.

**Disposition:** Reuse the service and expose complete launch and claim operations without requiring prior menu navigation. Retain outing linkage, helper constraints, clocks, eligibility, settlement and encounter creation. Avoid duplicating existing expedition logic.

### E07. Route-specific settlement and Rest persistence policies

**Sources:** `game/overworld_session.py:2895–2958`, `769–785`, `2367–2400`, `3707–3822`, `2300–2365`; `game/game_state.py:144–163`; `root/tests/test_overworld_session.py:994–1028`; `root/tests/test_m11_save_continue.py:245–315`.

The Surface victory applies rewards directly to live state, marks the encounter defeated and advances the route without an immediate save. This is verified and establishes that the Surface Rest likewise does not automatically persist. Explicit Save is available under the applicable screen and route conditions. The earlier G0 reported first-Hub profile behavior is consistent with this distinction.

Surface victories are not made durable by the victory operation itself. They become durable through a later authorized save operation. The original owner-approved rationale for this policy has not been established by the independent audit.

This is a preservation constraint, not a demonstrated defect. Settlement and durability are separate responsibilities. The refactor should not silently introduce universal autosaving or make every route use the same persistence policy.

## 6. Persistence policy matrix

### 6.1 Rest behavior

| Route | Recover at Rest | Continue / skip | Automatic persistence in this Rest path |
|---|---|---|---|
| Surface | Restore HP/MP and advance | Advance without recovery | None |
| Floor I | Restore HP/MP, secure equipment, remain at Rest | Save fallback, then advance live state | Durable fallback on continuation |
| Floor II | Restore HP/MP, secure equipment, remain at Rest | Save fallback, then advance live state; Pre-Boss Rest requires helper selection | Durable fallback on continuation |
| Floor III | Restore HP/MP, secure equipment, remain at Rest | Save fallback, then advance live state | Durable fallback on continuation |
| Floor IV | Restore HP/MP, secure equipment and advance candidate | Advance candidate | Save advanced candidate before publication |
| Floor V approach | Restore HP/MP, secure equipment and advance candidate | Advance candidate | Save advanced candidate before publication |

Source: `game/overworld_session.py:3707–3822`. Floor V reunion is not an ordinary Rest route in this matrix; do not infer an uninspected Rest policy. Explicit saves and extraction are separate operations. The Floor IV identifier also appears in the fallback guard, but its ordinary Rest path returns earlier from the candidate-save branch.

### 6.2 Durable fallback semantics

`_persist_floor_one_rest_fallback()` (`game/overworld_session.py:2300–2365`) is not a conventional save of the currently active outing. Its non-extraction path clones the game, calls the appropriate route-failure operation on the candidate, restores recruited members, refreshes equipment projection, returns the candidate to the Surface entrance and persists that fallback through `_persist_outing_terminal_state()`. On success, ordinary Rest continuation advances the live outing separately. On failure, the continuation is rejected.

Thus the live game and persisted fallback can intentionally differ. Do not replace this with a save of the live advanced state without owner authorization. The helper's extraction branch uses route-specific extraction operations and may publish an expedition-state snapshot after persistence; it needs its own characterization rather than being treated as an identical fallback case.

### 6.3 Settlement policy overview

| Context | Observed implementation | Preservation requirement |
|---|---|---|
| Surface victory | Live reward/progression mutation; no immediate save | Preserve explicit persistence policy and duplicate encounter guard |
| Surface defeat | Restore battle checkpoint and set retry | Preserve retry behavior |
| Tutorial | Transition to extraction or reset failed tutorial | Trace extraction durability separately |
| Floor I ordinary victory | Candidate rewards/progression, save then publish; failure restores checkpoints and sets retry | Preserve transactional failure behavior |
| Floor I boss/defeat | Candidate terminal settlement; failure may retain completed active battle | Preserve recovery, expose explicit retry |
| Standard dungeon routes | Route settlement workflow and route policies; terminal defeat persistence; boss-specific finalization | Characterize per route and pending settlement state |
| Floor V approach/reunion | Specialized settlement and recovery branches | Preserve each route's current outcome and failure policy |
| Earlier dungeon Rest continuation | Durable fallback different from live outing | Preserve dual live/durable outcomes |
| Floor IV/V approach Rest | Persist advanced candidate, then publish | Preserve save-before-publish behavior |
| Manual save/load | Explicit persistence, including existing expedition time reconciliation | Preserve save compatibility and policy |

This is a preliminary source-derived matrix, not exhaustive proof of every route-specific settlement or save failure. Complete the policy inventory including extraction, boss pending settlement, expedition-linked transactions and failure recovery before implementation.

### 6.4 Policy vocabulary (provisional)

- Explicit persistence: live state is updated without an automatic durable commit.
- Save before publication: commit a candidate through the save port before publishing it.
- Durable fallback: persist a recovery state distinct from the continuing live outing.
- Settlement recovery: retry persistence without replaying combat or rewards.

These names describe behavior; they do not prescribe mandatory classes or enumerations. Settlement, Rest, extraction and persistence may share mechanisms without sharing identical policies.

## 7. Additional combat observations

| Observation | Evidence and recommended disposition |
|---|---|
| Legacy compatibility combat loop | `combat/battle.py:641–682`: `run()` can dispatch `_run_with_compatibility_overrides()`. Characterize existing callers/tests and avoid duplicated orchestration where practical. |
| Solo and party progression | Separate paths in `_advance_automatic_state()` and `_advance_party_state()`. Consolidate only where behavior and RNG order can be preserved; do not assume distinct rules are accidental duplication. |
| Momentum rule placement | `combat/battle.py:732–757`: start-turn opposing damage shifts Momentum based on the 10% HP threshold and faction sign. Consider moving contribution rule to its domain owner, preserving exact behavior. |
| Enemy policy placement | `combat/battle.py:47–62`: uniformly selects from currently affordable moves. Consider isolating policy from battle orchestration; preserve RNG and authored behavior. |
| Turn/revision protection | Existing battle inputs lack the vendor-style expected transaction sequence. Introduce stale/duplicate protection at the approved operation boundary, with exact semantics to be designed. |
| Results | `combat/result.py:98–134`: structured move results already exist. Add complete battle-level result and events without duplicating typed combat outcomes. |
| Content identity | `_drifter_id` in `Battle` uses content identity. Audit whether this is a legitimate dependency or requires change; do not treat every content dependency as a defect. |

## 8. Agreed target architecture

```mermaid
flowchart TD
    T[Terminal adapter] --> O[Public engine operations]
    G[Graphical adapter] --> O
    A[Automation / future adapters] --> O
    O --> D[Domain services and authoritative orchestration]
    D --> R[Combat resolver and existing gameplay rules]
    D --> S[Authoritative game state]
    D --> P[Existing persistence policies and save ports]
    D --> E[Structured outcomes, ordered events and snapshots]
    E --> T
    E --> G
    E --> A
```

The diagram is a logical responsibility map, not a prescribed package hierarchy. Avoid unnecessary service classes, duplicate facades, HTTP frameworks or memory-heavy generic event systems.

### 8.1 Public operations contract

| Category | Expected behavior |
|---|---|
| Query | Inspect state, available operations, targets and eligibility without mutation or RNG consumption |
| Preview | Evaluate an intent without commitment, using authoritative rules |
| Execute | Validate a complete intent and apply the authorized gameplay operation |
| Advance | Explicitly process authoritative automatic progression as appropriate |
| Settlement | Apply fixed outcome consequences once; expose pending/retry behavior |
| Persistence | Honor existing route/transaction durability and recovery policy |
| Result | Return structured acceptance, rejection, state and ordered outcome information |

Illustrative interface only:

```python
# Either order is valid for independent discovery.
targets = engine.combat.targets(actor_id, command=command)
abilities = engine.combat.abilities(actor_id, target_id=target_id)

# A complete intent is validated and resolved by engine authority.
result = engine.combat.execute(intent)
```

The terminal can query abilities before targets; graphics can query targets before abilities. Final execution must validate actor identity, membership, active turn, move ownership, target legality, resources, current state revision and existing operation restrictions. Do not expose raw resolver mutation to clients or trust UI-provided eligibility.

### 8.2 Battle result and presentation boundary

Reuse `MoveResult` and `CombatOutcome`. The battle-level contract should cover stable battle/attempt, action, combatant instance and content identities; authoritative initiative; ordered events for player and automatic actions; multi-outcome grouping where supported; persistent effect snapshots; resource changes; completion and settlement outcome. Preserve separate Super activation and Momentum availability semantics.

The bounded display log remains suitable for textual presentation but is not the authoritative playback stream. Graphic playback is a consumer, not an executor. Animations may be skipped, cancelled or replayed without changing gameplay. No renderer-specific timing, CSS or artwork filenames should become gameplay rules. Existing legal targeting modes must be preserved; wider friendly/group targeting is not authorized by this refactor.

### 8.3 Settlement lifecycle

Conceptually distinguish active combat, resolved outcome, pending settlement and published settlement. An explicit settlement-retry operation should preserve current recovery without using state inspection as a trigger. Normal automatic settlement may remain part of an authorized engine command. Do not require animation completion to commit a gameplay result. Distinguish in-memory settlement from durable save; account for existing pending settlement mechanisms. Exact token/identity scope and crash/reload guarantees are design decisions, not assumed implementation facts.

## 9. Provisional scope and implementation depth

| Subsystem | Proposed treatment |
|---|---|
| Combat orchestration | Substantial extraction of eligibility, intent execution, lifecycle and ordered results |
| Resolver, combat math and effects | Preserve; targeted rule-owner extraction only where justified |
| Overworld, route and settlement | Extract navigation-independent operations and explicit lifecycle/persistence boundaries |
| Advancement and party | Expose existing state operations; audit campaign eligibility and recruitment |
| Inventory | Complete audit pending; preserve existing inventory-action resolver and run-item semantics |
| Equipment and crafting | Expose existing services, previews, confirmation and transaction validation |
| Hub vendors | Explicit vendor identity, eligibility and transaction operations |
| Expeditions | Reuse existing service; remove navigation dependency and retain outing orchestration |
| Discoveries and story progression | Complete operation and eligibility audit pending |
| Persistence | Preserve save ports, schema, policies and candidate publication; characterize recovery |
| Browser and terminal | Migrate navigation into compatibility adapters; retain current behavior |

A comprehensive audit does not authorize comprehensive rewrites. Each proposed extraction must identify the specific dependency it removes and the existing logic it preserves.

### 9.1 Provisional milestone sequence

The following operations architecture packages are proposed, subject to reconciliation and approval. The `O` designation is provisional.

| Package | Proposed scope |
|---|---|
| O0 | Complete audit, behavioral characterization and approved interface design |
| O1 | Query/result/validation conventions and operation boundaries |
| O2 | Combat eligibility, targeting, execution and lifecycle extraction |
| O3 | Stable identities, ordered results and presentation snapshots |
| O4 | Routes, encounters, settlement and explicit recovery |
| O5 | Character, party, recruitment and inventory operations |
| O6 | Equipment, crafting and Hub operations |
| O7 | Expeditions, discoveries and progression |
| O8 | Persistence boundary verification and client adapter migration |
| O9 | Integrated parity, portable-runtime and release-candidate qualification |

Implementation order is not sealed. Qualification and adapter parity should be incremental, not deferred entirely to O9. The persistence policy inventory and characterization must precede changes affecting those policies. B2 disposition and G1 closeout remain separately governed; no automatic G2 integration follows this audit.

## 10. Required qualification

### 10.1 Characterization before extraction

Record exact baseline behavior and source fingerprints. Establish reproducible tests using identical initial states, RNG seeds, clocks and save-port behavior. Compare existing terminal/browser command paths against the new independently callable operations.

| Area | Required evidence |
|---|---|
| Query purity | Repeated state/eligibility queries leave gameplay state, RNG, clocks' persisted anchors, save calls and pending operations unchanged |
| Interaction-order independence | Ability-first and target-first discovery produce equivalent legal complete intents and authoritative results |
| Rejection | Invalid actor, wrong turn, foreign target, defeated actor/target, unavailable move, insufficient resources and stale intents reject without gameplay mutation |
| Combat parity | Identical damage, healing, effects, resource consumption, initiative, Momentum, Super, automatic actions, RNG progression and completion |
| Result completeness | Ordered outcome stream remains independent of bounded display log, identifies actors/targets and includes completion effects |
| Settlement | Success, failure, repeated failure, explicit retry and duplicate submission; no combat replay or repeated reward |
| Persistence | Save/load per route policy, including actual advanced candidate vs durable fallback; failure recovery and no unintended autosaves |
| Transactions | Preserve existing vendor/alchemy revisions, confirmation, candidate publication, inventory and economic constraints |
| Campaign | Chronological integrated campaign journeys, progression, rewards, recruitment, training/expeditions, discoveries and existing optional paths |
| Compatibility | Existing terminal, browser, profile service, PostgreSQL and save migration regressions; normal browser build retains isolation from graphics lab |
| Portable runtime | Rerun pinned Windows MicroPython profile at accepted heap points (1488 KiB stable, 1216 KiB expected-limit profile), plus any approved additional measurements |
| Graphics readiness | G2 target-first contract, complete playback, initiative, persistent effects and settlement reconciliation; later integrated hardware/performance qualification |

Test state equivalence at meaningful boundaries, not merely return-value equivalence. Inject failed saves before publication and verify live and durable states separately. Characterize retry effects on RNG, shared run-event records, expedition timestamps and saved snapshots. No claim of crash-safe exactly-once semantics should be made without defining and testing the supported failure model.

### 10.2 Preservation and exclusions

- No gameplay balance changes, content edits, additional targeting modes or changes to existing progression and reward rules.
- No universal autosave, new checkpoint policy or save-schema change without separate authorization.
- Preserve existing resolver behavior, domain services, transaction semantics and save-port contracts unless a specific change is separately justified and approved.
- Preserve terminal and browser compatibility; do not remove legacy paths until their callers and parity requirements are established.
- Preserve MicroPython portability and measured memory constraints; do not introduce unnecessary dependencies or unbounded event retention.
- No graphics integration, new artwork, publication or deployment authorization from this audit.

## 11. Independent review reconciliation

The original audit was narrower, focused on combat and session orchestration. Additional subsystems were traced and engine-wide coverage may be recommended. Combat-only work would leave analogous coupling in other systems and that a comprehensive architectural scope should use proportional implementation.

The successive reviews refined the evidence in three important ways:

1. R0–R12 status was resolved by Git ancestry; the prior prerequisite was withdrawn.
2. The read-induced settlement path was traced through persistence failures, showing a conditional retry via view retrieval rather than demonstrating duplicate rewards.
3. Surface persistence and route-specific Rest differences were identified and established as preservation requirements rather than assumed defects.

Both reviewers support independent gameplay operations, pure queries, authoritative validation, complete intents, structured results, explicit recovery and preservation of existing mechanics and persistence. Neither reviewer has executed the new runtime characterization suite. The exact refactor scope and roadmap remain open.

## 12. Outstanding decisions and next gate

| Item | Status / required action |
|---|---|
| comprehensive independent audit | Pending; reconcile against E01–E07 and inspect remaining subsystems |
| Runtime characterization | Pending; pin existing behavior before refactoring |
| B2.5 balance disposition | Pending according to pinned roadmap; establish accepted baseline |
| G1 closeout | Independently reviewed; exact candidate verification and owner disposition remain separate |
| Public operation contract | Proposed; approve concrete interfaces, boundaries, result and revision semantics |
| Settlement/persistence policy | Preserve current behavior by default; any policy change requires owner authorization |
| Existing fallback rationale | Not established; document current behavior regardless |
| Full subsystem inventory | Pending for inventory, crafting details, recruitment, discoveries, story, route and persistence edge cases |
| Milestone designation and sequence | Provisional O0–O9; reconcile with audit |
| Implementation and integration | Not authorized |

 Supply independent source traces, a coupling register, per-subsystem operation inventory, route/transaction persistence policies, a characterization plan, proposed interface design and phased implementation/qualification roadmap. Compare the three investigations before accepting the roadmap. Do not automatically advance to implementation or G2.

## 13. Final disposition

The preliminary independent investigation and reconciliation are complete within the inspected scope. Sufficient source evidence exists to justify an engine-wide operations architecture initiative, with implementation depth proportional to demonstrated coupling. The final scope is not yet approved.

**Architectural objective:** separate every gameplay capability from client navigation while preserving the actual game, including its existing persistence, recovery and portable-runtime behavior.

**Working principle:** comprehensive architectural coverage, surgical implementation.

**Stop condition:** reconcile the evidence, establish the accepted baseline and obtain owner approval for the resulting roadmap. No production source changes were made during this independent investigation.
