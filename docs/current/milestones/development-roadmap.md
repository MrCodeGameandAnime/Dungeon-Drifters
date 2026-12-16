# Development Roadmap

**Current status:** Updated 2026-12-14. M1-M8 are closed and sealed; R0-R12 is sealed. Operations Architecture O0-O9 are accepted and closed at qualified reference `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`. O9 exact-SHA hosted Tests/Profile Service [48470621123](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621123) and rolling export [48470621335](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621335) passed; the detailed qualification record and limitations are retained below and in `docs/probe.md`. B1 remains sealed. B2.5 was accepted and B2 is CLOSED; its existing production balance configuration is accepted for V1.0. The separate Crafting Progression Balance Review is deferred from M9. M9 Gate 0 scope is reconciled and frozen: the Pyodide release includes the graphical Approach through first Hub arrival, excludes graphical Hub and later graphic-campaign coverage, preserves Classic/full-campaign functionality, and retains the B2 balance. M9 remains OPEN for release qualification; the [M9 plan](m9-release-qualification.md) and [evidence ledger](m9-release-evidence-ledger.md) record the scope and remaining gates.

**Historical planning baseline:** The inventory and sequencing notes below were drafted against `hub` at `8099b895f0d6f2e7d0415909d3d98e83216a2f0f` on 2026-10-29. They are retained as planning history, not as a description of the current implementation. Current behavior and closed contracts are owned by the linked milestone records and `docs/probe.md`.

**Goal:** Keep the accepted gameplay roadmap, future work, and independent website lane distinguishable. Preserve sealed B1 and the owner-accepted B2 balance; B2 is closed. Keep the Crafting Progression Balance Review separate and deferred from M9. M9 qualifies the existing Pyodide release path with graphical coverage through the Dungeon Approach and first Hub arrival; it does not require graphical Hub or later campaign work. The final candidate is coordinated with Graphics X after the Approach is complete. R0-R12 remains sealed. O0-O9 is accepted and closed; the engine operation surface is ready for graphical integration. Do not begin standalone engine extraction or unrelated refactoring.

**Architecture:** Preserve the Python-authoritative domain, shared session/presenter contracts, content catalog, and persistence boundaries. Terminal and browser consume the same legal actions. Do not replace the save architecture or signature-weapon ownership model.

## Current Milestone Status

| Milestone | Current status | Authority |
| --- | --- | --- |
| M1-M6.5 | Closed and sealed | Their current milestone records and exact-SHA qualification history |
| M7 | Closed and sealed | [M7 Momentum](m7-momentum.md) |
| M8 | Closed and sealed; owner acceptance recorded | [M8 region and content loop](m8-region-content-loop.md), final record `745ea4fd91f1affeb5ee2d7c6b11afc1ebfca747`, hosted run [46138482393](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46138482393) |
| R0-R12 architectural refinement | Closed and accepted | `0ca551a281d4a7a0f5d58908ffeb80227be9f3ad`; hosted CI [46296216765](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46296216765) |
| Operations Architecture O0-O9 | Accepted and closed at qualified reference `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`. O9 exact-SHA Tests/Profile Service [48470621123](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621123) and rolling export [48470621335](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48470621335) passed; preserved details and limitations are in the [Operations Architecture Roadmap](../operations-architecture-roadmap.md) and `docs/probe.md`. The engine operation surface is ready for graphical integration; G2 is separately governed and unstarted. Standalone engine extraction is not authorized. | [Operations Architecture Roadmap](../operations-architecture-roadmap.md) |
| B1 Enemy Roster and Encounters | CLOSED AND SEALED at `0ec9ac9`; owner acceptance recorded | [B1 Enemy Roster and Encounter](b1-enemy-roster-and-encounters.md); exact-SHA CI and approved runtime profile recorded there |
| B2.1-B2.4A Balance and campaign qualification | Measurement and integrated qualification complete; B2.5 accepted; B2 CLOSED and production configuration accepted for V1.0 | [B2 Integrated Campaign Balance](b2-integrated-campaign-balance.md); [B2.4 evidence archive](b2-4-integrated-campaign-qualification.json.gz); B2.4A exact-SHA hosted run [47405657632](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47405657632), export [47405657365](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47405657365) |
| Crafting Progression Balance Review | Deferred from M9; remains an outstanding independent balance campaign and does not reopen B2 | [Crafting Progression Balance Review](../../future/crafting-progression-balance.md) |
| M9 | OPEN — Gate 0 scope reconciled and frozen. Pyodide release includes the graphical Approach through first Hub arrival; graphical Hub/later campaign are excluded. Crafting balance deferred; B2 values retained. | [M9 release qualification](m9-release-qualification.md) and [release evidence ledger](m9-release-evidence-ledger.md); final candidate qualification remains |

The B0 preliminary balance snapshot and all existing timestamped probe outputs
are historical reference material. Preserve them unchanged; use new run IDs and
the campaign capture tool for future campaign observations.

## Scope And Sources

Explicit exclusions: `docs/future/longterm.md` and everything under `docs/future/exe/`. No executable distribution work belongs to this roadmap.

