# Dungeon Drifters | Operations Architecture Roadmap

**Status:** O0-O9 are accepted and closed at qualified reference `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`. O9 exact-SHA hosted Tests/Profile Service qualification passed in [run 48470621123](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621123), and rolling export passed in [run 48470621335](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621335); full evidence and limitations remain recorded in Section 20 and `docs/probe.md`. The operation surface supported the separately governed G2-G4 graphical Approach, accepted for V1.0. See [the graphics roadmap](graphics/development-roadmap.md) and [M9 evidence](milestones/m9-release-evidence-ledger.md). Standalone engine extraction and unrelated refactoring are not authorized.

**Baseline:** `dungeon` at `695609f45e09b1a741606581330a05186f5601c0` (2026-12-05).

**Qualification:** Exact-SHA hosted Tests run [47410808709](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47410808709) and rolling export run [47410808599](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47410808599) passed.
**Governance:** B2.5 disposition and G1 closeout remain separately governed. O9 does not authorize G2 or standalone engine extraction. M9 remains separate.

## 1. Objective and boundaries

Establish independently callable, renderer-neutral gameplay operations across the engine. Implementation depth is proportional to demonstrated coupling. Existing domain services, authoritative state ownership, combat rules, authored content, persistence policies and supported clients remain the foundation.

This is not a rewrite and does not create a universal operation registry, second state store, redundant service facade, universal autosave policy, persistent operation ledger or new save schema. The existing `OverworldSession.submit()` and `Battle.submit()` entry points remain compatibility paths while adapters migrate. The resolver remains internal to authoritative battle orchestration.

## 2. Authority and responsibility boundaries

| Responsibility | Existing authority to preserve | Operations-architecture direction |
| --- | --- | --- |
| State ownership | `GameState` aggregates campaign state; `PartyState` owns roster, shared inventory, run progression, rewards and route evidence; player/world/story/expedition state retain their existing owners. | Do not split `PartyState` into competing stores. Do not duplicate state in a client or operation ledger. |
| State mutation | Domain services and aggregate methods perform gameplay changes; candidate-state workflows publish only after their established commit boundary. | Expose complete operations that call these owners. Keep transaction boundaries and rollback behavior intact. |
| Pure calculation | Content, progression, eligibility and reward calculations remain in their current domain owners. | Query/preview operations must not consume gameplay RNG, advance clocks, save, or mutate gameplay/navigation state. |
| Validation | Services, aggregates, route policies and run-event validation enforce ownership, phase, target, resource and eligibility rules. | Treat presentation options as explanation, not authority. Revalidate submitted intents against current authoritative state. |
| Orchestration | `Battle` owns turn progression; `OverworldSession` owns campaign orchestration and session compatibility; route/Hub workflows own their current transaction behavior. | Extract only responsibilities coupled to navigation or lifecycle. Do not pass the entire session into a nominally separate module for mutation. |
| Presentation | `BattlePresenter`, `OverworldPresenter`, and presentation models shape legal choices and visible state. | Keep presentation renderer-neutral and read-only; extend typed projections where required. |
| Rendering/input | Terminal translators/renderers and browser JavaScript own input translation, navigation and rendering. | Keep gameplay authority in Python. Maintain terminal/browser behavior throughout, not only at O8. |
| Infrastructure | `SavePort`, `SaveCoordinator`, local/remote stores and browser profile storage own persistence/synchronization. | Preserve local-save success, candidate publication and existing route-specific persistence policies. |

## 3. Reconciled evidence register

Source inspection and the independent source cross-check converge on comprehensive operations coverage with implementation proportional to coupling. Runtime tests below establish only the behavior they execute. Graphics readiness contributes downstream compatibility requirements, not authority to change the engine contract.

| Evidence source | Finding | Qualification and disposition |
| --- | --- | --- |
| Current engine source at baseline `695609f45e09b1a741606581330a05186f5601c0` | E01-E07 identify view and selection coupling across combat, equipment, advancement, Hub, expeditions and route persistence. The precise source locations are listed below. | Control flow is source-verified; a source path alone is not proof of a player-visible defect. Use the test matrix in Section 7 and preserve every characterized behavior. |
| Baseline regression suite and O0 targeted characterization | Existing tests cover battle initialization, eligibility/rejection, service transactions, route saves, retries, Rest and reload. The new E01 case directly demonstrates view-triggered retry after a failed settlement write. | No duplicate-reward defect was demonstrated. The view-triggered retry is current behavior to preserve through an explicit operation, not a desired read contract. |
| [G0 readiness audit](../old/graphics/g0-readiness-audit.md) and [graphics roadmap](graphics/development-roadmap.md) | The approved graphical flow is Commands -> Targeting -> Abilities -> Execution; terminal ability-first navigation remains supported. `Super.activation_offered` and `Momentum.enabled` are distinct. Complete initiative, ordered playback history, stable combatant-instance identity and typed effect projections are downstream needs. | Maintain Python authority and adapter parity. These needs inform O2/O3 and do not authorize G2 integration, new targeting mechanics or a renderer. |

### E01-E07 register

| Finding | Current evidence | Disposition |
| --- | --- | --- |
| E01 Read-induced mutation/retry | `overworld_session.py:268-275, 604-611, 2259-2365, 2765-2959, 3707-3822`; `battle.py:263-267, 306-355`. Session view retrieval can finalize a completed battle; deferred battle view can initialize/advance; stale companion-selection rendering can normalize session navigation. | O1 must introduce explicit initialization, advancement, settlement and recovery entry points wherever necessary to make reads pure. O4 completes broader route lifecycle extraction. Preserve save-failure recovery and no-duplicate rewards. |
| E02 Combat eligibility/navigation | `battle.py:269-304, 789-958, 1043-1085`; `battle_presenter.py:705-887`; `battle_targeting.py:1-61`; `resolver.py:91-185, 654-662`. Staged phases and presenter options participate in command acceptance; resolver alone lacks full battle/turn authority. | Separate authoritative query and complete-intent validation from navigation; keep resolver internal, existing target modes and automatic order. Stable battle/combatant identities are assigned in O2; full ordered result projection is O3. |
| E03 Equipment | `overworld_equipment_workflow.py:66-265`; `equipment.py:32-130`. Workflow checks screen and selected target/instance; service takes exact Drifter/instance IDs and saves a candidate. | Retain service ownership; expose without requiring menu traversal and preserve contextual restrictions and save-before-publication. |
| E04 Advancement | `overworld_session.py:815-870`; `player_state.py:429-440`. Session requires Skills screen/selected Drifter before delegating to advancement state. | Expose eligible exact-member operations without changing GP, skill or loadout rules. |
| E05 Hub/vendors | `overworld_hub_workflow.py:104-403`; `hub_vendor.py:66-260`; `hub_economy.py:19-98`. Workflow derives vendor context from screen; services accept explicit vendor/item/quantity/sequence and own validation. | Retain transaction authorities; expose explicit intent and eligibility without changing pricing, stock, buyback or sequence semantics. |
| E06 Expeditions | `overworld_session.py:652-765`; `expeditions.py:82-452`. Session holds pending menu selection; service accepts explicit destination/category and owns launch/settlement/claim checks. | Retain service and frozen reports; expose full operations without the pending-menu prerequisite. |
| E07 Route persistence | `overworld_session.py:2259-2365, 2895-2958, 2960-3553, 3707-3822`; `overworld_route_settlement.py:21-53`; route policies in `route_run_policy.py`. Surface, Floor I-III, Floor IV and Floor V paths differ in live, candidate-save and durable-fallback behavior. | Preserve route policies. O1 adds only lifecycle entry points needed for pure reads; O4 owns broader route extraction and full route-policy qualification. No universal autosave. |

### Source index

- Session command/view orchestration and settlement: [`overworld_session.py`](../../root/src/app/game/overworld_session.py): `current_view` 268, `submit` 324, `_build_view` 604, `_persist_outing_terminal_state` 2259, `_persist_floor_one_rest_fallback` 2300, `_finalize_active_battle` 2765, `_resolve_current_rest` 3707.
- Battle phase, turn and current-view behavior: [`battle.py`](../../root/src/app/combat/battle.py): `current_view` 263, `submit` 269, `_ensure_started` 306; combat legality and rules: [`resolver.py`](../../root/src/app/combat/resolver.py): `resolve_move` 91; target helpers: [`battle_targeting.py`](../../root/src/app/combat/battle_targeting.py); battle view availability: [`battle_presenter.py`](../../root/src/app/presentation/battle_presenter.py): `build` 49.
- Authoritative campaign aggregate and route state: [`party_state.py`](../../root/src/app/game/party_state.py), [`game_state.py`](../../root/src/app/game/game_state.py), [`overworld_state.py`](../../root/src/app/game/overworld_state.py), [`route_run_policy.py`](../../root/src/app/game/route_run_policy.py), [`overworld_route_settlement.py`](../../root/src/app/game/overworld_route_settlement.py), and [`route_launch.py`](../../root/src/app/game/route_launch.py).
- Existing domain operations: [`equipment.py`](../../root/src/app/game/equipment.py): `EquipmentService.equip` 76; [`weapon_progression.py`](../../root/src/app/game/weapon_progression.py); [`armor_progression.py`](../../root/src/app/game/armor_progression.py); [`hub_vendor.py`](../../root/src/app/game/hub_vendor.py): `purchase` 72, `sell` 133, `buyback` 202; [`hub_economy.py`](../../root/src/app/game/hub_economy.py): `buy` 25, `sell` 42, `load` 61, `unload` 78; [`alchemy.py`](../../root/src/app/game/alchemy.py); [`alchemist.py`](../../root/src/app/game/alchemist.py); [`expeditions.py`](../../root/src/app/game/expeditions.py): `launch` 151, `settle_outing` 325, `claim_report` 368; [`permanent_discovery.py`](../../root/src/app/game/permanent_discovery.py); [`character_stories.py`](../../root/src/app/game/character_stories.py); and [`respec.py`](../../root/src/app/game/respec.py).
- Persistence and adapters: [`coordinator.py`](../../root/src/app/persistence/coordinator.py), [`dd_bridge.py`](../../root/web/python/dd_bridge.py), [`commands.py`](../../root/src/app/browser/commands.py), [`projection.py`](../../root/src/app/browser/projection.py), [`terminal_overworld_input.py`](../../root/src/app/ui/terminal_overworld_input.py), and [`terminal_overworld_renderer.py`](../../root/src/app/ui/terminal_overworld_renderer.py).