| Included source | Delivery owner in this roadmap |
| --- | --- |
| [Party and Expedition Core Loop](../../future/party-and-expedition-core-loop.md) | M1 roster architecture and staged recruitment, M6 expeditions, M8 regions/story/later full-party bosses |
| [Dungeon Progression, Difficulty, and Economy](../../future/dungeon-progression-difficulty-and-economy.md) | M2 supplies/extraction, M4 pressure, M5 equipment, M6 energy, M6.5 vendor ownership plus persistent professions, affix discovery, and finite vendor inventory, M8 content, M9 verification of the accepted non-Crafting baseline |
| [Character Growth and Stat Scaling](../../future/character-growth-and-stat-scaling.md) | M3 advancement, M7 Momentum interaction, M8 permanent discoveries; M9 preserves the B2-accepted baseline |
| [Enemy Archetypes, Scaling, and Capability Progression](../../future/enemy-archetypes-scaling-and-capability-progression.md) | M4 enemy systems, M8 encounters/bosses/visual content |
| [Momentum](../../future/momentum.md) | M7 temporary combat mechanic |
| [Armor](../../future/armor.md) | M5 armor/accessories/ownership/upgrade loop |
| [Website Profile Report](../../future/website-profile-report.md) | W1 independent website delivery and measurement lane |

The website report is a September measurement, not a current performance result. Armor is included because it is present locally, regardless of its current Git tracking status.

## Historical Implementation Snapshot (2026-10-29)

The following observations describe the old `hub` baseline above. They are not
current implementation facts and must not be used to reopen sealed milestones
or plan work without checking the current source and closure records.

| Area | Already present | Remaining distinction |
| --- | --- | --- |
| Character progression | Six stats, stat caps, levels, XP curve, three Growth Points per level, stat spending, automatic HP/mana growth | Do not reimplement these as future tasks. Current code caps level at 250; changing that requires a deliberate decision. |
| Scaling | Piecewise HP/mana and output curves in `player/scaling.py`; resolver uses Strength/Dexterity/Intelligence output, Strength negation, Dexterity accuracy/dodge, Intuition critical/Super bonuses | Special-potency, discovery, and secured-XP helpers exist without gameplay callers found. Separate damage components are not equivalent to the current single move power and averaged scaling bonuses. |
| Hub and dungeon | First companion recruitment, two-person combat, tutorial extraction, Floor I, rests, reward banking, replay XP reduction, death return | `PartyState` still explicitly requires the tutorial pair. It is not a permanent selectable four-person roster yet. |
| Weapons | Craft-and-install, per-Drifter slot progress, quality gates, Tier V machinery, shared materials/Crafting, salvage and persistence | Later-floor component content is not yet authored; do not rebuild the generic system. |
| Enemies | Authored rank/role/behavior/capabilities, five archetypes, structured moves, XP/gold and item drops | Authored enemy tiers currently accept only `(0,)`. Move selection is uniform among affordable moves; party targeting chooses a living Drifter randomly. |
| Inventory | Shared item stacks and inspection; character-owned ingredient preparation/infusion recipes | This is not a full shop, general Alchemy system, or persistent armor-instance inventory. |
| Saves and clients | Established snapshots, validated save documents, profile storage/sync, terminal/browser presentation | New state needs deliberate migrations and adapter parity, not another save representation. |

Relevant existing files include:

- `root/src/app/game/party_state.py`, `overworld_state.py`, and `overworld_session.py`.
- `root/src/app/player/player_state.py`, `progression.py`, `scaling.py`, `run_items.py`, and `inventory_action.py`.
- `root/src/app/combat/battle.py`, `resolver.py`, `move.py`, and `combat_state.py`.
- `root/src/app/content/enemy_spec.py`, authored enemies/routes, and the generated catalog.
- `root/src/app/game/weapon_progression.py` and the existing signature-weapon state/content contracts.
- `root/src/app/presentation/overworld_models.py`, `overworld_presenter.py`, terminal UI, and `root/web/`.

## Historical Sequencing Recommendation

Build playable systems in dependency order, using Floor I as the initial proving ground:

```text
M0 baseline/decisions
  -> M1 permanent roster architecture and staged recruitment support
  -> M2 preparation, supplies, and escape tools
  -> M3 remaining character advancement
  -> M4 enemy progression and dungeon pressure
  -> M5 persistent armor and accessories
  -> Floor 3 full-roster boss gate
  -> M6 expeditions on already-completed floors and the two-plus-two loop
  -> M6.5 Hub vendor specialization (persistent Hub professions, affix knowledge, and finite stock; no M7-M9 dependency)
  -> M7 Momentum
  -> M8 complete region loop and staged later-floor content
  -> M9 release qualification against the owner-accepted B2 balance; separate Crafting progression review remains deferred

W1 website improvements: independent lane, scheduled between gameplay milestones
Commercial/optional extensions: explicitly deferred from V1.0 under M9; no hidden prerequisites
```

This favors a functioning game after every milestone. Building every generic subsystem first would delay playable feedback; finishing one entire design document at a time would duplicate shared inventory, rewards, and roster work. Neither is recommended.

Do not wait until M8 to play new encounters: M4 should prove its systems with a small authored next-floor slice. M8 completes the integrated content rather than inventing every environment and story before the systems are exercised.

This sequence has since been delivered through M8. The M0-M8 sections below
preserve the original delivery context; they are not open implementation
checklists. Use each linked current milestone record for the accepted behavior
and its sealing evidence.


## Canonical Recruitment And Expedition Unlock Sequence

This roadmap must preserve the intended roster pacing:

```text
Game start
  -> D1

Floor 1
  -> recruit D2
  -> roster size 2

Floor 2
  -> choose D3 or D4 as the temporary Floor II boss helper
  -> defeat the boss with the active pair plus that helper
  -> return to the Hub
  -> independently unlock D3 and D4 recruitment for 65 gold each
  -> permanent recruits start at Level 1; replay if more gold is needed

Floor 3
  -> deploy the four permanent Drifters for the final boss
  -> first full four-Drifter boss battle
  -> M6 expeditions unlock after this existing clear/roster gate
  -> destination eligibility is limited to floors already completed

M6 loop
  -> choose an active pair and assign the other two
  -> target an eligible completed floor
  -> prove all six pair combinations without adding a Floor 4 route
```

M1 owns the roster architecture that makes this staged growth possible. It does not grant the full roster early. The Floor 3 full-party boss proves four-combatant party behavior before M6 introduces the two-plus-two expedition split. M6 does not require or author a Floor 4 proof route.


## M0 - Establish The Remaining Contract

**Deliverable:** A short accepted backlog distinguishing implemented behavior, missing behavior, prototypes, and optional examples.

- Preserve the sealed Hub/Floor I/weapon behavior as the regression baseline.
- Preserve the current roster pacing: D1 starts; D2 joins on Floor 1 for the existing 65 gold; after Floor II clear, D3 and D4 are independently recruitable at the Hub for 65 gold each and start at Level 1; Floor III culminates in the first full four-Drifter boss battle; M6 unlocks after that existing gate and can target only completed floors. The approved 2026-11-09 M4 revision supersedes the original M1-era D3-on-Floor-II / D4-on-Floor-III timing; the 2026-11-10 M6 correction supersedes Floor IV as an expedition prerequisite.
- Reconcile only explicitly stale statements when their owning milestone starts. Do not bulk-rewrite or delete future designs.
- Record these conflicts for resolution before their owning milestone, rather than changing behavior implicitly:
  - Existing rest extraction keeps 50% XP/gold and all items; the broad economy doc describes full normal extraction. Preserve the explicit Floor I rest rule unless separately changed (M2).
  - Ordinary floor encounters and earlier floor bosses use the currently legal active party. Floor 3 is the first planned full four-Drifter boss battle; later major dungeon/region bosses may reconverge all four. Do not turn every floor boss into a four-person fight (M4/M8).
  - M3 Gate 0 resolves move progression: preserve current and legacy kits; new GP-purchased normal/mana skills join the permanent per-Drifter move pool and can be equipped in four normal slots; the additional Super unlocks at Level 50 outside those slots. Flat prices are 1 GP per permanent stat, 2 GP per single-purchase passive skill, and 3 GP per active skill, with no premiums; exact effects remain open (M3).
  - Future equipment-expedition weapon rewards and component installation/removal services must not reintroduce random replacement signature weapons. The former M2/M6 prohibition on stackable signature parts remains the v0.7 baseline but is explicitly superseded by M6.5 Gate 0-1A **for uninstalled tradeable component stacks only**. Installed signature-weapon slots remain definition-based; this does not permit stacking entire signature weapons.
  - Hub return currently restores HP/mana. Persistent injuries, durability, and treatment are optional new systems, not permission to remove that recovery (M4/M8).
  - Armor ring/amulet language versus economy ring/pendant language needs one accessory-slot vocabulary (M5).
  - M6 expedition completion uses 20 minutes of real elapsed time; energy regenerates at one point per nine minutes. Neither gameplay-event repetition nor waiting commands author progress.
  - Website-report accessible-name recommendations conflict with an earlier user preference; obtain approval for that semantic change rather than silently treating the report as authorization (W1).

**Done when:** Each remaining requirement has a milestone and unresolved product choices are visible. No gameplay implementation is required for this gate.

## M1 - Permanent Roster And Hub Party Selection

**Depends on:** M0. **Recommended next implementation milestone.**

1. Preserve the existing Floor 1 recruitment of D2.
2. Build the permanent roster model so recruited and unrecruited Drifters are explicit. The model supports D2's existing Floor I recruitment and the M4-owned Hub recruitment of D3/D4 after Floor II clear. M1 does not author or grant future recruits.
3. Represent the permanent recruited roster separately from the active party, preserving exact Drifter identities, XP, equipment, weapon progress, and run-specific state.
4. Allow Hub selection only from currently recruited Drifters. Before four Drifters exist, permit only pairings that are actually possible from the recruited roster. Prevent duplicate assignments and mid-run roster substitution unless explicitly designed.
5. Make inspection, stat spending, weapon progression, and future equipment actions target any exact recruited roster member. Do not rely on lead/companion position as identity.
6. Migrate existing two-Drifter saves without losing progression, changing the current tutorial pair, or silently granting D3/D4.

**Proof:** Preserve the Floor 1 D1+D2 flow; prove recruited versus unrecruited state; save/reload without granting future Drifters; add later recruits through their approved Hub/floor events as that content is authored; verify exact Drifter state and participant-only rewards across currently legal pairings. M6 owns the cumulative live qualification of all six pairs after all four permanent recruits exist. Terminal and browser must offer the same legal choices.

**M1 entry decisions (historical):** Recruitment-event representation, lead identity versus active-slot identity, and whether any non-expedition Hub restrictions apply. The later M4 revision now governs D3/D4: both unlock as independent 65-gold Level 1 Hub recruits after Floor II clear. M1 supplies roster support only; M4 owns those offers and the Floor III full-party boss.

## M2 - Hub Preparation, Trading, And Escape Tools

**Depends on:** M1 roster architecture and exact-Drifter ownership; existing reward banking and shared inventory. M2 does not assume D3 or D4 are recruited; their offers unlock only after Floor II clear under the M4 contract.