## 4. Complete subsystem operation inventory

Disposition terms: **retain** means the existing owner remains authoritative; **expose** means make an existing operation callable without navigation; **extract** means move a demonstrated orchestration responsibility behind a cohesive boundary; **consolidate** means remove duplicated or presentation-derived authority only where behavior is equivalent.

| Capability | Existing owner and operation surface | O0 disposition |
| --- | --- | --- |
| New game, startup and tutorial | `game/new_game.py`, `OverworldSession`, `PartyState` tutorial/extraction methods | Retain creation and reward rules; expose startup/tutorial operations with explicit lifecycle and durable tutorial settlement. |
| Recruitment and party composition | `recruitment.py`; `PartyState.recruit_companion`, `select_active_pair`, helper selection | Expose exact event/Drifter operations; preserve roster pacing, active pair, temporary helper and four-member reunion constraints. |
| World, region and route discovery | `WorldState`, `region_progression.py`, content catalog, `OverworldState` | Retain content/state authority; expose pure route/destination eligibility and explicit route transitions. |
| Route entry, cursor, Rest and extraction | `route_launch.py`, `route_run_policy.py`, `overworld_route_settlement.py`, `OverworldSession` | Extract navigation-independent route lifecycle and recovery. Keep policies per route; do not unify distinct payout/save behavior. |
| Encounter creation and battle lifecycle | `OverworldSession._create_active_battle`, `Battle` construction/start/turn/finalization | Extract battle start/advance/completion boundaries; stable battle and combatant identity is introduced in O2. |
| Combat commands and target/ability eligibility | `Battle.submit`, `BattlePresenter`, `battle_targeting.py`, `CombatResolver` | Extract/consolidate query and full-intent validation; keep resolver private and preserve old staged command adapters. |
| Combat math, moves, effects, statuses, defense, Momentum and Super | `CombatResolver`, `CombatState`, `status_state.py`, effect-specific modules, `PartyState` battle/resource operations | Retain. No mechanics, balance, target-mode or RNG-order changes. Expose only through orchestration operations. |
| Battle inventory and consumable use | `battle_item_interactions.py`, `InventoryActionResolver`, `PartyState.use_*`, `Battle` interaction flow | Expose complete validated intents; retain quantity, targeting, cost and checkpoint rules. |
| Combat results, initiative and playback data | `MoveResult`/`CombatOutcome`, `BattlePresentationSession` bounded display log, `BattleView` | Retain typed combat outcomes; extend battle-level ordered result projection in O3, separate from display history. |
| Run rewards and first-clear evidence | `RunEventService`, `run_event_validation.py`, `PartyState` route/reward methods | Retain mutation/validation owners; expose idempotent settlement results and preserve source identity/route scope. |
| Defeat, escape, return and settlement recovery | `OverworldSession` finalizers; `PartyState` fail/extract/return methods; `SavePort` | Extract lifecycle orchestration; retain existing checkpoint, reward loss/retention, pending state and persistence rules. |
| Rest and supply packing/unpacking | `OverworldSession._resolve_current_rest`; `HubEconomyService.load/unload`; `PartyState` carried/shared inventory | Expose separate Rest and supply operations. Preserve live-only recovery, secured equipment and each route's save/fallback semantics. |
| Character stats, skills, loadouts and respec | `PlayerState`, `AdvancementState`, progression/scaling modules, `RespecService` | Expose exact-member queries and operations; retain formulas, costs, caps, confirmation and save boundaries. |
| Equipment, armor, modifiers and inventory ownership | `EquipmentService`, armor generation/progression, equipment/armor modifier models, `PartyState` instances | Retain service and ownership model; expose exact-instance/target operations and previews. |
| Signature weapons, component crafting, dismantling and upgrades | `WeaponProgressionService`, weapon/signature state, `HubVendorService` | Retain crafting/upgrade arithmetic and identity; expose operations using existing ownership and stock rules. |
| Merchant, Blacksmith, Enchanter, Alchemist commerce | `HubVendorService`, `HubEconomyService`, `HubWorkflow` | Retain price/stock/buyback/sequence transaction owners; remove screen-derived authority from the callable operation boundary. |
| Consumable Alchemy and profession progress | `AlchemyService`, `AlchemistService`, party-owned profession state | Retain recipe/output/XPs and atomic commits; expose preview/craft and merchant operations directly. |
| Expeditions | `ExpeditionService`, `ExpeditionState`, session launch/claim orchestration | Retain energy, clocks, frozen report outcomes and claim transactions; expose explicit launch/settle/claim. |
| Permanent discoveries, story scenes and knowledge | `PermanentDiscoveryService`, `StoryDiscoveryWorkflow`, `StoryState`, `WorldState` | Retain persistent owners and reward rules; expose pure eligibility/search previews and explicit claim/decision/knowledge operations. |
| Authored routes, encounters, moves, enemies and rewards | `content/` specs and generated catalog | Retain unchanged; no content or numerical edits in this initiative. |
| Save/load, migration and optional synchronization | `SaveCoordinator`, save document/envelope, `SavePort`, profile store | Retain. Preserve schemas, validation, local durability, sync boundary and per-operation candidate publication. |
| Terminal adapter | `TerminalOverworldInputTranslator`, `TerminalOverworldRenderer`, `TerminalOverworldUI`, battle UI | Retain rendering/input modules; adapt to public operations incrementally and preserve ability-first parity. |
| Browser adapter | `BrowserRuntime`, Python command decode/projection, JavaScript shell/renderers | Retain Python authority and projection; adapt command/navigation lifecycle without duplicating game rules in JS. |

## 5. Public operation contract proposal

The following is a contract direction, not an approved exact Python package or method naming scheme.

| Operation kind | Proposed contract |
| --- | --- |
| Query | Read current authoritative state and return available actors, targets, actions and reasoned eligibility. No state mutation, RNG draw, clock-anchor change, persistence attempt or navigation change. |
| Preview | Calculate a prospective operation using the same authoritative rules and current state; do not spend, claim, advance, or publish. |
| Execute | Accept a complete intent with stable actor/target/content identity, validate it against current authoritative state, then apply through the existing domain owner. Do not trust stale client offers. |
| Advance | Explicitly start a battle, resolve an automatic phase or advance a lifecycle only when invoked as an operation. A query must not implicitly advance. |
| Result | Return structured accepted/rejected status, current revision, relevant typed outcomes and authoritative follow-up state. Rejections must be mutation-free under the existing contract. |
| Settlement | Separate resolved outcome from route/persistence settlement where required. Expose pending/failure/retry state while preserving existing candidate, fallback and save-before-publish boundaries. |

Indicative use (names are illustrative):

```python
targets = combat.eligible_targets(actor_id, intent_kind)
abilities = combat.eligible_abilities(actor_id, target_id)
result = combat.execute(intent, expected_revision=battle_revision)
```

O2 assigns stable battle identity and stable combatant-instance identity for one battle lifetime, with distinct battle identity on retry. O3 extends these into complete ordered result batches, initiative and typed effect projections. Revisions and result batches are transient unless evidence proves durable identity is required. Preserve existing durable Hub transaction sequences. Do not add a persistent operation ledger by default.

`OverworldSession.submit()` and current `Battle` submission DTOs remain compatibility entry points during migration. They should translate into the same operation authority rather than preserve duplicate validation paths. No universal service/registry is required; capability modules and existing services remain directly owned.

## 6. Route-specific persistence and recovery matrix

Terms: **live mutation** changes the active in-memory game; **candidate publication** saves a cloned proposed state before adopting it; **durable fallback** intentionally saves a recovery state that may differ from the still-running live route; **explicit save** is a separate user action. The matrix is a preservation map, not a request to make these policies uniform.

| Context | Existing behavior | Required preservation |
| --- | --- | --- |
| Surface encounters and Rest | Successful combat rewards/progression and route cursor advance on live state without immediate save. Defeat restores the battle checkpoint and exposes retry. Rest/recovery does not implicitly save. | No automatic save or changed Surface durability. Keep rewards, checkpoint restore and retry boundaries. |
| Tutorial | Victory enters Extraction with pending rewards. Hub return is constructed on a candidate and durably saved before publishing; a failed write leaves state unchanged and extraction available. Defeat resets through the existing tutorial flow. | Preserve reward amount, party/resources/equipment and pending extraction on failure; do not duplicate rewards. |
| Floor I encounters | Ordinary victory saves a candidate containing rewards and route advance before publication. Failure restores member and carried-supply checkpoints and sets encounter retry. Boss victory/defeat use terminal candidate settlement; save failure can retain a completed battle for later finalization retry. | Preserve separate ordinary/boss/defeat behavior and current retry route. Do not route all through a new generic autosave. |
| Floor I-III Rest | Recovery and gear security are live mutations while the player remains at the unresolved Rest. Continue/skip/extract paths may first persist a durable Surface-entrance fallback, including route-specific reward handling, then advance/return the live session. The saved fallback may intentionally differ from live continuation. Floor II pre-boss helper selection is separately required. | Preserve the distinction between in-memory continuing run and committed fallback. A failed fallback save leaves the Rest unresolved and live state unchanged for that transition. |
| Floor II-III ordinary encounters and bosses | Ordinary route encounters use candidate `RunEventService` settlement. Failure restores battle/supply checkpoints and exposes retry. Boss victory can leave a saved victory with a separate pending clear/Hub-return transaction; finalization can be retried without refighting. Defeat uses terminal candidate settlement. | Preserve event identity, checkpoint recovery, pending boss state and exact commit boundaries. |
| Floor IV | Ordinary run events use candidate persistence; boss clear/knowledge/rewards use the existing candidate transaction. Rest recovery or skip saves the advanced candidate before publication. | Preserve first-clear, knowledge and reward atomicity, and save-before-publish Rest. |
| Floor V approach | Separate route/run identity, two-stage arena/finalization lifecycle and route-specific candidate/fallback operations. Rest saves the advanced candidate before publication. | Preserve approach-vs-reunion identity, failed-save retry, no premature arena/clear/unlock and current reward policy. |
| Floor V reunion | Four-member Hub-launched boss with its own run identity and two-stage candidate settlement; failed defeat persistence restores all battle checkpoints and carried supplies. It has no ordinary Rest policy. | Preserve four-member assignment, XP attribution, no expedition assignment, atomic Floor V clear/Region 2 unlock and retry semantics. |
| Expeditions | Assignment launch, energy, clocks, settlement and report claim are owned by `ExpeditionService`; frozen reports and claim transactions use candidate-state commits. | Preserve energy and timer policy, report immutability, exactly-once claim and existing coexistence/deployment restrictions. |
| Hub/vendor, equipment, Alchemy, discovery | Services use their established transaction sequence, confirmation and candidate-save behavior; not every Hub read or operation is an autosave. | Preserve each service's own mutation/persistence contract and exact target/instance identity. |
| Manual save/load and synchronization | Explicit save uses `SaveCoordinator` and shared persistence; optional post-commit synchronization cannot retroactively invalidate a verified local save. Load reconstructs validated state. | Preserve save schemas, historical validation, local durability, migration and sync boundaries. |

Baseline sources: `OverworldSession._finalize_*`, `_persist_outing_terminal_state`, `_persist_floor_one_rest_fallback`, `_save_current_session`, `_load_saved_session`, `_resolve_current_rest`; `RouteSettlementWorkflow.resolve_victory`; `ExpeditionService`; `SaveCoordinator`; and the route-specific tests listed below. Any discrepancy must be resolved against source and durable reload evidence before altering behavior.

## 7. O0 baseline characterization

### Reproducible results

| Evidence | Result |
| --- | --- |
| Baseline commit | `695609f45e09b1a741606581330a05186f5601c0` on `dungeon`; local Python `3.14.6`. |
| Full root suite before the O0-only characterization extension | `python -m pytest -q`: **3104 passed in 391.60s**. |
| Focused E01/E07 and service slice at baseline | 197 passed across route lifecycle, Floors III-IV, overworld session, battle, equipment, vendors, expeditions, discoveries, Alchemy and save/continue. |
| Added direct E01 read-retry characterization | After the test-only extension, `test_death_save_failure_cannot_restore_the_previous_rest_checkpoint` was exercised through both an input retry and a `current_view()` read; the affected set plus route/runtime battle tests: **24 passed in 3.90s**. No production source changed. |
| Hosted baseline | Exact-SHA Tests run `47410808709` and rolling export run `47410808599` passed as recorded for the baseline. |
| Portable runtime | No fresh O0 MicroPython run was performed. `docs/probe.md` records the accepted pinned v1.29.0 Windows executable identity and the approved 1488 KiB stable 3/3, 1216 KiB expected-limit 3/3 and semantic-parity profile. These historical measurements are not claimed as a fresh run on a modified runtime. |

### Existing behavioral evidence to retain

| Behavior | Existing reproducible coverage |
| --- | --- |
| Battle first view can initialize initiative/automatic enemy response; repeat view is stable; invalid submissions do not advance RNG/state | `root/tests/test_runtime_battle.py`: `test_enemy_first_initiative_is_automatic_before_first_view`, `test_step_driven_battle_never_needs_a_ui_and_current_view_is_stable`, `test_step_driven_battle_rejects_invalid_input_without_advancing`, `test_invalid_submission_consumes_no_additional_rng`. |
| Completed battle settlement can be retried on view retrieval after a failed local save; retry does not restore an older rest checkpoint | `root/tests/test_floor_one_run.py`: `test_death_save_failure_cannot_restore_the_previous_rest_checkpoint` now covers both view-read and input retry. This documents current behavior; O1 must move the retry trigger off a read without losing recovery. |
| Historical route snapshot representation | `root/tests/test_route_lifecycle_characterization.py`: six pre-R9 SHA-256 snapshot fixtures for Floor I, II, III, IV, Floor V approach and reunion. Preserve these expected digests; do not regenerate them from a refactored implementation. |
| Candidate-save failure restores encounter state, carried supply and route retry; Floor IV failed reward write retries once | `root/tests/test_floor_one_run.py`, `test_floor_three_session.py`, `test_floor_four_session.py`. |
| Rest live-vs-durable behavior, extraction, failure and reload | `root/tests/test_floor_one_run.py`, `test_floor_three_session.py`, `test_overworld_session.py`, `test_m11_save_continue.py`. |
| Party/target identity, equipment ownership, save failure and swap | `root/tests/test_equipment_service.py`, `test_overworld_session.py`. |
| Vendor stale sequence, finite stock, buyback and failed candidate save | `root/tests/test_hub_vendor.py`, `test_overworld_session.py`. |
| Expedition launch/claim atomicity, immutable report and deployment restrictions | `root/tests/test_expeditions.py`, `test_m8_expeditions.py`. |
| Discovery and Alchemy claim/craft failure, retry and reload | `root/tests/test_permanent_discovery.py`, `test_alchemy_progression.py`, `test_story_state.py`. |

These results characterize tested behavior, not every cross-product of routes, failures and clients. Each package must add only the missing before/after comparisons for the code it touches. The legacy snapshot goldens are independent historical references; new expected results must not be generated solely by the refactored implementation.

## 8. Dependency-ordered O1-O9 plan

O1-O9 are dependency-ordered package boundaries. O0-O9 are accepted and closed; O4's Rest correction and O5 implementation are recorded in Section 16, O6 in Section 17, O7 in Section 18, O8 in Section 19, and O9 integrated inventory and qualification in Section 20. The qualified O9 reference is `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`. The engine operation surface is ready for graphical integration; G2 remains a separately governed initiative and is not started. Qualification is incremental; terminal/browser compatibility is maintained throughout, with O8 completing adapter separation.

| Package | Scope and ownership | Dependencies | Characterization and exit evidence |
| --- | --- | --- | --- |
| O1 Operation contract and purity | Define capability-level query/preview/execute/result conventions; remove UI-option authority from operations; make reads side-effect-free. Add explicit initialization, advancement, settlement and recovery entry points wherever required for query purity. Keep current domain owners; O4 completes broader route lifecycle extraction. | O0 | Baseline-vs-new comparisons; repeated queries leave game/session/navigation state, RNG and save calls unchanged; explicit start/advance and failed-save settlement retry work without view-triggered mutation or combat/reward replay; invalid/stale intent rejects; terminal/browser compatibility. No save schema change. |
| O2 Combat operations and identities | Expose battle start/query/complete-intent/advance through a narrow authoritative boundary; assign stable identity to each battle and each combatant instance within it; retries create a distinct battle identity. Keep `CombatResolver` internal. | O1 | Single/party, single/multi-enemy, all move/item/defense/Super paths, ownership/turn/target/resource rejects, RNG and Momentum parity, unique retry identities, CPython/Pyodide/terminal regression. |
| O3 Ordered results and projections | Extend existing typed results into complete ordered per-battle/action event batches, authoritative initiative and typed effect/resource snapshots; do not use the bounded display log as playback truth. | O2 | Ordering/grouping, stable IDs, repeated names, status ticks, multiple outcomes, event retention lifetime, refresh/reconstruction snapshots, Super gate and Momentum enabled-vs-neutral. No renderer controls outcome. Accepted and closed by owner; implementation and qualification evidence are retained in Section 14. |
| O4 Route lifecycle and settlement recovery | Separate route launch/cursor/Rest/extraction, encounter result and settlement/retry policies from view/navigation orchestration; keep `RouteRunPolicy`, route-specific workflows and candidate save owners. The Rest-eligibility correction and local evidence are recorded in Section 16. | O1-O3 | Per-route persistence matrix; victory/defeat/extraction/retry/replay; fail/retry/duplicate/reload; live state versus durable fallback; no combat replay or reward duplication. |
| O5 Party, recruitment, character and inventory operations | Expose exact-roster recruitment/active-pair, progression/respec, shared/carry supplies and consumable operations through existing owners; `PartyState` remains authoritative aggregate. The implementation and local evidence are recorded in Section 16. | O1, with O4 route restrictions available | All four roster identities, temporary helper, pair/bench restrictions, GP and skills, item target/quantity/ownership, failed transaction and reload parity. |
| O6 Equipment, crafting and Hub operations | Expose existing equipment, armor/modifier, weapon component, vendor and Alchemy service actions, previews and confirmations; preserve transaction sequences. | O1 and O5 identity/inventory contracts | Exact instance/Drifter/component, confirmations/cancel, stale sequence, atomic resource spend, save failure/retry, save-load and unchanged sealed M6.5/M8 behavior. |
| O7 Expeditions, discoveries, story and progression | Expose eligible destinations/categories, assignments, report settlement/claim, discovery search/claim, story scenes and knowledge operations through current services/state owners. | O1, O4, O5; O6 where equipment or items are consumed | Frozen outcomes, timer/energy, one-time claims, targeting, decisions/knowledge, failure rollback, duplicate/reload and deployment rules. |
| O8 Persistence boundary and client adapters | Complete terminal/browser adapter separation over the same Python operations; retain compatibility translators while migration proceeds. Verify candidate publication and persistence at every operation boundary. | O1-O7, with incremental adapter parity already required | Terminal/browser semantic parity, Python authority, startup/load, local-save durability, migration/history immutability, profile service/PostgreSQL, built-browser smoke, failure recovery. No universal autosave or schema changes without separate approval. |
| O9 Integrated qualification | Re-run end-to-end campaign and all adapter/runtime qualification against the completed operation surface. | O1-O8 | Full root/web suites, content validation, compile/build/browser smoke, profile-service PostgreSQL/migrations/Alembic parity, pinned MicroPython and semantic parity, exact-SHA hosted evidence, final operation inventory closure. |