1. Add authored buy/sell stock, prices, stock-unlock conditions, and atomic shared-gold transactions to the merchant. Reuse existing materials and progression services.
2. Distinguish secured Hub storage, carried supplies, and newly found unsecured loot. Preserve spent-supply outcomes through return, death, save, and load.
3. Add a narrow healing-potion loop with a carrying limit and explicit use/target rules.
4. Implement smoke-bomb encounter escape without falsely completing the encounter or duplicating rewards. Implement return-talisman extraction with the specified XP-only reward retention.
5. Keep authorized rest/boss exits and their existing payouts distinct from these escape methods. Run-ending transitions must respect existing no-rewind save invalidation.
6. Expand Alchemy as its own recipe/progression contract, building on existing infusion preparation rather than duplicating it. Author a small useful set of potions, arrow preparations, and intermediate ingredients before expanding the catalog.

**Proof:** Buy supplies -> allocate/use -> find loot -> rest/recover -> choose continue or extract -> bank the correct rewards -> sell/dismantle eligible items. Exercise death, smoke escape, talisman use, insufficient funds, full capacity, and reload with no duplicate spending or rewards.

**Decide at entry:** Shared versus per-Drifter carry capacity, supply-loss policy, item action costs/targets, smoke-bomb boss restrictions and post-escape location, talisman combat legality, and the first Alchemy contract. Prices/yields can use explicitly provisional authored defaults.

## M3 - Complete Character Advancement

**Depends on:** M1; existing scaling and secured-XP pipeline.

1. Audit existing curves/callers against the design and preserve working formulas. Add independently scaled physical/magical/elemental/alchemical damage components where actually needed, with explicit mitigation and rounding order.
2. Complete Intuition special potency, secured-XP handling, and discovery integration. A helper function alone is not a finished mechanic; discovery waits for a real reward/search consumer in M4/M8.
3. Preserve existing one-GP permanent stat spending. Add authored passive and active-skill purchases per Drifter at the approved flat prices: 2 GP per single-purchase passive skill and 3 GP per active skill, without tier or skill-type premiums.
4. Author 24 new skills per Drifter from the shared P1-P18/A1-A6 slot blueprint in [M3 Advancement Blueprint](m3-advancement-blueprint.md): 18 passives and six actives (four mana techniques, one free/non-mana normal move, and one additional Super). Use level gates I-V at Levels 1/25/50/75/100 with passive counts 5/4/4/4/1; place the Super at Level 50. Base skill identity on primary/secondary stats derived from each Drifter's authored Level 1 permanent stats, as defined in the Character Growth authority. Keep the additional Super outside four normal-move slots. Distinguish GP-purchased skills from permanently learned weapon techniques and preserve legacy kits.
5. Add the approved respec service, with explicit refund/prerequisite rules and no refunds or resets to weapon investment.
6. Support permanent resource discoveries with unique award identity and repeat-claim prevention; author their actual locations in M8.

**Proof:** Build each Drifter through stat, passive, and move choices; reject unmet prerequisites without spending; save/reload; respec legally without duplicating points or leaving invalid equipped moves. Verify mixed damage, caps, secured-XP application exactly once, and unchanged legacy characters under the approved migration policy.

**Decide at entry:** Respec contract, damage-component composition, and personal versus party Intuition XP bonus. The shared tree structure, flat prices, primary/secondary identities, and per-Drifter skill concepts are recorded in the M3 documents; exact effect mechanics and numbers remain subject to Gate 2. Starting-move and initial-Super timing decisions are settled; preserve existing and legacy move access. Preserve documented prototype numbers unless a numerical change is explicitly approved.

## M4 - Enemy Progression And Meaningful Dungeon Pressure

**Depends on:** M3 combat contracts; M2 supplies for preparation counters.

1. Implement authored numerical tier policies while preserving archetype identity and capability budgets. Enemy tier is not weapon quality or material grade.
2. Add identity-based elemental/alchemical resistance and weakness through the existing physical/magical damage paths. Preserve the current legal-affordable random move selection and random living-target policy; tier does not grant moves or capabilities.
3. Author additional specialized enemy kits only where encounters need them; reuse existing archetypes rather than rebuilding the catalog.
4. Extend existing XP/gold/item drops into authored reward tables. Apply the selected active searcher's Intuition bonus to authored discovery chances, and persist search/drop outcomes to prevent reload or repeated-input rerolls.
5. Defer formations and boss phases. They are not part of the approved M4A Floor II slice or the M4B Floor III readiness proof.
6. Add one authored environmental pressure and its preparation/counterplay loop. Durability and persistent injuries need separate approval if selected.
7. Build a small next-floor slice using these systems and legitimate next-grade material sources. It need not wait for the entire later campaign.

**Proof:** The same archetype scales without gaining unauthorized capability; enemy instances remain independent; illegal actions cannot be selected; a prepared pair can counter the new threat; rewards enter unsecured state and bank only under the correct return rule.

**Gate 0 approved:** See [M4 Enemy Progression](m4-enemy-progression.md) for M4-D1 through D7 and [the bounded Floor II implementation plan](m4-floor-ii-implementation.md) for M4A. Delivery remains M4A -> M5 -> M4B; initial authored values are tunable, and formations/boss phases are deferred.

## M5 - Persistent Armor And Accessories

**Depends on:** M1 ownership, M2 item economy, M3 stat/effect composition, M4 reward sources. Respect armor's instruction not to interrupt unfinished foundational work.

1. Define owned equipment instances and equipped references per Drifter; identical-looking pieces with different upgrades must not collapse into one material stack.
2. First prove the armor document's narrow slice: one slot, two pieces, equip, swap, upgrade, sell, dismantle, save/reload.
3. Expand to Helm, Chest, Gloves, and Boots after the slice is accepted.
4. Add the approved accessory slots and specialized effects separately; do not assume accessories share armor's upgrade formula.
5. Integrate enemy/chest/merchant rewards, upgrade previews, inventory management, and safe sell/dismantle behavior for equipped items.
6. Prove an early piece can reach the same supported progression ceiling as later pieces. Rarity changes identity/acquisition/economics, not permission to remain viable.