## 9. Portable runtime and client qualification

- Runtime source belongs under `root/src/app/`; the browser runtime builder packages `app/**/*.py`. `root/tools/` is development/build tooling and is not the runtime namespace. Do not import gameplay operations from `root/tools/`.
- Preserve compatibility with CPython, Pyodide and the pinned Windows MicroPython v1.29.0 executable documented in `docs/probe.md` (488,960 bytes; SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`).
- Keep transient battle state bounded to the battle lifetime; avoid retaining full event histories, generic object graphs, extra persistent state or heavy dependencies. Measure import-time and peak heap at the current probe's startup/session/route/event stages if a shared runtime module changes.
- Applicable shared-runtime qualification must identify the exact executable before use, run native and forced-overlay CPython, parity, 1488 KiB stable 3/3 and 1216 KiB expected-memory-limit 3/3 when required by the changed boundary. Do not infer a fresh pass from historical evidence or raise thresholds without owner disposition.
- Browser JavaScript may translate commands and render typed projections. It must not duplicate eligibility, pricing, resource, progression, persistence or settlement logic. Terminal and browser must consume equivalent legal operations and results.
- G2 remains a separate client initiative. Operations work provides its prerequisites; it does not implement graphics, animation, formations, expanded targeting or renderer-specific timing.

## 10. Exclusions, risks and unresolved decisions

### Exclusions

- No changes to combat mechanics, balance, authored content, progression values, rewards, transaction rules, route policy or save schema under O0.
- No universal operation registry, general-purpose command bus, duplicated state store, universal autosave, persistent operation ledger, or client-side gameplay authority.
- No G2 integration, graphics renderer, animation system or M9 balance work.
- No automatic closure of B2 or G1; those decisions remain independent.

### Risks to manage

- Current views may consume RNG, advance an automatic turn, normalize navigation, read wall clock or retry settlement. Distinguish these paths and move only gameplay mutations off reads while preserving explicit recovery.
- A common operation layer could duplicate validation already correctly owned by services. Each extraction must remove a measured dependency, not add indirection.
- A generic settlement abstraction could erase meaningful route differences, especially the Floor I-III durable fallback versus live route and the Floor IV/V candidate-save Rest policy.
- Stable IDs and transient revisions must remain valid across repeated names, target reorder, retry, re-entry and Pyodide/MicroPython. Do not persist them by default.
- Playback or client refresh must never resubmit a committed action or delay/duplicate gameplay settlement.

### Owner decisions and package authorization

1. At O1 authorization, O1 and O2 had separate implementation authorization and closure records, O3 was authorized, and O4-O9 still required separate authorization. The subsequent O3 acceptance and O4/O5 authorization are recorded in Sections 14 and 16.
2. O2 resolves the combat-operation DTO shape, transient action-opportunity revision, stale/invalid/duplicate rejection and stable per-battle identities. Preserve existing Hub transaction sequences; no durable ledger is introduced.
3. O3 resolves ordered result batches, per-battle event identity, initiative projection, typed combat outcome/resource/effect state projections, and the separation from bounded display logs. These values remain transient and are not serialized.
4. No persistence policy or schema change is included. Any later request to alter them requires a concrete failure/reload requirement and separate authorization.
5. B2.5 and G1 remain under their independent owner dispositions. G2 requires separate owner authorization even after O9 operation readiness is complete.

## 11. O0 completion record

O0 establishes the current source and test baseline, inventories each gameplay capability by retain/expose/extract/consolidate disposition, reconciles E01-E07 with the graphics handoff, records route-specific live/durable/candidate behavior, and defines proposed contracts, dependencies and qualification gates for O1-O9.

The full-root baseline and focused characterization results are recorded in Section 7. The only code-side O0 change is test-only characterization of the existing read-triggered settlement retry; production source, authored content, save schema, graphics files and profile data were not changed. O0 characterization and planning were accepted and closed by the owner on 2026-12-06. O0 closure itself did not authorize O1; separate owner authorization subsequently approved O1 implementation. Section 12 preserves its implementation and review evidence; Section 13 records O1 closure and O2 delivery status.

## 12. O1 implementation and qualification record

### Objective and boundary

Make engine queries observationally pure and establish explicit lifecycle operations only where read purity requires them. Do not perform the broader route lifecycle extraction in O1; O4 owns that work. O1 is not a new universal engine service and does not expose the resolver directly.

O1 must introduce explicit initialization, advancement, settlement and recovery entry points wherever necessary to establish query purity:

- **Initialization:** a battle is initialized through an explicit battle/session start operation. `Battle.current_view()` must not call `_ensure_started()`, draw initiative RNG, resolve automatic actions or change combat state. Session/adapter startup explicitly invokes initialization at the same gameplay boundary as today.
- **Advance:** automatic initiative, start-of-turn effects and next-actor progression occur only through explicit battle advancement after authorized commands, not through view retrieval.
- **Settlement:** a completed battle is settled from an explicit command/lifecycle boundary. `OverworldSession.current_view()` must not call `_finalize_active_battle()` or attempt persistence.
- **Recovery:** failed settlement remains recoverable through an explicit retry/recovery operation that uses the already-resolved outcome and the existing route transaction. It must not restart combat, reapply rewards, or silently convert a candidate save to live-state mutation. Where a route currently clears the battle and exposes a route retry, preserve that route-specific behavior rather than forcing it into the retained-battle retry path.
- **Navigation normalization:** stale or unavailable screen state is repaired by an explicit accepted command/transition, not by `_build_view()` as a side effect of rendering.

At O1 authorization, the package excluded the complete combat targeting/ability query surface and stable battle/combatant identity (O2), complete ordered results and effect snapshots (O3), route policy extraction (O4), and direct operation coverage for every Hub/equipment/expedition capability (O5-O7). O2 is recorded in Section 13, O3 in Section 14, and O4/O5 in Section 16. O6-O9 remain future packages and unauthorized.

### Proposed operation contracts

| Operation | Contract |
| --- | --- |
| `query` / projection | Return an immutable or otherwise non-mutating view of current state. No RNG, persistence, lifecycle advancement, settlement, navigation normalization or mutation of pending selections. |
| `initialize` | Begin an explicitly created battle/session at the same point and with the same RNG order as the current authorized flow. Idempotency and duplicate-start rejection are specified and tested. |
| `advance` | Perform one authorized automatic lifecycle step, such as initiative/start-of-turn or next actor, returning the resulting authoritative state/result. Never run as a consequence of querying. |
| `execute` | Apply one accepted command through the existing owning service/orchestrator. Validate current state at execution; presentation option lists are not authority. Full target/ability intent discovery is O2. |
| `settle` | Consume a resolved outcome once according to the existing route-specific transaction. Separate gameplay result from candidate save/publication; do not alter save or reward policy. |
| `recover` | Retry an explicitly pending persistence/settlement operation without refighting or duplicating rewards. Reproduce the existing branch-specific behavior and failure result. |

These names are illustrative. Prefer a small number of cohesive operations and existing service boundaries over a generic operation registry. No persistent operation ledger, schema change, universal autosave or new state owner is proposed.

### Affected modules

| Module | Proposed O1 responsibility |
| --- | --- |
| `root/src/app/combat/battle.py` | Separate explicit battle initialization/advance from `current_view`; preserve `submit` as a compatibility command path. |
| `root/src/app/game/overworld_session.py` | Make `current_view` and `_build_view` read-only; call explicit lifecycle/settlement operations from commands and existing authorized transitions. Retain route-specific settlement code until O4. |
| `root/src/app/presentation/battle_presenter.py`, `root/src/app/presentation/overworld_presenter.py` | Keep view construction observationally pure; do not promote displayed option availability to authoritative validation. |
| `root/src/app/ui/terminal_battle_ui.py`, `root/src/app/ui/terminal_overworld_input.py`, `root/src/app/ui/terminal_overworld_ui.py` | Translate existing user actions into the explicit operations while preserving terminal action order and prompts. |
| `root/src/app/browser/commands.py`, `root/src/app/browser/projection.py`, `root/web/python/dd_bridge.py` | Preserve Python authority; ensure browser view requests are reads and startup/command requests invoke lifecycle operations explicitly. JavaScript remains a translator/renderer. |
| `root/tests/test_runtime_battle.py`, `root/tests/test_floor_one_run.py`, route/session and terminal/browser contract tests | Pin pure reads, explicit lifecycle behavior, failure recovery and compatibility. Extend tests only for behavior changed by O1. |

Do not restructure `PartyState`, rewrite `CombatResolver`, move transaction ownership, or extract every route finalizer from `OverworldSession` in O1. Existing `EquipmentService`, vendor, Alchemy and expedition services remain the authorities for their operations; their full navigation-independent exposure belongs to later packages.

### Compatibility and persistence strategy

- Keep `OverworldSession.submit()` and current battle input DTOs as compatibility adapters. A compatibility command may explicitly initialize, advance or settle when that command historically does so; a pure view request may not.
- Update terminal and browser call sites together with Python boundaries so neither client depends on a hidden first-view start or view-triggered settlement. Preserve their observable action ordering and legal choices.
- Preserve the O0 route matrix exactly. Surface live-only saves, tutorial candidate settlement, Floor I-III durable fallback, Floor IV/V approach candidate Rest, boss pending-clear and expedition transaction semantics are not made uniform.
- Use only transient in-memory lifecycle state as needed. No migration or save-schema increment is proposed. Do not change when a route's existing transaction commits or publishes.
- O2 decides stable battle/combatant IDs and stale battle-revision semantics; O3 owns full ordered results, initiative and typed effect snapshots. O1 must not preempt those contracts.

### Qualification gates

1. **Query purity:** Snapshot game/session/navigation/pending-selection state and instrument RNG, save-port calls and relevant clock anchors. Repeated view/query calls leave each unchanged for Hub, route, Rest and battle states.
2. **Battle lifecycle:** Deferred and normal starts produce the established initiative and RNG order only when explicitly initialized. Views do not create turns, status ticks, enemy actions or results. Invalid commands remain mutation-free.
3. **Settlement recovery:** For each currently implemented failure shape, inject failed saves, query the view repeatedly, and prove no save/reward mutation occurs until explicit recovery is invoked. Explicit retry commits once; no battle replay, duplicate reward, stale fallback restoration or contract change.
4. **Navigation recovery:** Stale companion/recruitment and pending-screen cases produce the same legal next interaction through explicit transitions; rendering alone cannot change the screen or clear pending state.
5. **Compatibility:** Existing `submit` flows, terminal behavior and built-browser smoke remain equivalent. Browser commands cannot bypass Python validation. Keep route-specific legacy tests and pre-R9 snapshot digests unchanged.
6. **Qualification:** Run focused E01 tests, full root/web suites, content validation, compilation, browser build and Playwright smoke; run profile-service/PostgreSQL checks if its consumer boundary is touched. Because O1 changes shared Python runtime behavior, apply the exact pinned MicroPython qualification rule and record the executable identity, accepted 1488/1216 KiB profiles, parity and exact candidate SHA. Historical results do not count as a fresh run.

**O1 acceptance condition:** all queries are read-only; required lifecycle operations are explicit; existing route/transaction and save boundaries are unchanged; terminal/browser compatibility and applicable portable-runtime qualification pass. O1 closes only its package and does not unblock G2; later operation packages and integrated qualification remain required.

### O1 lifecycle compatibility retained

For step-driven battles, constructing `Battle` with `ui=None` and the default `defer_start=False` continues to initialize the encounter before the constructor returns. Callers that request `defer_start=True` receive an uninitialized battle; `initialize()` is the explicit preferred entry point and repeated initialization is idempotent. For compatibility, the first `submit()` on a deferred battle still initializes it before processing the submitted command. Read-only `current_view()` does not initialize either form. These compatibility behaviors are characterized in `root/tests/test_runtime_battle.py` and do not transfer turn sequencing to clients.

### O1 review-correction status (2026-12-08)

| Finding | Candidate disposition | Evidence |
| --- | --- | --- |
| F01 Advancement safety | No defect requiring another lifecycle guard was reproduced. Direct `Battle.advance()` tests cover pre-initialization rejection, repeated calls while awaiting each single-character pending input phase, party input, active start-turn status effects and completed battles. Fingerprints include health/resources, statuses, Momentum, turn actor/initiative, pending selections, combat history and RNG calls. Constructor and first-submit compatibility are pinned. | `root/tests/test_runtime_battle.py` |
| F02 Query purity | Repeated Hub, route, Rest, active-battle and pending-settlement reads leave authoritative state, navigation, clock anchors and save attempts unchanged. Expedition countdown text may vary as time passes; the stored assignment and clock anchor do not. | `root/tests/test_overworld_session.py`, `root/tests/test_floor_one_run.py`, `root/tests/test_m8_expeditions.py` |
| F03 Browser recovery | Built-browser Playwright coverage injects isolated local-storage failures. The completed-result refresh makes no extra write; a second failed recovery remains pending without replay; successful retry returns to Hub once, with the retry control removed. | `O1_BROWSER|SETTLEMENT_VIEW_REFRESH_NO_SAVE|PASS`, `O1_BROWSER|RETAINED_BATTLE_SETTLEMENT_FAIL_RETRY_ONCE|PASS`, `O1_BROWSER|RETAINED_BATTLE_SETTLEMENT_RECOVERY|PASS` |
| F04 Settlement failures | Retained defeat settlement is covered by repeated failed recovery and successful retry; a new retained Floor I boss-victory case verifies unchanged live/durable state on failure and one-time recovery. Existing checkpoint restoration, encounter replay and pending route-clear tests remain distinct. | `root/tests/test_floor_one_run.py`; related route settlement regressions in the root suite |
| F05 Empty recruitment | Empty companion selection omits the cost and unavailable choices, provides Back, and does not normalize navigation during rendering. Terminal and built-browser recovery are covered. | `root/tests/test_party_terminal_ui.py`, `root/tests/test_hub_flow.py`, `O1_BROWSER|EMPTY_COMPANION_SELECTION_RECOVERABLE|PASS` |

Candidate qualification: root suite **3,126 passed**; web suite **100 passed**; focused O1 batch **247 passed**; authored-content validation, Python compilation, browser build (**386 runtime files**) and cumulative Playwright smoke passed. The six pre-R9 route snapshot digest assertions in `root/tests/test_route_lifecycle_characterization.py` passed unchanged.

The pinned executable was reverified as MicroPython v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. Fresh qualification passed native/forced-overlay CPython, MicroPython, semantic parity, 1488 KiB stable **3/3**, and 1216 KiB expected memory limit **3/3**. One supplemental 1488 KiB run reported lowest free heap **107,136 bytes**; this is not a before/after memory delta.

At the O1 review-correction stage, profile-service tests were not qualified locally: a prior run reported 38 passed and 19 skipped, and a later import failed because the installed `pydantic_core` extension did not expose `ArgsKwargs` to CPython 3.14.6. No dependency pins were changed. This records the review-stage environment limitation; it is superseded by the owner-approved O1 closure at qualified commit `776addf3feef12d48cfa412afd0548e1f5949788`.

## 13. O1 closure and initial O2 implementation record

### O1 closure

The owner accepted and closed O1 at qualified commit `776addf3feef12d48cfa412afd0548e1f5949788`. Preserve that commit as the O1 implementation and qualification baseline. O1's query-purity and explicit lifecycle boundaries remain the foundation for O2.

### O2 implementation

O2 adds a renderer-neutral, authoritative combat-operation surface without changing combat mechanics, RNG ordering, persistence policy, save schemas, or client authority.

| Public contract | Behavior |
| --- | --- |
| `get_battle_eligibility(battle)` | Read-only snapshot of battle identity, action revision, active actor, combatant-instance identities, Super availability, and complete offered intents with enabled/disabled reasons. |
| `submit_battle_intent(battle, intent)` | Validates one complete intent against the current battle identity, revision, actor, action, and exact target/item/move identity; rejects invalid, stale, or duplicate requests without mutation. Accepted actions remain under `Battle` orchestration and automatic engine progression. |
| `get_session_battle_eligibility(session)` | Returns the active battle's authoritative eligibility, or `None` when there is no active battle. |
| `submit_session_battle_intent(session, intent)` | Submits through the active battle and invokes the existing session settlement boundary once for an accepted completed battle. |

`BattleIntent` is immutable and navigation-independent. Battle IDs and combatant-instance IDs are scoped to one runtime battle; action revisions are transient and advance with the action opportunity. A retry creates a distinct battle identity. Legacy ability-first commands remain supported alongside the complete target-first intent path. No identity or operation ledger is persisted.

The implementation is concentrated in `root/src/app/commands/battle_intent.py`, `root/src/app/combat/battle_operations.py`, and `root/src/app/game/battle_session_operations.py`, with compatibility integration in battle, browser bridge/runtime, and existing terminal/session paths. The browser only translates and renders; Python retains validation, execution, automatic progression, and settlement authority.

Initial local qualification on the O2 candidate: root suite **3,149 passed**; web suite **101 passed**; focused combat/session/browser batch **185 passed**; authored-content validation, Python compilation, browser build (**389 runtime files**) and cumulative Playwright smoke passed. Browser markers `O2_BROWSER|COMPLETE_INTENT_TARGET_FIRST|PASS` and `O2_BROWSER|ABILITY_FIRST_COMPAT|PASS` were observed. This was the initial implementation record; the final shared-legality correction and O3 qualification are recorded in Section 14.

Fresh pinned-runtime qualification passed using MicroPython v1.29.0 (488,960 bytes; SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`), native and forced-overlay CPython, semantic parity, 1488 KiB stable **3/3**, and 1216 KiB expected memory limit **3/3**. No heap threshold was changed. These results apply to the implementation candidate and must be associated with its exact commit before closure.

At this initial record's preparation, exact-SHA hosted qualification was pending. The owner's later authorization requested the final shared-legality correction and O3 implementation; their current status is recorded in Section 14.

## 14. O2 final correction and O3 implementation record

### O2 shared-legality correction

The legacy ability-first presenter and complete-intent offer path now call `CombatResolver.move_rejection_reason()`, which delegates to the resolver's shared `_prepare_move()` legality path. Effective resource cost, passive context, authored move restrictions, target validation, and character-run requirements therefore use one authoritative rule implementation. The regression `test_legacy_and_complete_intents_share_passive_adjusted_move_eligibility` proves that Azhvielle's passive-adjusted Gravemantle cost is offered and spent consistently through both interaction paths. No damage, cost, passive, or other combat balance values were changed.

### O3 public contracts and ownership

| Contract | O3 behavior |
| --- | --- |
| `get_battle_eligibility(battle)` | Adds an authoritative `BattleInitiativeProjection`, stable combatant-state snapshots, typed active `StatusKind` and `CombatEffectType` projections, and the current Momentum position plus the independent enabled flag. Super availability remains the separate `super_activation_offered` gate. |
| `submit_battle_intent(battle, intent)` | Returns an accepted action's transient `BattleResultBatch`, ordered by authoritative event sequence and keyed by stable battle, batch, actor, and target instance identities. Rejected intents do not return a batch. |
| `submit_session_battle_intent(session, intent)` | Preserves the existing session settlement boundary; materializes the result batch after the action and any existing completion settlement attempt, without creating a second settlement owner. |
| Browser bridge | Projects eligibility and the operation result batch through the existing Python boundary. JavaScript does not calculate combat outcomes or initiative. |