**Proof:** Keep and upgrade an early helm, swap to an alternative and back with investment intact, transfer equipment under approved ownership rules, and persist exact instances. No duplication, cross-Drifter mis-equipping, or resurrection of sold/dismantled items.

**Decide at entry:** Ownership/transfer eligibility, armor progression ceiling/formula, effect stacking, accessory slots/upgrades, equipped-item disposal, and unsecured-equipment use. Do not invent set bonuses or cosmetic systems merely because they appear as possibilities.

## M6 - Expeditions And The Two-Plus-Two Loop

**Depends on:** M1 roster architecture, M2 supplies/exits, M3 XP allocation, M4 completed-floor rewards and four-Drifter gate, and M5 equipment ownership. M6 unlocks after the existing Floor III clear/full-roster gate; expeditions target only already-completed floors. A Floor IV route is not a dependency or proof requirement.

1. Separate four permanent Drifters into an active pair and the complementary expedition pair. Permit one optional assignment per outing; energy shortage never blocks dungeon play.
2. Implement the approved 100-capacity/100-start energy pool, 10-energy launch cost for available categories, one energy per nine minutes, offline UTC regeneration, rollback protection, discarded overflow at capacity, atomic confirmation debit, and no M6 refills or refunds after launch.
3. Target only floors whose existing authoritative completion flags are true. Do not use route unlock or an M6 proof route as a substitute.
4. Complete each assignment after 20 minutes of real elapsed time from confirmed launch. Repeated gameplay input does not accelerate it; reload cannot restart or duplicate it.
5. Retain only Training, Material, Equipment, and Recovery. Initially offer Training and Material. Equipment and Recovery are unavailable with an explanation unless an eligible authored source exists; M8 owns adding missing floor content. Each completed Material assignment grants exactly one grade-appropriate metal: Grade I from Floor I, Grade II from Floor II, and Grade III from Floor III. Do not invent absent loot.
6. Award the expedition pair a collective 20% of the secured dungeon XP base pool: floor the 20% pool, divide it in permanent roster order, give an odd remainder to the first member, then apply each recipient's M3 Intuition bonus. Validate the 20% balance target against M3 progression.
7. At outing termination, reunite and settle once; preserve completed assignment rewards on active-pair death, give incomplete assignments no rewards, and expose a once-claimable Hub report.
8. Preserve the M4 Floor II helper selection/eligibility and replay restrictions; its separately constructed D3/D4 proxy may represent an expedition-assigned Drifter for that boss only and grants no XP/progression or persistent-state mutation. Do not allow an assignment to coexist with a Floor III outing in either launch order; preserve ordinary Floor III play and allow Floor III as a destination from a compatible Floor I/II outing. Defer Scouting, Story, Elite, pair-specific outcomes, and other full-party events with an outstanding assignment (M6-D6) to M8.

**Proof:** After the existing Floor III gate, select an active pair, launch one eligible completed-floor assignment for its complement, continue ordinary play without an energy requirement, terminate the outing, reunite, and claim once. Prove all six pair combinations on routes compatible with unchanged M4 boss requirements; prove all target-floor flags independently. Also prove save/load, UTC rollback/offline regeneration and discarded overflow, the 20-minute boundary, no-energy play, death/early outing settlement, unavailable-category explanations, source eligibility, Floor II proxy isolation, both sides of the Floor III coexistence guard, and no duplicate rewards.

**Gate 0 closed:** The final product decisions and technical repository audit are recorded in [the M6 plan](m6-expeditions.md). No additional product approval is required for the resolved Gate 0 holds. The 20% XP value remains a balance target to validate during implementation/qualification. M6 does not include payment or refills; gameplay implementation requires its normal authorization.

## M7 - Momentum

**Depends on:** Stable M3 critical/scaling rules and M4 mitigation/AI. Can be scheduled before M6 if a combat-focused milestone is preferred.

1. Implement one shared, encounter-wide integer control value for the Drifter and enemy factions, bounded 0-10 and starting at neutral 5. Positions 0-4 favor enemies and 6-10 favor Drifters; the bar crosses neutral freely. This supersedes the earlier per-combatant Momentum design.
2. Use the approved universal damage contract: final actual HP damage below 10% of pre-damage remaining HP shifts 1 tick toward the opposing-faction attacker; damage at least 10% shifts 2 ticks. Misses, zero actual damage, healing, rejected actions, same-faction/self damage, and unattributed environmental damage shift 0. Applicable active Defend or Brace reduces a resolved attack's contribution by 1 tick, floored at zero and at most once; passive mitigation and Momentum percentage mitigation do not. Split damage contributes once per attack. Current moves resolve one hit and one target sequentially; future multi-hit, multi-target, or simultaneous mechanics require a separate reviewed rule.
3. Let action opportunities arise naturally from party/enemy counts without round-based evaluation, headcount normalization, passive Momentum decay, or automatic comeback bonuses.
4. Resolve start-of-turn damage-over-time before action-opportunity suppression. Count only actual DoT damage sourced by the opposing faction, aggregate eligible mixed-source damage into one contribution against pre-phase HP, and ignore same-faction/unattributed damage for Momentum. DoT and duration advancement must not consume, clear, or expire pending action-suppression state before its normal check; if the combatant survives, suppression still applies, and if DoT defeats them, no action occurs. Do not accumulate across turns. An action uses pre-action Momentum for its own damage; its shift affects subsequent actions. Apply symmetric critical advantages of +2 percentage points per faction-control level, up to +10 at +5, retaining the existing 35% cap. Approved dominance thresholds grant +5% outgoing damage and +5% incoming mitigation at +3/+4, and +10% of each at +5 (not cumulative); no damage or mitigation bonus applies at +1/+2. Apply the outgoing multiplier after existing attacker modifiers and before defenses; apply Momentum mitigation after existing defenses and before critical, using existing integer-floor ordering. Keep the value encounter-scoped and out of permanent PlayerState, saves, Mana, Super, and ResourceType.
5. Present the Python-authoritative value consistently in terminal and browser clients. The approved presentation is one shared 0-10 bar with relative-control and active-bonus labels, visible +3 threshold cues at positions 2 and 8 and +5 cues at endpoints 0 and 10; clients render the same projected values and do not calculate gameplay bonuses. No automatic rubber-banding.

**Proof:** Deterministic shared-state changes, active-defense reduction, opposing-faction DoT aggregation and suppression preservation through duration advancement, and dynamic advantage timing match the approved event matrix; current single-hit/single-target sequencing is covered and future attack shapes are explicitly gated; +3/+5 bonuses are symmetric with approved integer-floor ordering; state resets after every encounter; no persistent save-state or unrelated resource changes.

**Design status:** The shared contested model supersedes the individual model. The integer scale, 1/2-tick damage contributions, 10% threshold, active Defend/Brace reduction, split-component aggregation, opposing-faction mixed-source DoT rule, suppression-preserving start-of-turn timing, critical progression/cap, +3/+5 arithmetic, and shared-meter presentation are approved planning contracts. Gate 0 is closed for planning; implementation remains a separate next step. See [M7 plan](m7-momentum.md) and [Momentum design](../../future/momentum.md).

## M8 - Finish The Region, Story, And Content Loop

**Depends on:** M1-M7 and sealed M6.5. M7 and M6.5 are present in the current `dungeon` tree and are regression-protected inputs to M8; M8 does not make their inclusion optional.

1. Implement the approved finite Floors IV-V/Region 2 manifest in [the M8 master plan](m8-region-content-loop.md); do not add destinations, encounters, reward sources, or mechanics beyond that manifest.
2. Add the approved destination selection and Unknown/Rumored/Confirmed knowledge flow. Preserve all six ordinary active pairs; only the approved reunion requires all four Drifters. Use only the manifest's authored discovery/reveal sources.
3. Author the approved optional pair dialogue and Azhvielle archive scene. No relationship meter, pair lock, combo attack, or combat synergy is approved.
4. Reuse the four-Drifter combat capability first proven by the Floor 3 boss for later major dungeon/region reunion bosses, with explicit targets/resources/initiative, party-wide effects where authored, and no simultaneous expedition assignment. Preserve the existing two-person Floor I boss unless changed by design.
5. Connect the approved boss conditions, story progress, destinations and expedition/story report consumers, then return to normal two-plus-two play after the reunion encounter.
6. Deliver only the approved routes, materials, weapon components, discoveries, and reward sources as their owning M8 packages make them playable; prove earlier floors cannot bypass progression gates. Do not add hazards or portable story-critical items.
7. Supply enemy visual assets and clear client presentation for the chosen release content. Full graphical combat is a separate scope decision, not an accidental dependency of an enemy portrait.

**Proof:** The approved region loop from preparation through dungeon/expedition play, knowledge acquisition, the four-Drifter reunion boss, the durable Region 2 unlock, and return to the normal two-plus-two loop. M6 owns the first cumulative all-six-pair expedition qualification; M8 adds optional story scenes and applies the approved assignment restrictions to the reunion encounter.

**Gate status:** M8 Gate 0 is closed and its finite manifest/D1-D6 decisions remain authoritative. M8.1-M8.10 are CLOSED AND SEALED. Final qualification SHA `745ea4fd91f1affeb5ee2d7c6b11afc1ebfca747` passed exact-SHA hosted CI [46138482393](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46138482393): 2,733 root tests, 97 web tests and 55 profile-service tests, including cumulative browser smoke, PostgreSQL, migration-from-zero and Alembic parity. The fresh pinned MicroPython matrix on unchanged runtime candidate `4eef22af3b87067fe22a48ec3ee58627a7f71f74` passed native/overlay CPython and semantic parity, 1472 KiB stable 3/3 and 1216 KiB expected limit 3/3. Final independent review passed; the owner accepted M8 closure. M9 remains a separate milestone.

## M9 - V1.0 Release Qualification And Closure

**Depends on:** The preceding playable loops, not merely isolated unit tests.

**Status:** OPEN; Gate 0 scope reconciled and frozen on 2026-12-14. V1.0 uses the existing Pyodide distribution and includes the complete graphical Dungeon Approach through first Hub arrival. Hub graphics/services and later graphical campaign coverage are excluded; existing Hub gameplay, Classic and the full finite campaign remain supported. Desktop Chromium, landscape mobile emulation, windowed/fullscreen, applicable keyboard/mouse/touch and save/reload/continuation are the initial qualification matrix. Physical-device evidence is distinguished from emulation. B2's accepted balance is retained; Crafting balance is deferred. The [release evidence ledger](m9-release-evidence-ledger.md) tracks proof and remaining gates. Final candidate pinning is coordinated with Graphics X after Approach completion.