`BattleResultEvent` carries typed `CombatOutcome` values, resource deltas, action identity, accepted/hit/critical data, status applications, and initiative-order identities where applicable. State projections provide the current resources, typed active statuses, and typed active combat effects for refresh reconciliation. Actor/target references inside existing outcome values are interpreted against the enclosing event's stable actor/target instance IDs.

Result capture is transient and allocated only when a complete-intent operation is accepted. Each accepted action replaces the previous in-battle batch; the engine does not retain an unbounded playback history. `BattlePresentationSession` continues to own its independently bounded display log. Neither result batches nor operation identities are persisted, and no save schema changed. Legacy commands retain their established behavior and do not incur result-batch capture.

The implementation is in `root/src/app/combat/battle_results.py`, `battle.py`, `battle_operations.py`, `resolver.py`, and `root/src/app/game/battle_session_operations.py`, with projection changes in `root/src/app/browser/projection.py` and `root/web/python/dd_bridge.py`. The browser runtime package now contains **390** files, including the O3 result module.

### Local qualification

- Root suite: **3,155 passed**.
- Web suite: **101 passed**.
- Focused combat, snapshot, portability/dataclass, and browser bridge set: **137 passed**.
- Authored content: valid (30 enemies, 4 weapons, 4 Drifters, 75 encounters, 7 routes, 3 recruitment events).
- Python compilation: passed.
- Browser site build: passed, **390 runtime files**.
- Cumulative Playwright browser smoke: passed, including `O2_BROWSER|COMPLETE_INTENT_TARGET_FIRST|PASS`, `O2_BROWSER|ABILITY_FIRST_COMPAT|PASS`, and O1 recovery plus campaign qualification markers.
- Pinned runtime matrix: MicroPython v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`; native CPython, forced-overlay CPython and semantic parity passed; 1488 KiB stable **3/3**; 1216 KiB expected memory-limit **3/3**. Heap thresholds were unchanged. The matrix reports profile outcomes; no new per-run peak-allocation or lowest-free-heap measurement is claimed.

O2's shared-legality correction and initial O3 implementation are qualified at exact implementation commit `16092783263fa33861f190bed56e5db155d8148a`. Hosted Tests, including the Profile Service (PostgreSQL), migration-from-zero, and Alembic parity jobs, passed in [run 48232726774](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48232726774). The rolling engine export passed in [run 48232726796](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48232726796). The later O3 action-identity correction is included in the accepted O3 baseline at `8ac583b9c8fad70b5803202848af9adf77163560`; the owner accepted and closed O3. O4/O5 are closed as recorded in Section 16; O6 is authorized and underway, while O7-O9 and G2 remain unauthorized.

## 15. O3 action identity correction and O4 route lifecycle

### O3 correction

Combat result batches now retain the authored move key independently from its resolved display name. When Lightning Palm resolves as Lightning Storm, the event still identifies `Lightning Palm` as its authored `action_key`, exposes `Lightning Storm` as `action_name`, and attributes the spent resource and negative Mana delta to the authored move. The focused regression verifies the Python result batch and browser projection. Combat mechanics, move costs and balance are unchanged.

### O4 public operation boundaries

`OverworldSession` exposes route and encounter eligibility queries, route launch, encounter entry and retry, Rest resolution, early extraction, extraction settlement, and route-clear finalization. These operations derive eligibility from `route_run_policy.py`, `PartyState`, `OverworldState`, route content and existing progression services; they do not require the current presentation screen. Existing `submit()` actions remain compatibility adapters and delegate to the same operations.

`OverworldSession` owns read-only encounter and Rest eligibility queries, derived from the active route, cursor, phase and resolved-Rest state in `OverworldState` plus the route policy and domain checks. `route_launch.py` owns the shared route-start eligibility query and candidate preparation. `RouteSettlementWorkflow` prepares route-specific Rest-fallback and Hub-return candidates while `OverworldSession` retains orchestration, save-before-publish and user-facing session state. A rejected launch remains distinct from a failed save so established notices and rollback behavior are preserved.

Route policies remain distinct: Rest recovery remains live-only; fallback saves and extraction preserve the existing route checkpoint and payout behavior; launches remain candidate-based and publish only after durable save; route-clear finalizers retain their pending-transaction retry behavior. Internal `HubEconomyState` clones share the backing snapshot; a write first detaches the top-level mapping, while a mutable nested collection is copied only before that collection is changed. Public snapshots and reconstruction remain detached. This avoids deep-copying unrelated vendor-stock, component, and buyback trees during settlement while preserving candidate rollback isolation. No save schema, reward, RNG rule, checkpoint contract, or route content changed. Terminal and browser inputs continue through the same compatibility actions; future clients may call the renderer-neutral operations directly.

### Local qualification

- Root suite: **3,166 passed**.
- Web suite: **101 passed**.
- Focused O3/O4, route, and Hub economy clone-isolation regressions: **231 passed**.
- Authored content validation and Python compilation: passed.
- Browser build: passed, **390 runtime files**.
- Full Playwright smoke: passed, including O1 settlement recovery, O2 complete-intent/ability-first markers, the O3 result projection, and campaign journeys through Floor V.
- Pinned runtime matrix: MicroPython v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`; native CPython, forced-overlay CPython and semantic parity passed; 1488 KiB stable **3/3**; 1216 KiB expected memory-limit **3/3**. No heap threshold change.

O3 was accepted and closed by the owner. O4's Rest-eligibility correction is closed. O5 implementation `8df56acde0e62bd04b139dbe102332dccea23ab2` passed exact-SHA hosted qualification and was accepted and closed by the owner. Tests run [48332978185](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48332978185) passed the root and web suites, browser build and cumulative Playwright smoke; Profile Service/PostgreSQL tests, migration-from-zero, compilation and Alembic parity also passed. The rolling engine export passed at [48332978212](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48332978212). O6 is authorized; O7-O9 and G2 remain unauthorized.

## 16. O4 Rest Correction and O5 Operations

### O4 Rest eligibility correction

`OverworldSession.rest_availability()` now validates the current Rest against the active route's authored nodes and rejects already-resolved rests, an active battle, retained battle settlement, and pending Floor II-V route settlements. Recovery and continuation require either the established Surface `OUTSIDE` state or an active outing whose run route matches the active route; the legacy Floor I no-run-ID compatibility case is retained. Extraction additionally requires an extraction-capable route policy, the `OUTING` phase, and a matching route/run identity. Existing Surface recovery/continuation behavior, Floor II helper selection, and route-specific fallback/checkpoint policies remain unchanged.

Focused tests cover Surface Rest behavior in the existing session suite, recovery/continuation rejection during extraction without state mutation, active-battle rejection, and a Rest cursor inconsistent with the active route. The correction adds no saved state or schema change.

### O5 operation boundaries

`PartyState` remains the authoritative party aggregate. Three renderer-neutral modules expose direct operations while delegating decisions to existing domain owners:

| Module | Public operations and owner |
| --- | --- |
| `root/src/app/game/party_operations.py` | `party_roster`, `recruitment_offer`, `recruit_drifter`, and `select_active_party`. Roster returns recruited IDs, active IDs, bench IDs, and temporary Floor II helper ID. Offers return event ID, candidates, cost, and affordability. Recruitment returns status (`recruited`, `unavailable`, `insufficient_gold`, or `save_failed`), resulting/preserved state, event, and Drifter ID. It recomputes eligibility and candidate identity; tutorial recruitment retains its established live transition, while save-required Hub/Floor II recruitment prepares a candidate, saves, then returns the publishable state. |
| `root/src/app/game/character_operations.py` | Exact-Drifter stat increase, skill purchase, normal-move equip, and respec preview/execution. Advancement remains owned by `PlayerState`; respec delegates to `RespecService` and its existing candidate-save transaction. |
| `root/src/app/game/inventory_operations.py` | Quantity-based carried-supply load/unload delegate to the existing `HubEconomyService` and return its existing `HubEconomyResult`; carried-consumable eligibility and use delegate to `PartyState`. Use returns `(success, item_id, target_drifter_id, restored_amount, unavailable_reason)`. No legacy buy/sell route was removed or rerouted. |