1. Reuse accepted M1-M8, B2, O0-O9 and Graphics evidence where it directly satisfies the release contract. Perform only bounded non-Crafting integrated economy verification where evidence gaps warrant it; only a demonstrated release defect blocks, and changes require separate approval.
2. Verify finite-campaign and release behavior across new and legacy saves, legal failure/return and replay. Keep free dungeon access, recruitment and story completion viable. The graphical boundary does not remove full campaign support through Classic/Pyodide.
3. Complete the source-to-evidence ledger and resolve required gaps. Approved optional/commercial dispositions are deferred, not implementation work.
4. Qualify the existing Pyodide/browser release path, shared Python operations, profile service, content, migrations and pinned MicroPython runtime on the final applicable tree. Record exact-SHA evidence and real heap observations; do not impose the probe heap as a product memory ceiling.

### Commercial And Optional Extension Decisions

The owner has explicitly deferred unapproved gameplay and commercial extensions from V1.0. This includes paid offers/payment-provider integration, daily rewards, cosmetics systems, seasonal/challenge modes, equipment durability and injury mechanics, as well as the additional optional examples listed in the economy source documents (refills, convenience bundles, prestige/score/endless modes, set bonuses, accessory expansion and transmog). None is an M9 implementation task or release prerequisite. Any future proposal requires separate authorization; this deferral does not change current free-play or gameplay contracts.

**Done when:** The V1.0 manifest and evidence ledger are complete, all required qualification is green, and known required checks are closed. Deferred extensions remain outside the release.

## W1 - Website Delivery And Discoverability

**Independent of gameplay milestones.** Can ship as bounded maintenance work between them.

1. Reprofile the current built and published pages before relying on the September timing/byte counts. Record cold/warm desktop and actual mobile results, console errors, image transfer, runtime-ready time, and overflow.
2. Generate optimized responsive artwork variants without editing original source artwork. Add intrinsic dimensions and responsive image markup; prioritize visible art and defer below-fold images.
3. Add sitemap/robots, canonical/social metadata, and page descriptions; decide Play indexing explicitly. Add structured game/site data only for facts actually represented on the pages.
4. Correct duplicate page-level headings and inactive-state semantics while preserving the existing visual design. Resolve the icon-button naming preference before adopting that report recommendation.
5. Evaluate versioned asset caching within the deployed host's actual capabilities. Do not promise custom cache headers without verifying hosting support or add an offline/service-worker architecture merely to improve a cache score.
6. Recheck size/startup budgets against measured devices and preserve screenshot parity. The report's 4 MB desktop/2 MB mobile home targets, 100 KB Play shell, and warm-cache six-second startup are proposed budgets, not existing guarantees.
7. Document first-visit runtime cost; decide whether privacy-conscious real-user timing collection is wanted before adding telemetry.

**Proof:** A reproducible before/after report, valid built-site URLs/metadata, visually intact responsive art, no new layout overflow or console failures, and no regression to Play startup/save/reload. Website performance work must not replace the normal homepage with the game.

## How Each Milestone Is Executed

- Revalidate the selected milestone's concrete files, APIs, migrations,
  authored content, and qualification requirements at entry; historical plans
  do not guarantee that a later implementation boundary remains unchanged.
- Keep substantive implementation and focused tests together. Record exact-SHA
  qualification and review evidence without ceremonial gate-only commits or
  duplicative administrative cycles.
- Preserve save-before-publish, exact Drifter targeting, transaction rollback,
  immutable history, and client semantic parity where those contracts apply.
- Requalify the pinned runtime when shared Python imports or probe behavior
  changes. Distinguish fresh observations from historical evidence.
- M9 Gate 0 scope is reconciled and frozen; proceed with the evidence-led qualification gates. Pin the final release candidate with Graphics X after the included graphical Approach is complete.

## Implementation Documents

The links below point to milestone records, not a queue of currently authorized work. M6.5 is implemented and sealed; it is neither pending implementation nor a prerequisite for M7-M9. M9 is the current open release-qualification milestone under its recorded scope. The original detailed M1-M8 plans remain useful for historical decisions, while current implementation and qualification status is recorded above and in each owning milestone document.

| Milestone | Implementation document | Entry dependency |
| --- | --- | --- |
| M1 | [Permanent roster](m1-permanent-roster.md) | Accepted M0 boundary and M1 entry decisions |
| M2 | [Preparation, trading, and escape](m2-preparation-trading-escape.md) | M1 |
| M3 | [Character advancement](m3-character-advancement.md) | M1; integrate M2 reward/supply contracts |
| M4 | [Enemy progression](m4-enemy-progression.md) | M2/M3 for M4A; M5 for the M4B Floor III readiness proof |
| M5 | [Armor and accessories](m5-armor-accessories.md) | M1-M3 and accepted M4A |
| M6 | [Expeditions](m6-expeditions.md) | M5 and accepted M4B, including the first four-Drifter boss |
| M6.5 | [Hub vendor specialization](m6-5-hub-vendors.md) | Closed and sealed; independent of M7-M9 |
| M7 | [Momentum](m7-momentum.md) | Stable M3/M4 combat contracts; may precede M6 |
| M8 | [Region and content loop](m8-region-content-loop.md) | CLOSED AND SEALED at `745ea4fd91f1affeb5ee2d7c6b11afc1ebfca747`; exact-SHA CI [46138482393](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46138482393), pinned runtime matrix on `4eef22af3b87067fe22a48ec3ee58627a7f71f74`, and owner acceptance recorded |
| M9 | [Release qualification](m9-release-qualification.md) | Accepted finite release manifest and preceding playable loops |

**Historical Floor III delivery handoff:** M4A/M4B split the original delivery into a Floor II proving slice followed by the Floor III full-party boss needed by M6. That work is complete. The M4 and M6 closure records govern current recruitment, boss, and expedition behavior; this paragraph is retained for the sequence's history.

## Shared Implementation And Qualification Contract

The original 2026-10-29 baseline used `8099b895`, runtime schema 11, disk
schema 12, profile envelope 1, and API `/v1`. Those values are historical, not
the current contracts. Re-read the actual constants, interfaces, and latest
`docs/probe.md` evidence at any future milestone entry. Historical test totals
are not fresh qualification or target counts.

- Fixed requirements come from the roadmap and owning design. An example, possible mechanic, or provisional number does not become fixed merely because a plan mentions it. Record contradictions and secure approval at the affected gate before changing behavior.
- Preserve the Surface opening, 65-gold D2 recruitment, safe tutorial/reset exception, individual Dexterity turns, immediate reordering of unacted combatants, Floor I's ten battles/two rests, Recover staying at Rest, checkpoint no-rewind behavior, and Hub-return full HP/mana.
- Preserve Floor I rest extraction: half adjusted XP/gold, equal participant XP shares rounded down, fractional gold rounded up, all items kept. Preserve boss full banking and replay XP rates 50/40/30/20. These rules do not automatically define every later floor's exits or full-party boss XP.
- Preserve signature-weapon craft-and-install, exact Drifter IDs, separate slot improvement, 25/50/75/100 gates, Tier V state, identity recomputation, and shared Crafting/materials. M6.5 Gate 0-1A supersedes the former no-stackable-signature-parts rule only for uninstalled tradeable component stacks; installation returns displaced parts to shared inventory. Preserve the current `WeaponProgressionService.craft_component()` eligibility and current-slot `already_installed` check, with no new lifetime/per-Drifter crafting restriction. No replacement weapon loot or alternate-part collection is introduced implicitly.
- One authoritative state object per recruited Drifter; persistent source state in existing snapshots/save documents; transient combat state in `CombatState`/Battle. Never persist duplicated derived stats or client-owned eligibility/reward rules.
- Extend schemas deliberately when source state changes. Validate before reconstruction, migrate defensive copies, verify historical envelope digests before migration, and leave historical remote revisions/digests immutable. Exercise current remote revision advancement. Do not preassign later schema numbers or change the envelope/API/database/provider architecture for convenience.
- Reject forged/stale inputs with no partial mutation. For operations involving required durable checkpoints, prove failed writes cannot spend twice, grant twice, change location, or restore a forfeited run. Use existing SavePort/coordinator boundaries; local saves remain independent of cloud availability.
- Each implementation gate follows a focused red/green test cycle, verifies its deliverable and client projection, and stops at its own scope. Test risk classes, not duplicate presentation details to inflate counts. Update the gate evidence before the next gate.
- Keep generated runtime/build/test outputs inside `root/` and existing ignored locations. Do not move source assets or restructure the package to make a milestone easier. Regenerate content/dataclass manifests through their tools rather than hand-editing them.

### Closure Checks

Run focused tests per gate. At milestone closure, from `root/`, run the following with the project's configured Python environment:

```text
python -m tools.validate_content
python tools/generate_content_catalog.py --check
python tools/generate_dataclass_manifest.py --check
python -m pytest
python -m pytest web_tests
python -m compileall src tests web_tests tools
python tools/build_browser_site.py --output web/dist
```

Install the existing locked browser test dependencies in `root/web_tests/` when needed, serve the built `root/web/dist/` using the existing smoke setup, then run `node web_tests/browser_smoke.mjs <local-built-site-url>` from `root/`. Do not count mocked bridge tests as the real reload/persistence proof. Use current terminal semantic inputs and a built-browser journey for the new flow, including valid/invalid exact-target actions and real save/reload; retain desktop and phone portrait/landscape usability. Do not put an entire campaign in every smoke case.

Run `python -m pytest tests` from `root/services/profile_api/` against a dedicated PostgreSQL database with the repository's test DB variables configured. Use a separate disposable migration database for `python -m alembic upgrade head` and `python -m alembic check`; never point destructive test fixtures at real player data. Follow `.github/workflows/tests.yml` for the current environment contract. Include schema advancement, immutable history, and relevant concurrency tests when shared persistence changes.

Run the actual pinned MicroPython qualification on the final gameplay/import/probe tree:

```text
python tools/runtime_qualification_matrix.py --python <configured-cpython> --micropython <verified-pinned-executable>
```

Use the exact executable identity in `docs/probe.md`, not a similarly named
stock binary. Cover changed semantic paths in native/overlay modes and semantic
parity, and record the current approved three-run stable and expected-limit
profiles. The historical M8.8 1472K candidate was intermittent; the owner later
approved 1488K stable / 1216K expected limit for B1. The B1 profile is the
current approved pinned-runtime contract, not a product memory budget. Preserve
both historical and current measurements, and leave a skipped runtime check
explicitly open.

Finish with `git diff --check`, content/manifest drift checks, a scoped cumulative review, and exact totals/SHA/CI links. Require green applicable hosted workflows for the pushed implementation SHA before sealing; a local test result or a prior SHA's green run is not final hosted evidence. Keep doc-only follow-ups distinguishable from runtime changes. These planning documents do not themselves execute any qualification or certify future behavior.

## Immediate Next Step

Operations Architecture O0-O9 is complete and closed; the engine operation surface is ready for graphical integration. This closure does not authorize standalone engine extraction or unrelated refactoring. B2 is CLOSED by owner acceptance; its production configuration is accepted for V1.0. The separate Crafting Progression Balance Review is deferred from M9. Preserve the historical B0 preliminary balance snapshot and all existing probe outputs; use the separately versioned B2 campaign evidence. M9 Gate 0 scope is reconciled: Pyodide delivery includes the graphical Approach through first Hub arrival, while graphical Hub and later campaign coverage are excluded. The final candidate is pinned after Approach completion with Graphics X.