The session remains a compatibility adapter and imports the character/inventory operation modules only at their action boundaries. Recruitment/roster operations are loaded with the session to avoid a late runtime import during the tutorial path. View-derived choice lists remain presentation; operations revalidate exact IDs and current domain state. The shared consumable eligibility query is also used by inventory presentation, so display and execution use the same `PartyState` rules. Character operations return existing domain results; no extra persistent result objects or state owners were added.

Temporary helpers are reported separately from permanent recruited identities and cannot be selected as roster members or consumable targets. Existing active-pair rules, exact Drifter targeting, Growth Point and skill validation, save-before-publish recruitment behavior, carry capacity, quantity checks, and consumable effects remain authoritative. No save schema, balance value, reward, or transaction sequence changed.

### Local qualification

- Focused O4/O5, session, PartyState, dataclass/portability, and browser-build contract tests: **133 passed**.
- Full root suite: **3,185 passed**.
- Web suite: **101 passed**.
- Authored content validation: passed (30 enemies, 4 weapons, 4 Drifters, 75 encounters, 7 routes, 3 recruitment events).
- Python compilation: passed.
- Browser build: passed with **393 runtime files**, including all three operation modules.
- Cumulative Playwright smoke: passed, including O1 recovery, O2 intent compatibility, campaign journeys through Floor V, O5 recruitment/advancement/supply journeys, and all existing M6.5-M8 qualification markers.
- Pinned MicroPython v1.29.0 identity: **488,960 bytes**, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. Native CPython, forced-overlay CPython, and semantic parity passed; **1488 KiB stable 3/3** and **1216 KiB expected memory limit 3/3**. No threshold was changed. No additional per-run peak/free-heap measurements are claimed.

Exact-SHA qualification for O4/O5 implementation `8df56acde0e62bd04b139dbe102332dccea23ab2` passed. Hosted run [48332978185](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48332978185) passed 3,185 root tests, 101 web tests, content validation, compilation, browser build and cumulative Playwright smoke; its Profile Service job passed 57 tests, PostgreSQL integration, migration-from-zero and Alembic parity. Rolling export [48332978212](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48332978212) passed. O4 and O5 are accepted and closed. O6 is authorized; O7-O9 and G2 remain unauthorized.

## 17. O6 Equipment, Crafting and Hub Operations

O6 keeps the existing domain services as the operation owners. Read-only vendor and weapon-progression previews are shared by presentation and execution, while exact item, equipment-instance, Drifter, component, sale, and transaction-sequence values are passed to those services rather than selected from rendered rows. Hub workflows remain compatibility adapters for terminal and browser commands; navigation selects the appropriate vendor context but does not decide offer eligibility, resources, component compatibility, or equipment ownership.

Armor progression and Alchemist actions continue to use their existing preview/confirmation and candidate-save boundaries. Vendor purchases, sales, buybacks, component installation, crafting and weapon actions retain transaction-sequence checks and save-before-publish behavior. Legacy Hub Inventory load/unload and legacy buy/sell behavior remain unchanged. No save schema, authored value, progression rule or client-side gameplay authority is added.

O6 implementation `d99af761a949aa640835e5f814102c78bf95dbdc` is closed. Exact-SHA hosted Tests and Profile Service qualification passed in [run 48429854293](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48429854293); the rolling engine export passed in [run 48429854303](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48429854303). Its pinned-runtime comparison and stabilization are recorded below and in `docs/probe.md`. O7 implementation and cumulative qualification are recorded in Section 18. O8 implementation and local qualification are recorded in Section 19; exact-SHA hosted qualification remains required for its pushed candidate. O9 and G2 have not started.

### O6 Portable Runtime Comparison and Stabilization

The qualified O5 implementation `8df56acde0e62bd04b139dbe102332dccea23ab2` and O6 candidates were compared with the same MicroPython v1.29.0 Windows executable, 1488/1216 KiB probe profiles, source probe, and local runtime environment. The executable identity was MicroPython v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.

O5's 1488 KiB stable runs had reported lowest-free-heap observations from 96,848 to 98,224 bytes. The initial O6 implementation `f305d09` exposed a regression: its first recorded failure occurred at `M4B_PRE_BOSS_REST`, raising `MemoryError` while allocating 584 bytes, with approximately 127,200 bytes free and 1,361,568 bytes allocated. Supplemental diagnostics also located pressure during `M6_PASSIVE_TRAINING_LIFECYCLE` when the passive-training service path was imported. The failures were engine memory pressure, not executable identity or environment failures.

The source comparison identified avoidable eager imports and retained preview/workflow objects in the Hub/session path. Session construction eagerly imported and instantiated `HubWorkflow` and `EquipmentWorkflow`; route-only party-target selection also touched the equipment workflow. Presenter initialization eagerly retained `HubViewBuilder`, whose module imported Hub vendor and weapon-progression services. O6 stabilization defers those imports and instances until their relevant Hub/equipment operations are used, and avoids constructing Hub projections on unrelated screens. It does not change the shared validation or transaction owners.

An intermediate diagnostic run after the primary deferrals, but before the final helper-import deferrals, recorded lowest-free observations of 101,904, 103,632 and 103,248 bytes at 1488 KiB. These are intermediate measurements, not final-candidate telemetry. The final O6 candidate `d99af761a949aa640835e5f814102c78bf95dbdc` completed the formal matrix: 1488 KiB stable 3/3 and 1216 KiB expected memory limit 3/3, with native/forced-overlay CPython and semantic parity passing. The formal matrix did not capture per-run free-heap values, so none are claimed for the final O6 candidate. Thresholds were unchanged.

## 18. O7 Expeditions, Discoveries, Story and Progression

O7 uses the existing operation owners rather than introducing an operation registry or parallel state. `ExpeditionService` remains the authority for assignment launch, frozen outcomes, timer settlement and claims. `eligible_expedition_destinations` in `expedition_state.py` is now the shared read-only destination projection used by both the service and presentation; the Hub session checks the public expedition-unlock predicate. Existing category eligibility, energy accounting, deployment restrictions and transaction sequences remain in place.

Permanent-discovery operations now expose a pure current-node source/search offer, authoritative search execution through `RunEventService`, active-target eligibility, and atomic reward claims through `PermanentDiscoveryService`. A claim requires persisted successful-discovery evidence and the exact active Drifter target. Save-before-publish, retry, Intuition/search semantics, one-time rewards and existing world-state ownership are retained. The discovery claim owner now enforces the successful-search precondition instead of relying solely on the workflow's rendered screen.

Character-story eligibility is split into a screen-independent state query and a screen-filtered presentation adapter. `complete_m8_story_scene` validates authored scene/choice IDs and current campaign prerequisites, writes StoryState decisions/completion and the Archive Memory knowledge fact on a candidate, and saves before publication. No save schema, new generic knowledge store, or client-owned progression rule is introduced. Existing route-entry, expedition-claim and story-completion owners continue to produce knowledge transitions.

O7 local qualification passed: 3,197 root tests, 101 web tests, authored-content validation, Python compilation, a 393-file browser build and cumulative Playwright smoke. The smoke retained the existing campaign journeys and reached the terminal completion markers. The pinned MicroPython matrix on the O7 runtime passed native CPython 3.14.6, forced-overlay CPython, MicroPython v1.29.0, semantic parity, 1488 KiB stable 3/3 and 1216 KiB expected memory limit 3/3. The same executable identity and unchanged thresholds apply. The formal matrix did not capture per-run heap telemetry. O7 was accepted and closed at `fa84c3508a03072c355f0414769a5df79906765f`; O8 is separately authorized and its implementation evidence is recorded in Section 19.

## 19. O8 Persistence Boundary and Client Adapters

O8 preserves Python as the authority for overworld eligibility, execution, settlement and recovery. Terminal and browser inputs continue through the shared `OverworldSession` operation boundary; compatibility translators remain at the client edges. Route and encounter availability now reject operations during an active battle, retained-battle persistence recovery, or pending route settlement. Submission permits only the matching route finalizer while settlement is pending, and extraction/route completion revalidate lifecycle state before changing or saving it. The presenter exposes only the valid finalizer in each pending-settlement state. No save schema, transaction sequence, combat result-batch format, autosave policy or parallel state owner was introduced.

O8 regression coverage verifies that active-combat extraction is rejected without state or persistence mutation; pending route settlement exposes only its authoritative finalizer; unrelated commands, launches, extraction and mismatched finalizers are rejected without navigation or save changes; and terminal/browser translators produce equivalent authoritative inputs. Existing browser qualification continues to exercise O1 settlement-view refresh purity, retained battle failure/retry, authoritative result-to-overworld transitions and semantic round trips. Existing campaign, save/reload and recovery contracts remain in the cumulative qualification set.

O8 was accepted and closed at `dcc58a489a2b5daebf8b529ab26883ed71f2eb8c`. Exact-SHA hosted Tests/Profile Service qualification passed in [run 48460844634](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48460844634), and the rolling engine export passed in [run 48460844670](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48460844670). The local O8 qualification, including 3,198 root tests, 102 web tests and the pinned-runtime matrix, remains recorded above and in `docs/probe.md`.

## 20. O9 Integrated Qualification

### Final operation inventory disposition

The following crosswalk reconciles every capability in Section 4 against the O0-O8 architecture. The domain/state owner remains authoritative; an exposed operation does not introduce a second owner. Session methods retained for compatibility are adapters/orchestration paths, not a competing gameplay rule set.

Application module names below are relative to `root/src/app/`; test names are relative to `root/tests/` unless stated otherwise.

| Section 4 capability | Final owner and operation boundary | O9 evidence |
| --- | --- | --- |
| New game, startup and tutorial | `new_game.py`, `OverworldSession`, `PartyState`; explicit lifecycle entry points with tutorial settlement retained by the session. | `test_floor_one_run.py`, `test_m11_surface_routes.py`; full browser startup, save/reload and O1 recovery smoke. |
| Recruitment and party composition | `PartyState` plus `party_operations.py` and `recruitment.py`; exact roster identity and deployment restrictions remain authoritative. | `test_party_operations.py`, `test_party_state.py`, `test_recruitment_event_content.py`; browser empty-selection recovery. |
| World, region and route discovery | `WorldState`, `region_progression.py`, `route_launch.py`; destination eligibility and transition checks are Python-owned. | `test_region_progression.py`, `test_region_portal.py`, `test_route_launch.py`; browser portal/backward-travel journey. |
| Route entry, cursor, Rest and extraction | `route_launch.py`, `route_run_policy.py`, `overworld_route_settlement.py` and session orchestration; route-specific policy is retained. | `test_route_operations.py`, `test_route_lifecycle_characterization.py`, Floor I-IV/V session suites; all six historical snapshot digests. |
| Encounter creation and battle lifecycle | `Battle`, `battle_session_operations.py` and `OverworldSession`; the engine owns initialization, automatic progression, settlement and recovery. | `test_battle_operations.py`, `test_runtime_battle.py`, `test_session_persistence_boundary.py`; browser result-to-overworld and retained-battle retry. |
| Combat commands and target/ability eligibility | `battle_operations.py` and `Battle` provide authoritative offers and complete intents; legacy staged submission remains a compatibility adapter. | `test_battle_operations.py`, `test_battle_targeting.py`, `test_battle_interaction.py`; target-first/ability-first and stale/invalid intent coverage. |
| Combat math, moves, effects, statuses, defense, Momentum and Super | `CombatResolver`, `CombatState`, status/effect modules and `PartyState` remain the only rule owners; the resolver stays internal. | `test_combat_resolver.py`, `test_combat_state.py`, `test_battle_turn_sequence.py`; M7 browser Momentum projection marker. |
| Battle inventory and consumable use | `battle_item_interactions.py`, `InventoryActionResolver`, and inventory operations; quantity, targeting and costs remain validated centrally. | `test_battle_item_interactions.py`, `test_inventory_action_resolver.py`, `test_inventory.py`; browser consumable-targeting flow. |
| Combat results, initiative and playback data | `battle_results.py`, `Battle` and `BattlePresentationSession`; ordered authoritative results are distinct from bounded display logs. | `test_move_result.py`, `test_battle_presentation_session.py`, battle operation tests; browser `RESULT_TO_OVERWORLD` marker. |
| Run rewards and first-clear evidence | `RunEventService`, `run_event_validation.py` and `PartyState`; authored IDs, route scope and idempotency remain enforced. | `test_run_event_validation_ownership.py`, Floor IV/V session and reward suites; campaign/browser boss-clear journeys. |
| Defeat, escape, return and settlement recovery | Session finalizers, `overworld_route_settlement.py`, route policies and `SaveCoordinator`; durable fallback, candidate publication and retained-battle retry remain distinct. | `test_session_persistence_boundary.py`, `test_floor_one_run.py`, Floor III-V suites; O1 failed-save/retry browser journey. |
| Rest and supply packing/unpacking | Route-specific Rest operations, `HubEconomyService` and `PartyState`; no universal Rest or save policy. | `test_route_operations.py`, `test_overworld_session.py`, `test_hub_economy.py`; Floor III Rest reload and finite-pack browser checks. |
| Character stats, skills, loadouts and respec | `PlayerState`, `AdvancementState`, `character_operations.py` and `RespecService`; progression formulas and ownership are unchanged. | `test_character_state.py`, `test_advancement.py`, `test_respec.py`; browser advancement save/reload. |
| Equipment, armor, modifiers and inventory ownership | `EquipmentService`, armor progression/generation and `PartyState` instances; exact equipment identity and target are required. | `test_equipment_service.py`, `test_equipment_inventory.py`; browser armor/equipment persistence journeys. |
| Signature weapons, component crafting, dismantling and upgrades | `WeaponProgressionService`, weapon state and existing vendor services; identity, costs and stock rules remain canonical. | `test_weapon_progression.py`, `test_weapon.py`, `test_weapon_content.py`; browser Blacksmith/component journey. |
| Merchant, Blacksmith, Enchanter, Alchemist commerce | `HubVendorService`, `HubEconomyService` and `OverworldHubWorkflow`; finite stock, sequence and buyback authority remain in services. | `test_hub_vendor.py`, `test_hub_economy.py`; browser vendor and finite inventory flows. |
| Consumable Alchemy and profession progress | `AlchemyService`, `AlchemistService` and party-owned profession state; preview and execution use the same recipe authority. | `test_alchemy_progression.py`, `test_alchemist.py`; browser recipe and Mana Potion flows. |
| Expeditions | `ExpeditionService` and `ExpeditionState`; launch, clocks, frozen outcome, settlement and claim retain their established transaction boundaries. | `test_expeditions.py`, `test_m8_expeditions.py`; browser Floor IV report launch, claim, reload and duplicate prevention. |
| Permanent discoveries, story scenes and knowledge | `PermanentDiscoveryService`, `character_stories.py`, `StoryState` and `WorldState`; search/claim and scene decisions remain separately owned. | `test_permanent_discovery.py`, `test_m86_character_stories.py`, `test_story_state.py`; browser discovery and Echo completion/reload markers. |
| Authored routes, encounters, moves, enemies and rewards | `content/` specs and generated catalog; O9 makes no content or numerical changes. | Content validation: 30 enemies, 4 weapons, 4 Drifters, 75 encounters, 7 routes and 3 recruitment events. |
| Save/load, migration and optional synchronization | `SaveCoordinator`, save document/envelope, `SavePort` and profile service; historical validation and local-save contract are unchanged. | Save/migration regression suites; hosted Profile Service, PostgreSQL, migration-from-zero and Alembic parity required on exact SHA. |
| Terminal adapter | Terminal input translators, UI, renderers and battle UI; translation/rendering remain client-owned, authority remains in Python. | `test_terminal_overworld_architecture.py`, terminal UI suites; full root tests and terminal/browser semantic smoke. |
| Browser adapter | `BrowserRuntime`, bridge command decode/projection and JavaScript rendering; no client-side gameplay authority. | Browser bridge/build contract tests and full Playwright smoke, including settlement recovery and progression journeys. |

### Integrated journeys and preservation checks

Using the current O8 runtime with the approved `b2_3g_reference` diagnostic policy, fixed seed `20261201` and isolated temporary profile storage, all four starting Drifters reached the Hub and could afford and complete the first recruitment transaction: Branoc/Azhvielle, Azhvielle/Zhaivra, Zhaivra/Joruun and Joruun/Branoc. Branoc's journey continued through Floors I-V and the Region 2 unlock, completing eight battle attempts. The other three journeys continued through the opening Floor I segment; they are not represented as full-campaign completions. The diagnostic policy was restored after each journey. Existing suite coverage exercises legal active/bench configurations, temporary helpers, the paired approach and four-Drifter reunion, and route-specific success, defeat, extraction, retry and save-failure policies.

The six historical route snapshot digests remain unchanged: `test_route_lifecycle_characterization.py` passed all 8 tests. No runtime, authored content, balance, save schema, assets or unrelated files changed in this O9 qualification record.

### Local qualification

| Check | Result |
| --- | --- |
| Root regression suite | `python -m pytest`: 3,198 passed. |
| Web tests | `python -m pytest web_tests`: 102 passed. |
| Route snapshot characterization | `pytest tests/test_route_lifecycle_characterization.py -q`: 8 passed; six historical digests retained. |
| Authored content | `python -m tools.validate_content`: valid; 30 enemies, 4 weapons, 4 Drifters, 75 encounters, 7 routes, 3 recruitment events. |
| Compilation | `python -m compileall -q src tests web_tests tools`: passed. |
| Browser build | `python tools/build_browser_site.py --output web/dist`: passed, 393 runtime files. |
| Playwright | `node web_tests/browser_smoke.mjs http://127.0.0.1:8765`: passed; cumulative terminal/browser journeys and O1 recovery marker passed. |
| Profile Service local suite | 38 passed, 19 skipped because the dedicated `PROFILE_API_TEST_DATABASE_URL` / `PROFILE_API_MIGRATION_TEST_DATABASE_URL` PostgreSQL test URLs are not configured; skipped tests are not counted as qualified. |
| Pinned runtime | Exact executable and full matrix are recorded in `docs/probe.md`; two full project-venv runs passed. One preliminary invocation through the bundled workspace Python launcher reported a MemoryError during M6 passive-training snapshot construction; it was retained as a diagnostic, not counted as a qualification pass. |

The exact-SHA hosted Tests/Profile Service job passed 3,198 root tests, 102 web tests, browser smoke and 57 service tests, including PostgreSQL integration, migration-from-zero and Alembic parity in [run 48470621123](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621123). The rolling export passed in [run 48470621335](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621335). Both runs checked out candidate `6d78dbc4eb60f9f3af6bf6977eca7ffed170f294`; the owner accepted and closed O9 at qualified reference `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`. The engine operation surface is ready for graphical integration. G2 remains separately governed and unstarted; standalone engine extraction and unrelated refactoring are not authorized. Historical qualification evidence, route digests, runtime thresholds and the documented local qualification limitations above are preserved.
