# B2 Integrated Campaign Balance

**Status:** B2.1-B2.4A measurement and integrated qualification complete. B2.5 independent review is accepted and B2 is CLOSED; the existing production balance configuration is accepted for V1.0. The B2.3A Mana correction and B2.3G localized Surface configuration remain the only production balance changes.
**Baseline:** B1 implementation `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`
**Baseline hosted CI:** [46560722663](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46560722663)
**Report date:** 2026-12-04

## Decision Boundary

B1 is closed and sealed. This report preserves the historical measurement record and subsequent owner dispositions. The approved production changes are limited to the three Azhvielle Mana costs recorded under B2.3A and the localized Surface damage/Momentum configuration recorded under B2.3G. B2.4 adds diagnostic qualification only. B2.5 acceptance closes B2 without authorizing further numerical changes or beginning M9. Earlier subsection status and STOP statements are retained as historical records of their respective decision points; the final B2.5 disposition below is authoritative for current status.

The owner clarified that Levels 75-100 should be demanding to attain, not necessarily difficult against early-campaign enemies once attained; overpowering earlier content through investment is intentional. The owner rejected blanket Tier III HP multipliers and reducing Growth Points. Those decisions are reflected below; the existing XP curve, three Growth Points per level, enemy profiles, Tier V rarity, Drifter differentiation, and Momentum remain unchanged.

The qualified MicroPython identity is v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. The accepted profile remains 1488 KiB stable 3/3, 1216 KiB expected memory limit 3/3, and semantic parity PASS. Earlier B0, R0-R12, M8 and B1 measurements remain historical evidence and were not replaced.

## Evidence

- [Compressed deterministic B1 measurement data](b2-b1-baseline-measurements.json.gz), including individual fight results, route sequences, source values, and policy metadata. SHA-256: `2bab4d7f0da22613fdddc936cdfc49507a90f306adcbed9f8db0eda35dc05cc6`.
- The uncompressed JSON representation was byte-verified against the archive before cleanup. SHA-256: `50908717d19052fa780c4db03a68b595b0a94806cb2367339214c7c9fc70f0d2`.
- [Measurement harness](../../../root/tools/b2_campaign_audit.py), SHA-256 `8164ef5183cfeb4efc2d0126a11aa9f4e49e675ad95dc9a8b4b091ca48ab6947`; focused tests: `root/tests/test_b2_campaign_audit.py`.
- Measurement code used the exact B1 runtime/content tree: the diff from qualified B1 `0ec9ac9` to pre-audit HEAD `7c4151fe778a7a64c807bed8bc65b72804d1c3cf` contained no changes under `root/src` or `root/content`.
- [B2.2A chronological campaign evidence](b2-chronological-campaign-evidence.json.gz), SHA-256 `c2aafc2ab1058455440d151bbf68ba6521fb56ed4b911fc951e2a95532f5ccfa`. It contains the three fresh-start matrices, the detailed Branoc supply/extraction/replay/Floor I journey, and selected source cases for the corrected Level 25 count. Its metadata preserves the original harness SHA `ecb21719ebc9d51b95ab9c17a4ae4a69382fa3b4a07fdec2c13721942604c6cb` and test SHA `dfcbb9c25cd1de778374567f888646242251f2980ea77a6e8f8146e2228f1e10`.
- [Extended chronological audit harness](../../../root/tools/b2_chronological_campaign_audit.py), SHA-256 `709fef52e352c772e64afce6d16a4441337914f102717d60dc4b00eb5da947cf`; current focused test SHA `a46469e9ad008615b177aa513bc95b40f8dd80651e656c029ee669039c44747f` (10 passed).
- B2.2B evidence: [current authored-boss policy search](b2-starting-viability-current-search.json.gz), SHA-256 `36e310f8d2fdb8a5c385b33761bba94fcb63af11819d8585e9e6e071a7eb4c5c`; [Azhvielle frost search](b2-azh-freeze-search.json.gz), SHA-256 `32c219ecad4d45f8a08e3c06b61e7771ef121468cf8a2d6eb09b34087c41a923`; [Zhaivra prepared-shot search](b2-zhaivra-current-search.json.gz), SHA-256 `9920ffe8c3ff049f132385d97ca0b266cd0cfee8be001b45db8b1c7a6a01a1ef`; and [Surface boss composition sensitivity](b2-surface-boss-sensitivity-current.json.gz), SHA-256 `1254ea2d6ed02984b760dc24f60eb6c3edde9024ca7c1cf2d59368af7c43a747`.
- The separately retained [single-seed Floor V campaign trace](b2-full-campaign-evidence.json.gz), SHA-256 `a14ee8830d00446349e9230f3ba93f0042e1b5e26f8d56d6d676cc5072f9a9f1`, uses New Game and authoritative gameplay, but is supplementary only: the all-starter viability condition has not been met, so this does not substitute for the requested later chronological campaign measurement.
- [Starting-viability audit harness](../../../root/tools/b2_starting_viability_audit.py), SHA-256 `d6d11c5989cbb31b3dd1998cc6d46820cc4135076c250640a06d237492b64a34`; focused test SHA `4ec577521d6075e86c9cf06799ae1b88a713741816a5ca370d452949dbbb552e` (24 passed).
- Local cumulative verification on Python 3.14.6: `python -m pytest` — 2,917 passed. No production or authored gameplay files changed.
- Current repository HEAD at measurement was `a618d093aeff0028c850eb65e546e87bea0eac23`; comparison from qualified B1 `0ec9ac9` to that HEAD again showed no changes under `root/src` or `root/content`. The working changes are measurement tooling, tests, and evidence only.

## Method

The harness uses the authored catalog, real `Battle` and `CombatResolver` behavior, real move resolution and M7 Momentum. It changes no production files, profiles, saves, or authored values.

| Run | Coverage |
| --- | --- |
| Primary isolated fights | 5,310 fights: 55 encounters, 295 encounter/deployment cases per seed, Level 1 unarmored and minimum-stat common field armor, three deterministic policies, three paired seeds (`20261130`-`20261132`). |
| High-level isolated fights | 10,620 fights at Levels 25, 75, 100 and 250; field armor, role-priority stats, all level-eligible authored skills, three policies and three paired seeds. |
| Boss subset | 864 fights covering all six bosses and legal deployment configurations in the high-level matrix. |
| Sequential route stress | 525 route runs: 35 route/deployment combinations, five profiles, three policies, one fixed seed. Existing Rest nodes restore HP/Mana. XP is not banked mid-outing. |
| Authored economy/progression audit | Current route rewards, level curve, drop expectations, recipes, armor policies, vendor offers, supplies, expedition contract and Tier V attempt cost/probability. These are static projections, not simulated transactions. |

Policies are deliberately distinct stress policies: `burst` uses Super when the authoritative view offers it, otherwise its strongest power-times-accuracy move; `cautious` uses Super below 55% HP or in a boss fight and Defends at or below 35% HP; `mana_saver` uses Super against at least three living enemies and otherwise minimizes Mana use. The policy harness was regression-tested to observe the real Super-meter offer; its tests pass (13/13).

### B2.2A Fresh-Start Campaign Measurement

The follow-up creates a new game for each starting Drifter and drives the authoritative Python `OverworldSession`, battle, advancement, recruitment, vendor, supply, equipment, route, settlement, and save/load paths. The matrices use seeds `20261201`-`20261203`, the three combat policies above, and two Growth Point allocation profiles. A retry cap counts failed attempts at the current encounter; it is a measurement bound, not a gameplay limit.

| Matrix | Scenarios | Growth allocation | Failed-attempt cap per encounter | Purpose |
| --- | ---: | --- | ---: | --- |
| Fresh starts, specialist | 36 | Authored role-priority stats and available skills | 15 | Initial bounded pass across four starters × three policies × three seeds |
| Fresh starts, specialist | 36 | Same | 50 | Check whether additional legitimate retries/progression change Surface access |
| Fresh starts, tempered | 36 | Role-specific three-stat cycle (Branoc: Constitution/Constitution/Strength; others: two role-primary allocations, then Constitution) | 50 | Allocation sensitivity only; not a proposed character rule |

The same three policy identities retain their combat intent, now expressed through the real session's available actions: all use actual Healing/Mana Potions when enabled at policy HP/Mana thresholds; `burst` spends an offered Super immediately, `cautious` uses it at low HP or against a boss and Defends at low HP, and `mana_saver` uses Super against at least three enemies while preferring efficient Mana use. Eligible basic Heal actions are also selected at policy thresholds. Move and target choices use the authoritative offered options, selecting by power/accuracy/resource policy and focusing the lowest-HP enabled enemy. The longer Branoc journey uses seed `20261201`, `cautious`, and the specialist allocation. It records actual view-driven actions and durable session snapshots; no gold, XP, item, party member, or equipment was injected. Generated equipment instance UUIDs are identity metadata, not gameplay inputs.

| Starting Drifter | Cap-15 specialist reached Hub | Cap-15 stopping nodes | Cap-50 specialist reached Hub | Cap-50 specialist stopping nodes | Cap-50 tempered reached Hub |
| --- | ---: | --- | ---: | --- | ---: |
| Branoc | 9/9 | None | 9/9 | None | 8/9; one stopped at Goblin Lord |
| Azhvielle | 0/9 | Goblin Lord 2; Goblin Pair 7 | 0/9 | Goblin Lord 4; Goblin Pair 5 | 0/9; same node counts |
| Zhaivra | 0/9 | Shaman Pair 5; Goblin Lord 4 | 0/9 | Goblin Lord 7; Shaman Pair 2 | 0/9; Goblin Lord 9 |
| Joruun | 0/9 | Goblin Lord 6; Elite Patrol 3 | 0/9 | Goblin Lord 8; Elite Patrol 1 | 0/9; Goblin Lord 9 |

Each denominator is the nine policy/seed combinations, not an estimated population success rate. Across the 27 non-Branoc scenarios, every specialist cap-50 and tempered cap-50 run stopped at its current Surface encounter after reaching the retry cap. This is a repeated, material **fresh-start progression risk**: these runs did not reach Hub access for recruitment, ordinary vendor purchases, or supply preparation. It is not proof of an impossible route: the sample covers three seeds, three deterministic policies, two allocation patterns, and a fixed retry bound, not all player decisions or strategies. Branoc reaching Hub consistently confirms the outcome is starter-dependent in this sample.

The successful Branoc journey began at Level 1 and won all eight Surface encounters, reaching Hub at Level 9 with 75 shared gold, 15 Goblin Scrap, and one Goblin Lord Core. It recruited Azhvielle for 65 gold, leaving 10. A real tutorial battle then settled 120 XP, 9 gold, and 3 Scrap; the save/reload retained the two-member roster and settled state.

At the Alchemist, the journey bought one Healing Potion for 9 gold (Merchant offer: 12), loaded it into the six-unit carry capacity, and used the actual Save/reload boundary to persist packing. On Floor I, it won five encounters, recovered at the midpoint Rest (Branoc 196/263 HP to 263/263; Azhvielle 52/91 HP and 0/56 Mana to full), and extracted. The authoritative receipt secured 310 XP, 20 gold, 6 Goblin Scrap, 4 Grade-I Fiber, and 1 Grade-I Metal. Reload preserved the settlement; the unused carried potion returned to storage, was packed again, and survived another explicit save/reload.

The same pair replayed Floor I from its first node and won all ten encounters, including the boss, on the first attempt in this journey. The pre-boss Rest restored both members. Across the partial outing and replay, Floor I therefore took two outings, 15 wins, and zero battle defeats; one Healing Potion was used. The full clear settled normally and persisted a final shared balance of 134 gold and materials including 2 Goblin Lord Cores, 35 Goblin Scrap, 12 Grade-I Fiber, 2 Grade-I Metal, 1 Grade-I Timber, and 1 Grade-I Magic Crystal.

After the clear, actual Skills interactions spent the accumulated Growth Points and purchased eligible skills; Branoc was Level 14 and Azhvielle Level 9, with zero unspent GP each after the audit's spending policy. The Blacksmith crafted and installed `needle_focus_fitted` for Azhvielle, consuming one of the two Grade-I Metals and awarding the existing 10 Crafting XP. The party then bought a secured Field Helm for 24 gold, equipped that exact instance to Branoc, and saved/reloaded with the instance identity and equipment reference intact (ending balance: 110 gold, 1 Grade-I Metal).

At the time of B2.2A, this was a chronological **Floor I** proof journey only. A separate one-seed Branoc New Game trace through Floor V is retained below as supplementary evidence. Because starting viability for all four characters is not established, that trace does not satisfy the requested post-viability chronological campaign follow-up or represent all-starter campaign balance.

### B2.2B Starting Drifter Viability

This investigation reran the actual New Game Surface route through `OverworldSession`, authored battles, combat resolution, character progression, rests, and retry behavior. No starter receives injected gold, XP, equipment, supplies, or recruits. The entry profiles below are Level 1, with no body/head armor and no carried supplies; weapon bonuses are listed separately from the authored attributes.

| Starter | HP / Mana | Attributes (Con / Str / Spirit / Dex / Int / Intuition) | Starting weapon and bonuses | Starting moves |
| --- | ---: | --- | --- | --- |
| Branoc | 116 / 46 | 14 / 15 / 6 / 10 / 5 / 10 | Sunder-Spire; +1 Con, +3 Str | Crestgrave Reaping, Cinderlung Vesper, Brace, Ironwake Dismemberment |
| Azhvielle | 91 / 56 | 7 / 5 / 13 / 8 / 15 / 12 | Needle of Plain Iron; +3 Int, +1 Spirit | Scepter Sweep, Gloamweight Sepulcher, Mournglass Bloom, Gravemantle Rupture |
| Zhaivra | 94 / 47 | 8 / 6 / 7 / 15 / 10 / 14 | Sathren; +3 Dex, +1 Intuition | Mournpoint Verdict, Hollowstring Trine, Nightskein Deluge, Infused Barb |
| Joruun | 100 / 50 | 10 / 7 / 10 / 12 / 13 / 8 | Sky-Needle; +1 Dex, +1 Intuition, +2 Spirit | Bring the Horse to Water, Lightning Palm, Tempest Surge, Hydro Whip |

Surface has a Rest after the solo Warrior, another after the Shaman Pair, and one immediately before the Goblin Lord. There is no Rest before the early Goblin Pair. Vendor purchases, recruitment, and supply packing are unavailable until the Hub.

#### Exact Stall Conditions

The cap-50 matrix contains nine policy/seed journeys per Drifter (three policies x three seeds), with specialist Growth Point allocation and an upper bound of 50 defeats at a single encounter. Every non-Branoc journey reached its cap and stopped before Hub. The stopping-node distribution and first-attempt entry state at that final node were:

| Starter | Stopped at cap 50 | Entry at the relevant stopping node | Authored enemy composition |
| --- | --- | --- | --- |
| Azhvielle | Goblin Pair 5/9; Goblin Lord 4/9 | Pair: Level 1, 41-56/91 HP and 8-56/56 Mana. Lord: Level 7, 115/115 HP and 62/62 Mana; Con 7, Str 5, Spirit 13, Dex 8, Int 28, Intuition 12; A01 and P01 purchased. | Pair: two Goblins, 60 HP each. Lord: Goblin Lord 220 HP + Goblin 60 + Goblin Warrior 85. |
| Zhaivra | Shaman Pair 2/9; Goblin Lord 7/9 | Pair: Level 4, 13-17/106 HP and 2-50/50 Mana. Lord: Level 7, 118/118 HP and 53/53 Mana; Con 8, Str 6, Spirit 7, Dex 28, Int 10, Intuition 14; A01 and P01 purchased. | Pair: two Goblin Shamans, 65 HP and 25 Mana each. Lord: same 220 + 60 + 85 HP trio. |
| Joruun | Elite Patrol 1/9; Goblin Lord 8/9 | Patrol: Level 5, 116/116 HP and 68/68 Mana. Lord: Level 7, 124/124 HP and 88/88 Mana; Con 10, Str 7, Spirit 23, Dex 12, Int 13, Intuition 8; A01 and P01 purchased. | Patrol: Goblin Elite 130 HP + Goblin 60. Lord: same 220 + 60 + 85 HP trio. |

The Goblin Lord trio therefore presents 365 combined enemy HP and three opposing action sources at the final boss, even after the preceding Rest. Its authored moves include the Lord's 18-power cleaver and 25-power heavy strike, plus 17- and 26-power Mana attacks; the Goblin adds 8/12-power attacks and the Warrior adds 10/15-power attacks. The Shaman Pair contributes two independent casters, each with free 7-power staff damage, 11-power Cinder Hex (5 Mana), and 16-power Blight Spark (10 Mana).

The failure is not simply that retry consumes resources or that a character cannot progress. The source records show that each defeat adds no XP; failed-attempt before/after XP values are equal. Retry restores the encounter-entry HP/Mana checkpoint, and prior victorious encounters still supply XP. The three characters reached Levels 4-7 and spent Growth Points before their final stalls. At the boss, retries repeatedly began from full HP/Mana after the Rest but the 50 failed attempts did not create more progression. In the detailed authored-composition runs, every recorded defeat restored checkpoint resources. None of these starts could buy supplies, armor, or another Drifter before clearing Surface.

#### Strategy Search

The regenerated 144-case grid used 16 character-specific combinations per Drifter, three seeds (`20261201`-`20261203`), and an 8-defeat-per-encounter bound, all on the authored Surface composition:

| Starter | Hub reaches | Final stops across 48 cases |
| --- | ---: | --- |
| Azhvielle | 0/48 | Goblin Lord 18; Goblin Pair 16; Elite Patrol 6; Shaman Pair 4; Warrior Pair 4 |
| Zhaivra | 0/48 | Goblin Lord 40; Shaman Pair 8 |
| Joruun | 2/48 | Goblin Lord 40; Elite Patrol 6; Hub reached 2 |

The additional 72-run Azhvielle search (24 configurations x three seeds) varied Frost-cycle strategy, target order, action pressure/control, and Growth Point allocation. It found no Hub clear: 38 runs stopped at the Goblin Lord, 20 at the Warrior Pair, 12 at the Shaman Pair, and 2 at the Elite Patrol. It did use the authored Frost mechanic: build charges on a target, use the frozen window, and preserve Mana with non-Frost attacks. The move description hints that Bloom encases enemies in ice, but the three-charge sequence and target rotation are not taught explicitly.

Zhaivra's authored-lineup search used prepared poison/fire payloads, Infused Barb, target-order variants, and pressure policies. No authored-lineup run in the 48-case grid reached Hub. The action trace confirms the policies exercised preparation and the 5-Mana Infused Barb rather than treating her as a generic archer. The description calls it a prepared alchemical arrow, which gives a clue, but the inventory combination and when to spend the payload still require experimentation.

Joruun's two authored-lineup clears were both `storm_full`, with a boss-pressure action policy and Constitution-first Growth Point allocation. Both used the distinct Conductive/Turbulence setup followed by Lightning Palm, and both eventually defeated the full trio: one after five boss defeats and one after three. They reached Hub at Level 9. The other 46/48 grid runs did not. His move text signals water and storm themes but does not plainly explain that both status conditions on the same target enable the payoff. A 17-Mana setup/payoff sequence, target discipline, and three to five boss retries are not a reliably discoverable first-run expectation.

Branoc remains the clear comparator. In the 9-case cap-50 specialist matrix, all 9 reached Hub (72 wins and 12 defeats total); the same authored policy family reached Hub in 9/9 specialist and 8/9 tempered cap-50 journeys. The viable route does not require uncovering a multi-status combo to get beyond the opening campaign.

#### Surface-Only Counterfactual

The strongest narrowly scoped tested candidate is to remove the Goblin Warrior add from only `surface_goblin_lord`, leaving Goblin Lord + Goblin. This is a counterfactual measurement, not an approved or implemented change.

| Measure | Current authored trio | Candidate two-enemy lineup | Difference |
| --- | ---: | ---: | ---: |
| Enemies / combined HP | 3 / 365 | 2 / 280 | -1 enemy, -85 HP (-23.3%) |
| Potential encounter XP | 300 | 240 | -60 XP |
| Potential encounter gold | 18g | 13g | -5g |
| Goblin Scrap / Goblin Lord Core | 4 / 1 | 3 / 1 | -1 Scrap; Core preserved |

These values are derived from the existing enemy definitions. The candidate removes the Warrior's 85 HP, 60 XP, 5g, and one Scrap while preserving the authored boss, Goblin add, and Core. Starting Hub gold would fall from 75g to 70g; after the 65g Azhvielle recruitment, 5g remains instead of 10g, still enough for recruitment. The later tutorial reward would bring that to 14g, leaving 5g after the measured 9g Healing Potion purchase. Progression would be 60 XP lower at that encounter.

The three-seed boss-composition sensitivity used one authored strategy plan per Drifter. Current trio results were Azhvielle 0/3, Zhaivra 0/3, Joruun 1/3. With Goblin Lord + Goblin, results were 3/3, 2/3, and 3/3 respectively; with Lord + Warrior they were 3/3, 0/3, and 3/3; Lord alone was 3/3 for all three. A separate 24-configuration Zhaivra search on Lord + Goblin reached Hub in 17/24, with the seven failures still at the boss. These are bounded deterministic results, not player-population rates.

This single boss edit is **not a complete correction**: Azhvielle still stalled at the early Goblin Pair before the first Rest in five of nine cap-50 cases, and Zhaivra stalled at the Shaman Pair in two of nine. Those entry states are evidence for separate Surface-local review; this pass did not test alternative Rest placements or those encounters' counterfactual compositions. No global Drifter, XP, Growth Point, enemy-tier, Momentum, or reward change is proposed.

**Discoverability assessment:** Joruun has a rare viable strategy under the current lineup; Azhvielle and Zhaivra did not produce a current-lineup Hub clear in these bounded searches. The relevant mechanics have some textual/status cues, but the successful sequences are specialized and retry-heavy. An ordinary player may discover them through observation, but the current evidence does not support relying on that as the only route to basic Hub access. Surface-specific simplification is the best-supported correction direction; owner approval is required before any implementation.

### Supplementary Single-Seed Campaign Trace

The continuation begins from the actual saved Branoc-started campaign after the B2.2A Floor I clear and equipment transactions. It uses seed `20261201`, the `cautious` combat policy, specialist Growth Point allocation, a 20-failed-attempt per-encounter bound, and real purchase, recruitment, combat, settlement, save/load, outing, and report-claim services. The one 20-minute expedition interval uses an injected audit clock to advance elapsed time deterministically; combat and rewards are not simulated by the clock.

| Stage | Authoritative result |
| --- | --- |
| Surface / Hub | Branoc reaches Hub at Level 9 with 75g; recruits Azhvielle for 65g. Tutorial victory banks 120 XP, 9g and 3 Scrap. |
| Floor I | One partial outing wins five encounters, rests and extracts for secured rewards; a second outing clears all ten encounters. Branoc/Azhvielle finish Level 14/9. One 9g Healing Potion was purchased, packed, save/reload verified and used. Azhvielle's Grade-I component was crafted through the Blacksmith; a 24g Field Helm instance was bought, equipped to Branoc and reloaded with its identity intact. |
| Floor II and recruitment | Ten wins, no defeats; Branoc/Azhvielle finish Level 16/14 and shared gold is 269g. Zhaivra and Joruun are separately recruited for 65g each, leaving 139g. The legal Zhaivra/Joruun Floor I replay completes after nine wins and one failed attempt; replay rules leave both at Level 1. |
| Floor III | Ten wins, no defeats; Branoc/Azhvielle reach Level 19/17, the other pair reaches Level 3/3, and gold is 370g. |
| Floor IV | Ten wins, no defeats; the active Branoc/Azhvielle pair completes the floor while Zhaivra/Joruun are assigned to a Floor I Training expedition. The report freezes 3,480 secured base XP, claims once after exactly 20 elapsed minutes, and reloads; the shared expedition pool is 696 XP, split 349/347 after individual Intuition adjustments. Gold is 671g. |
| Floor V Approach | Six wins, no defeats; all four Drifters remain deployed, end Levels are 22/21/6/6 and gold is 849g. |
| Four-Drifter reunion | One boss victory; the Floor V clear and Region II unlock are durable. End Levels are 23/21/7/7 and gold is 921g. |

Across the complete proof journey there are 71 battle attempts: 70 victories and one defeat, on the newcomer Floor I replay. There are eight dungeon outings after Hub (two Floor I outings plus the six later route entries); the pre-Hub Surface route and tutorial battle are recorded separately. No resources were injected. The party finishes with 921g, one Healing Potion in shared inventory, the exact Field Helm still equipped, and the archived Grade-I-IV materials and Mythril Plate listed in the evidence. This demonstrates one achievable route through Floor V, not repeatability, average retries, or campaign-wide economy balance.

The Level 25 isolated-loss discrepancy is reconciled against the original 36 source cases: the total is 21 losses, split 3 burst, 7 cautious, and 11 Mana-saver. The earlier narrative split of 9/5/11 was incorrect; no source outcomes were regenerated from the current implementation.

### B2.2C Surface Momentum and Drifter Resource Economy

**Disposition:** Measurement complete; the all-starter viability checkpoint remains unmet. No production values, encounter content, progression, or gameplay code changed. B2 remains open; B2.3 and M9 remain unauthorized.

**Starting point:** Accepted B2.2B evidence commit `f7a5047f9ef22836260ce5822fef1ffce49ebb66`, hosted Tests run [46687282191](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46687282191). The gameplay/content reference remains qualified B1 `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`. Earlier B2.2B reports and archives remain intact.

The controlled cohort contains 180 real New Game runs: four configurations, three seeds (`20261201`-`20261203`), three Growth Point plans (`constitution_first`, `specialist`, `balanced`), one representative policy for Branoc/Zhaivra/Joruun, and both `freeze_budgeted` and `arcane_loop` for Azhvielle. Each encounter retains the existing eight-defeat bound. Each configuration reuses the same character, policy, growth plan, and seed. The harness uses real `OverworldSession`, `Battle`, combat resolution, rests, progression, inventory, and settlement. C1/C3 substitute a neutral, non-accumulating Momentum state only while route ID is `surface`; neither faction receives Momentum modifiers, and later routes use the unchanged `MomentumState`. Experimental Azhvielle costs are temporary copies of her move definitions and are restored before the scenario ends.

| Configuration | Surface Momentum | Azhvielle costs |
| --- | --- | --- |
| C0 | Existing M7 enabled | Current: 8 / 6 / 12 Mana |
| C1 | Disabled for both factions on Surface only | Current: 8 / 6 / 12 Mana |
| C2 | Existing M7 enabled | Candidate: 3 / 2 / 5 Mana |
| C3 | Disabled for both factions on Surface only | Candidate: 3 / 2 / 5 Mana |

Cost order is Gloamweight Sepulcher / Mournglass Bloom / Gravemantle Rupture. Spell power, accuracy, scaling, Arcane Overcharge, Gravemantle Break, backlash, Instability, and all other mechanics remained authored. `constitution_first` prioritizes Constitution then role priorities; `specialist` follows role priorities; `balanced` alternates Constitution and role-primary attributes. The listed seeds were used; no stat, resource, or equipment was injected.

#### Surface Outcomes

Each row below represents three seeds × three growth plans (9 runs); Azhvielle has separate rows for each tested strategy. “Hub” counts successful Surface completions. Stop counts are terminal route nodes after the retry cap; they are not population success rates.

| Config | Branoc: Hub / stops | Azhvielle freeze: Hub / stops | Azhvielle Arcane: Hub / stops | Zhaivra: Hub / stops | Joruun: Hub / stops |
| --- | --- | --- | --- | --- | --- |
| C0 | 7/9; Goblin Lord 2 | 0/9; Shaman Pair 2, Goblin Lord 7 | 0/9; Goblin Pair 6, Elite Patrol 1, Goblin Lord 2 | 0/9; Goblin Lord 9 | 0/9; Goblin Lord 9 |
| C1 | 7/9; Goblin Lord 2 | 0/9; Warrior Pair 6, Goblin Lord 3 | 0/9; Goblin Pair 6, Warrior Solo 3 | 0/9; Warrior Pair 3, Shaman Pair 1, Goblin Lord 5 | 1/9; Goblin Lord 8 |
| C2 | 7/9; Goblin Lord 2 | 0/9; Shaman Pair 2, Goblin Lord 7 | 0/9; Warrior Solo 3, Warrior Pair 6 | 0/9; Goblin Lord 9 | 0/9; Goblin Lord 9 |
| C3 | 7/9; Goblin Lord 2 | 0/9; Warrior Pair 6, Goblin Lord 3 | 0/9; Warrior Pair 9 | 0/9; Warrior Pair 3, Shaman Pair 1, Goblin Lord 5 | 1/9; Goblin Lord 8 |

No configuration makes all four starters viable. Branoc reaches the Hub in 7/9 runs in every arm. Joruun reaches it once under each Surface-disabled arm, but remains at the Goblin Lord in the other eight. Zhaivra reaches no Hub in any arm. Azhvielle reaches no Hub under either tested policy or cost profile. Turning Surface Momentum off is not a universal viability fix.

For the 45 matched policy/seed/growth keys, deepest-node comparisons were: C1 vs C0, 1 deeper / 13 earlier / 31 tied; C2 vs C0, 6 deeper / 3 earlier / 36 tied; C3 vs C1, 9 deeper / 0 earlier / 36 tied; C3 vs C2, 4 deeper / 10 earlier / 31 tied. “Deeper” compares the farthest authored route node reached, not total wins or combat quality. A paired seed controls the starting point, but changed actions can alter later RNG consumption.

The toggle behaved as specified: all 595 C1 and 637 C3 battle attempts remained exactly at neutral Momentum 5. Enabled C0/C2 meters moved across 0-10; enemy maximum was reached in 555/771 C0 and 566/776 C2 attempts, and Drifter maximum in 40 attempts in each. This confirms the experiment removed both factions’ accumulation and associated bonuses, not only enemy Momentum.

#### Healing and Azhvielle Mana

The owner’s exact 23-HP-heal / 22-damage sequence was not reproduced. A close C0 reproduction occurred in Azhvielle’s `arcane_loop`, seed `20261202`, on a Goblin Pair retry: Heal restored 23 HP, then two Goblin Jumping Slashes dealt 9 each (18 total); Momentum moved from 1 to the enemy maximum of 0 during that action phase. Across the 18 C0 Azhvielle strategy/growth/seed runs, the harness recorded 692 successful ordinary Heal actions restoring 15,367 HP. These totals include retries and are descriptive event counts, not unique-player rates.

The candidate cost reduction substantially increases spell access but does not by itself clear Surface:

| Azhvielle policy | Comparison | Selected spells and Mana spent across 9 runs | Hub clears |
| --- | --- | --- | ---: |
| `freeze_budgeted` | C0 current vs C2 candidate | 486 Mournglass casts each; 2,916 vs 972 Mana | 0 vs 0 |
| `arcane_loop` | C0 current vs C2 candidate | Current: 144 Rupture + 109 Gloamweight, 2,600 Mana; candidate: 204 + 123 casts, 1,389 Mana | 0 vs 0 |
| `arcane_loop` | C1 current vs C3 candidate | Current: 72 Rupture + 60 Gloamweight, 1,344 Mana; candidate: 240 + 147 casts, 1,641 Mana, with more encounters reached | 0 vs 0 |

With the C3 Arcane policy, all nine runs reached the Rest after the solo Warrior, entering it at 52/37/41 HP and 5/10/2 Mana, then recovering to 95/95 HP and 57/57 Mana. All nine subsequently hit the eight-defeat cap at the Warrior Pair despite beginning that encounter at full HP and Mana. Lower costs help Azhvielle reach the Rest and execute more Arcane Overcharge sequences, but the post-Rest blocker is not simply depleted entry resources. Under current Momentum, C0 reached that Rest in 3/9 Arcane runs; C2 reached it in 6/9. The candidate values are promising for Azhvielle’s resource access, not proof of all-starter viability.

#### Zhaivra and Joruun Resource/Setup Evidence

The representative Zhaivra policy used its prepared-poison sequence: 72 preparations from Deep Coal + Night Berry and 72 Infused Barb selections in each enabled-Momentum arm; Surface-disabled arms recorded 40 of each because fewer attempts reached that setup. Hollowstring Trine was selected 795 times in C0/C2 and 560 in C1/C3, with the existing 4-Mana cost reflected in the trace. These are retry-inclusive event counts, not net persistent ingredient consumption.

Joruun’s `storm_full` policy exercised Conductive/Turbulence setup and payoff: C0 recorded 189 Hydro Whips (756 Mana), 153 Tempest Surges (918 Mana), and 278 Lightning Palms (1,050 Mana spent in accepted events); the matched C1 sample recorded 175 (700), 149 (894), and 245 (847). The event log is authoritative for actual spend; selected commands can include commands that do not ultimately spend a resource. Under C0, Zhaivra and Joruun both reached the pre-boss Rest and entered the Goblin Lord at full HP/Mana (Zhaivra 171/171 HP and 53/53 Mana; Joruun 185/185 HP and 56/56 Mana), yet all nine runs for each starter still capped at the boss. This points to sustained encounter pressure as well as setup/resource cost. No Zhaivra/Joruun authored values are proposed for change.

#### Adjustment Ledger for Owner Review

| Candidate | Exact tested change | Evidence | Recommendation |
| --- | --- | --- | --- |
| Surface Momentum boundary | Disable shared M7 Momentum only on `surface` (neutral 5 for both factions); restore existing M7 behavior from Floor I onward | One additional Joruun Hub clear, but 13/45 matched runs reached a shallower node and only 1/45 a deeper node vs C0; Azhvielle and Zhaivra remain blocked | Retain as the stated design direction for owner decision, but do not treat it as a viability fix by itself. Test with the remaining Surface-specific blocker. |
| Azhvielle starting Mana costs | Gloamweight 8→3; Mournglass 6→2; Rupture 12→5 | Lower costs materially increased spell casts and advanced several Arcane runs, but no Azhvielle run reached Hub; nine C3 post-Rest Warrior Pair attempts still failed at full HP/Mana | Keep 3/2/5 as the exact candidate ledger for owner adjudication. Do not implement without approval or represent it as sufficient. |
| Other Drifter/enemy values | No changes tested | C1/C3 reduced enemy Momentum but also removed player Momentum benefits; starter-specific outcomes remained unequal | No numerical recommendation from this pass. Keep XP, GP, enemy tiers, stats, encounter composition, Rest placement, and non-Azhvielle moves unchanged. |

The evidence does not support a global HP, XP, Growth Point, enemy-tier, or Momentum-rule change. No encounter composition, starting item, equipment, currency, or Rest placement was changed. All-starter viability remains open, so the post-viability all-starter campaign measurement through Floor V has not started. The previously archived Branoc Floor V trace remains supplementary only.

**Evidence:** [Compressed 180-scenario experiment archive](b2-2c-surface-momentum-mana-experiment.json.gz), SHA-256 `C4A29BAF19BDE8AEDE131C395FAB22733249CE754EC1CCA4CE448A2C09325B44`. It contains encounter turns/events, resource snapshots, rests, retries, Momentum trajectories, applied costs, strategy/seed/profile, baseline, runtime, and tool fingerprint. Recorded measurement-tool SHA-256: `0cb3bde3400d307a948f9a0570c4d52285182ee1e54860b62d08e5f17bf75bbd`.

The primary reproducible invocation is:

```powershell
python root/tools/b2_starting_viability_audit.py --experiment --seeds 20261201,20261202,20261203 --growth-profiles constitution_first,specialist,balanced --retry-cap 8 --output docs/current/milestones/b2-2c-surface-momentum-mana-experiment.json.gz
```

The original B2.2B reports and archives remain intact. Focused B2.2C regressions passed (57 tests). The cumulative root suite on the bundled Python 3.12.14 completed with 2,915 passed and 12 forced-overlay portability subprocess failures; all 12 stop because this interpreter lacks `annotationlib`, which is available in the project's Python 3.14 hosted test runtime. Exact-SHA hosted CI is triggered by the evidence push and is reported with this delivery.

### Limits

- Three paired seeds show reproducible scenarios, not a statistical proof of every random outcome.
- The B2.1 sequential route-stress model does not use carried potions, Smoke Bombs, Return Talismans, vendor purchases, sale proceeds, or expedition reports. It restores HP/Mana only at authored Rests. B2.2A separately exercised one real Healing Potion purchase, pack, use, extraction return, repack, and save/reload in the detailed Floor I journey.
- XP is not awarded inside an outing in the route model, so level and stats do not rise between nodes. The isolated level profiles do not model a chronological campaign save or character recruitment schedule.
- B2.1 isolated battle and route matrices do not execute `OverworldSession` settlement, extraction/death banking, persistence, inventory transactions, first-clear rewards, or expedition timers/claims. Those boundaries were exercised only to the extent documented in the single B2.2A Floor I journey.
- Static reward/drop expectations assume every encounter is won and use authored probabilities; they are not observed acquisition rates.
- High-level builds are transparent role-priority comparison builds, not optimized player builds. They use minimum-stat common field armor and no upgraded armor, accessories, or non-starting components.
- The chronological matrix is a bounded policy exploration. Its failures identify an early-route concern, but it cannot determine whether a different human strategy would pass Surface.
- At B2.2A close, only the Branoc-started journey had reached Floor I. One separate Branoc trace through Floor V is included as supplemental context, but the all-starter viability prerequisite remains unresolved; comparative post-viability campaign measurement, repeated-seed balance, and long-run economy remain unmeasured.

## Combat Results

### Level 1 Encounter Success

Isolated fight results at minimum-stat field armor, all routes, three paired seeds:

Across the full Level 1 primary matrix, there were 3,238 player wins and 2,072 enemy wins in 5,310 fights. This total combines unarmored and minimum-field-armor profiles, all routes/deployments, and all three policies; it is not a campaign completion rate.

| Route | Burst | Cautious | Mana saver |
| --- | ---: | ---: | ---: |
| Surface | 63/96 (65.6%) | 54/96 (56.3%) | 53/96 (55.2%) |
| Floor I | 164/180 (91.1%) | 158/180 (87.8%) | 156/180 (86.7%) |
| Floor II | 130/153 (85.0%) | 103/153 (67.3%) | 99/153 (64.7%) |
| Floor III | 99/165 (60.0%) | 67/165 (40.6%) | 65/165 (39.4%) |
| Floor IV | 122/180 (67.8%) | 85/180 (47.2%) | 76/180 (42.2%) |
| Floor V approach | 76/108 (70.4%) | 54/108 (50.0%) | 51/108 (47.2%) |
| Floor V reunion | 3/3 | 1/3 | 0/3 |

The reunion samples are only three per policy and should not be treated as a stable rate. Equipment mattered: minimum field armor improved Level 1 win rate over the unarmored profile on each route, with the largest observed gains on Floors II-IV.

Under `burst`, the same route aggregates show average actual HP damage received / dealt and observed hit rate:

| Route | Mean damage received | Mean damage dealt | Mean hit rate |
| --- | ---: | ---: | ---: |
| Surface | 59.0 | 93.2 | 83.0% |
| Floor I | 63.7 | 167.1 | 82.7% |
| Floor II | 116.9 | 233.0 | 84.0% |
| Floor III | 148.7 | 241.6 | 83.4% |
| Floor IV | 134.6 | 203.0 | 83.1% |
| Floor V approach | 126.5 | 200.7 | 83.5% |
| Floor V reunion | 290.0 | 700.0 | 84.4% |

These averages include different enemy counts and boss configurations, and are not per-turn damage rates.

### Pair Viability and Differentiation

Ordinary encounters only, Level 1 field armor, `burst` policy. The Floor II D3+D4 pairing remains excluded by the sealed M4 replay restriction. Floor I-IV rows have 27 trials per pair (nine ordinary nodes × three seeds); Floor V approach has 18 (six nodes × three seeds). Surface is single-Drifter diagnostic coverage, not a legal dungeon pair.

| Route | Branoc + Azhvielle | Branoc + Zhaivra | Branoc + Joruun | Azhvielle + Zhaivra | Azhvielle + Joruun | Zhaivra + Joruun |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Floor I | 27/27 | 27/27 | 27/27 | 27/27 | 27/27 | 27/27 |
| Floor II | 24/27 | 27/27 | 27/27 | 22/27 | 25/27 | M4-restricted |
| Floor III | 17/27 | 20/27 | 18/27 | 12/27 | 13/27 | 19/27 |
| Floor IV | 17/27 | 24/27 | 25/27 | 17/27 | 17/27 | 22/27 |
| Floor V approach | 12/18 | 15/18 | 14/18 | 11/18 | 11/18 | 13/18 |

All six legal pairs won ordinary fights in every tested later route, but outcomes are not interchangeable. The notable low point is Floor III for Azhvielle+Zhaivra (12/27) and Azhvielle+Joruun (13/27) under this policy. Three seeds and one policy are insufficient to conclude either pair is unviable; this is a targeted review point, not a demonstrated required-content blocker.

Surface single-Drifter diagnostics (not legal dungeon pairings) were Branoc 18/21, and Azhvielle, Zhaivra, and Joruun 15/21 each under the same Level 1 field-armor burst sample.

### High-Level Progression and Bosses

Across 885 isolated encounter/deployment/seed cases per policy and level:

| Level | Burst | Cautious | Mana saver |
| ---: | ---: | ---: | ---: |
| 25 | 882/885 | 878/885 | 874/885 |
| 75 | 885/885 | 885/885 | 885/885 |
| 100 | 885/885 | 885/885 | 885/885 |
| 250 | 885/885 | 885/885 | 885/885 |

All 21 Level 25 losses were isolated single-Drifter trials against the Surface Goblin Lord across 36 cases (four Drifters × three policies × three seeds): 3 burst, 7 cautious, and 11 Mana-saver losses. This corrects the earlier narrative split of 9/5/11; the aggregate of 21 was correct. No pair-route campaign failed in the one-seed Level 25 route sample because of that boss. All Level 75+ isolated fights won in this sample. This is consistent with the owner's clarification that later overleveling can intentionally overwhelm earlier content; no high-level difficulty correction is proposed.

### Sequential Attrition

One-seed route stress results, each number is completed runs / deployment combinations:

| Profile | Surface | Floor I | Floor II | Floor III | Floor IV | Floor V approach |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Level 1, field armor | 0/4 all policies | Burst 1/6; others 0/6 | 0/6 all | 0/6 all | 0/6 all | 0/6 all |
| Level 25 role build | Burst 3/4; others 1/4 | 6/6 all | 6/6 all | Burst 5/6; cautious 4/6; Mana-saver 3/6 | 6/6 all | 6/6 all |
| Levels 75, 100, 250 | 4/4 all | 6/6 all | 6/6 all | 6/6 all | 6/6 all | 6/6 all |

“All” means each of the three policies had that result. Floor V reunion has one four-member run per level/policy, too small for a rate claim. Level 1 route failures and Level 25 Floor III attrition warrant a supply-aware follow-up before any tuning: the current route test consumes no supplies, starts each outing at the same level, and samples one seed. Conversely, these results are not evidence that a real player who can pack supplies and gains XP between outings is blocked.

### M7 Momentum

The actual shared Momentum resolver shifted on damaging events and was exercised symmetrically; no Momentum rule change is proposed. At Level 1 field armor under `burst`, the Drifters reached +5 in 129/165 Floor III fights and 116/180 Floor IV fights; enemies reached +5 in 22/165 and 48/180 respectively. This is consistent with the intended swing in both directions. The statistic records whether the threshold was reached, not how much of the win rate Momentum caused.

## Progression, Rewards, and Economy

### XP and Growth

| Level | Cumulative XP | Growth Points earned | XP to next level |
| ---: | ---: | ---: | ---: |
| 25 | 10,035 | 72 | 1,259 |
| 75 | 346,774 | 222 | 16,061 |
| 100 | 939,335 | 297 | 33,413 |
| 250 | 26,453,844 | 747 | capped |

Current growth remains 3 points per level. Raw authored XP/gold for a full route clear, before replay, extraction/death, Intuition, and party division rules:

| Route | Raw XP | Raw gold |
| --- | ---: | ---: |
| Surface | 1,060 | 75 |
| Floor I | 1,700 | 104 |
| Floor II | 2,375 | 159 |
| Floor III | 3,560 | 231 |
| Floor IV | 3,480 | 301 |
| Floor V approach | 2,030 | 178 |
| Floor V reunion | 1,030 | 72 |

The first two dungeon clears yield 263 raw gold in this full-victory projection. Recruiting D3 and D4 costs 130 combined; one 100g Return Talisman would leave 33g before other purchases. This is a tight early budget, but the audit found no buy/sell arbitrage in the authored half-price resale rule and does not classify the intended purchase tradeoff as a defect. The supplementary single-seed campaign paid all three recruitment fees, bought a 9g Healing Potion and a 24g Field Helm, and finished the Floor V reunion with 921g. This establishes one affordable path, not robustness across seeds or purchase policies.

The authored role baselines are distinct: Branoc (Heavy Vanguard: 14 Constitution, 15 Strength); Azhvielle (Elemental Controller: 15 Intelligence, 13 Spirit); Zhaivra (Alchemical Marksman: 15 Dexterity, 14 Intuition); Joruun (Elemental Skirmisher: 13 Intelligence, 12 Dexterity). Full six-stat inputs and each move are retained in the evidence archive.

### Expected Material Drops

Static expected quantities for a full victory clear, before replay and repeat-acquisition rules:

| Route | Expected authored materials |
| --- | --- |
| Floor I | 11 Goblin Scrap; 8 Grade-I Fiber; 1 each Grade-I Metal and Timber; 1 Goblin Lord Core |
| Floor II | 1.55 Grade-II Cores; 1.45 Fiber; 0.75 Metal; 1.90 Timber |
| Floor III | 1.70 Grade-III Cores; 1.30 Fiber; 2.50 Metal; 0.25 Timber |
| Floor IV | 1.90 Grade-IV Cores; 1.10 Fiber; 2.05 Metal; 1.20 Timber |
| Floor V approach | 0.60 Grade-IV Cores; 1.00 Fiber; 0.90 Metal; 0.90 Timber |
| Floor V reunion | 1.15 Grade-IV Cores; 0.30 Timber |

These averages show uneven recipe-family supply by floor, particularly Grade-II Metal and Grade-III/IV Timber. They do not yet model how often a player clears, extracts, sells, dismantles, or spends a material; no scarcity adjustment is supported by the projection alone.

### Equipment and Professions

- B1 contains 48 Grade II-IV component recipes. Each uses 2/3/4 grade-matched materials and grants 10 Crafting XP. This is 480 XP to craft all 48 once, before any other Crafting sources.
- Tier V advancement consumes 12 each of Grade-IV Metal, Fiber, Timber, and Cores per attempt, with 20% success. Expected attempts are 5; success probability is 48.8% by three attempts, 67.232% by five, and 89.2626% by ten. The long-tail risk is intentional scarcity unless the owner decides otherwise.
- Floor IV rarity weights are Common 88%, Uncommon 11%, Rare 1%, with 39% modifier chance. Floor V approach weights are 82%, 15%, 3%, with 40% modifier chance. These authored rolls were not sampled in a long-run inventory simulation.
- Alchemy awards 10 XP for Healing Potion, 15 for Smoke Bomb, and 20 for Mana Potion crafting; mastery output multipliers are 2x/3x/4x at levels 25/60/100 for eligible recipes. Enchanting levels at 25 XP per level; applying/extracting an affix awards 10-50 XP by grade, with 5 XP per grade for each newly learned affix. Duplicate knowledge does not repeat that discovery bonus. These loops were inspected, not transaction-simulated.
- Current authored Alchemist offers are Healing Potion 9g (Merchant 12g), Mana Potion 15g (20g), Smoke Bomb 9g (12g); common ingredient offers are 3g Alchemist / 4g Merchant, Magic Reagent and Aether Dust 6g / 8g. The Return Talisman is Merchant-only at 100g. Vendor stock is finite and sale-fed as authored. Purchase/crafting cadence and long-term gold/material balances were not simulated; no price or profession adjustment is proposed from incomplete transaction data.

### Supplies and Expeditions

Current carry capacity is six items. Healing Potion restores 40% maximum HP; Mana Potion restores 30% maximum Mana. Smoke Bomb and Return Talisman are existing extraction tools. The B2.1 combat/route stress policies did not consume supplies, so those attrition results are conservative for supply use. B2.2A exercised a real purchase, pack, use, extraction return, repack and save/reload; the supplementary campaign trace used that system and finished with one later Healing Potion reward. Neither one-run trace quantifies long-term supply sustainability or economy variability.

Expedition contracts remain 100 maximum energy, 10 per assignment, one energy per 540 seconds, 20-minute duration, and Training rewards 20% of secured base XP collectively. The supplementary campaign trace exercised one Floor IV-compatible Training assignment with the real launch, energy deduction, elapsed-time calculation, outing settlement, report claim and reload path. Its audit clock advanced the required 20 minutes deterministically; it did not wait in real time. One assignment does not qualify offline regeneration, clock rollback, or report-economy balance. No energy/reward change is proposed.

## Findings

| ID | Severity | Finding | Disposition |
| --- | --- | --- | --- |
| B2-F1 | Resolved by owner clarification | Level 75-250 builds overpower the tested early-campaign content after extensive development. | Intentional overleveling reward. Preserve the XP curve, three GP per level, enemy profiles, Tier V rarity, and Momentum; no gameplay change. |
| B2-F2 | P2, material risk; not proven impossible | Across the 50-failure chronological matrix, all 27 non-Branoc runs stopped at Surface while Branoc reached Hub in 9/9. Follow-up strategy searches found 0/48 Azhvielle, 0/48 Zhaivra and 2/48 Joruun authored-lineup Hub reaches. Stalls included Azhvielle at the Goblin Pair before the first Rest and all three at the final boss; two Zhaivra cases stopped at the Shaman Pair. | Material starter disparity remains. A Surface-local Goblin Lord add reduction is the strongest measured candidate, but does not resolve the earlier Azhvielle/Zhaivra stalls in every policy. Owner must decide whether to approve that candidate, request a separate early-node counterfactual, or accept the challenge as designed. No implementation is authorized. |
| B2-F3 | P3, watch | Some legal pairs are weaker in the Floor III ordinary-fight sample; all six still won at least 12/27 trials there under the tested policy. | Differentiation is present; no pair-lock or numerical correction is justified by three seeds. |
| B2-F4 | Informational; one campaign trace | Static projections show uneven grade-family supply and a Tier V geometric long tail. B2.2A verified early transactions; a separate Branoc-started trace reached Floor V through real recruitment, potion purchase, equipment, component crafting, and a Training report claim. | No exploit or confirmed economy defect found. One seed ended with 921g and adequate rewards, but does not establish long-run balance or average affordability. |

No confirmed P0/P1 gameplay defect was identified. The fresh-start Surface disparity is nevertheless material: bounded policies repeatedly fail to give Azhvielle or Zhaivra Hub access, and only rare Joruun policies do so on the authored lineup. This does not prove an impossible route, but the counterfactual and decision traces support an owner-level Surface review. The audit also found no dominant infinite vendor arbitrage and no failure of the authored Tier V rarity contract. All conclusions remain bounded by the stated policies and seeds.

## Adjustment Disposition

No global gameplay adjustment is recommended. The owner has explicitly settled the overleveling intent and rejected both blanket Tier III HP multipliers and reducing Growth Points. The earlier sensitivities remain closed; the Surface-only candidate below is new measurement evidence for owner review, not authorization to implement.

| Topic | Current value | Candidate / prior sensitivity | Measured consequence / tradeoff | Disposition |
| --- | --- | --- | --- | --- |
| Preserve current B1 | Existing XP curve, three GP per level, authored enemy profiles | No change | Overleveling earlier content is an intentional reward under the owner's clarification. | Preserve; no high-level correction. |
| Tier III HP sensitivity A | Authored HP unchanged | Historical 1.5x HP sensitivity | One-seed shadow test worsened Level 25 Floor IV attrition and still did not make Level 75 routes demanding. | Rejected by owner. |
| Tier III HP sensitivity B | Authored HP unchanged | Historical 2x HP sensitivity | One-seed shadow test severely worsened Level 25 completion and still left Level 75 routes successful. | Rejected by owner. |
| Growth-point sensitivity | 3 GP per level | Historical 2 GP arithmetic | Would change the sealed M3 progression curve across every campaign tier. | Rejected by owner; preserve 3 GP per level. |
| Surface starter access | Goblin Lord + Goblin + Goblin Warrior; 365 combined HP; 300 XP/18g/4 Scrap + Core | Remove the Warrior only: Lord + Goblin; 280 combined HP; 240 XP/13g/3 Scrap + Core | Three-seed sensitivity improved Azh 0/3 to 3/3, Zha 0/3 to 2/3, Jor 1/3 to 3/3; a targeted Zha search reached 17/24. Earlier Azh and Zha stalls remain. | Owner review only; not approved for implementation and not a complete correction. |
| Supply/outing economy | Six-item carry capacity and current prices/effects | No numerical proposal | One supplementary Branoc trace paid 195g in recruitment, bought/used a Healing Potion, bought/equipped a Field Helm, completed Floors II-V, and claimed Training XP. It finished with 921g and one Potion in storage. | No price or capacity change proposed; repeat-seed and long-run economy remain unmeasured. |

The HP sensitivities changed only in-memory enemy instances inside the historical measurement run; no catalog, source value, or test fixture was modified. The Growth Point row is arithmetic against the existing per-level rule, not a gameplay simulation. Both are closed as rejected options.

## Owner Disposition Gate

B2.1, B2.2A, and B2.2B measurement are complete. B2 remains OPEN; B2.3 and M9 remain unauthorized. The Surface evidence has two distinct unresolved parts: repeated boss stalls across all three non-Branoc starters, plus earlier Goblin Pair/Shaman Pair stalls for Azhvielle and Zhaivra. The tested removal of the Goblin Warrior from the boss is a promising but incomplete candidate.

Owner review should determine whether to continue with this narrowly measured boss-composition candidate, authorize a separate bounded counterfactual for the earlier Azhvielle/Zhaivra encounter stalls, or direct another Surface-local solution. The composition candidate reduces XP, gold, and Scrap as documented; any additional Rest placement or encounter edit has not been measured here.

The one-seed Branoc journey demonstrates that current progression, supply, expedition, and Floor V systems can complete a campaign; it does not settle Surface viability for the other three starts or establish statistical campaign balance. Keep the XP curve, 3 GP/level, Tier V rarity, Momentum, and unrelated global values unchanged.

**STOP:** This report authorizes no gameplay or numerical changes. Keep B2 open pending owner disposition. B2.3 remains unauthorized; M9 remains separate and has not started.

## B2.2D Starting Survivability and Advancement Sensitivity

**Status:** Supplementary diagnostic measurement complete; all-starter viability remains unresolved. No production values were changed. B2 remains OPEN; B2.3 and M9 remain unauthorized.

### Method and Scope

The study restarted from `create_new_game()` for each run and used the qualified B1 session, Battle, combat resolver, level progression, retry recovery, and settlement paths. It recorded the actual level, unspent Growth Points, attributes, purchased stat points, skills, HP, Mana, equipment, enemy composition, combat events, and resource states at encounter entry and exit. Same seeds were paired across configurations. No starting resources, rewards, or progression were fabricated.

The main archive contains 360 C0-C3 advancement/combat scenarios, 30 single-relic sensitivity scenarios, and 23 selected 50-defeat extensions. Its advancement policies are `skills_first`, `constitution_only`, `attributes_first_specialist`, and `attributes_first_balanced`. Skills-first has three Growth Point profiles; the non-skill policies use the profile appropriate to their definition. Azhvielle has two representative strategies in the main matrix, so some denominators differ. The supplement adds a 48-run C1 Protection policy matrix (three seeds for every Drifter/policy), six Branoc Brace comparisons, three matched Azhvielle C0 Protection runs, six Azhvielle C2/C3 skills-first cost comparisons, and 36 selected retry extensions. The 50 limit is per encounter; total defeat counts can include losses at earlier nodes.

Configuration meanings are unchanged: C0 = Surface Momentum on/current Mana costs; C1 = Surface Momentum off/current costs; C2 = Momentum on/experimental Azhvielle costs; C3 = Momentum off/experimental costs. Momentum-off applies to both factions on the Surface only; the real runtime returns to the normal shared Momentum system on Floor I. Experimental Azhvielle costs are diagnostic only: Gloamweight Sepulcher 3, Mournglass Bloom 2, Gravemantle Rupture 5 Mana, versus current costs 8/6/12.

The temporary diagnostic overlays were independent: Vitality adds 30 current/maximum HP; Protection reduces incoming Drifter damage by 20% after existing mitigation, including enemy-attributed DoT, with a one-damage minimum; Arcane Reserve adds 40 current/maximum Mana. Combined Vitality+Protection was tested separately. Overlays were removed at the Surface outing boundary, did not alter permanent stats or saved state, and were never added to production equipment.

### Advancement and C0-C3 Findings

The repeated early stalls remain sensitive to advancement. The table shows the Constitution-only policy without a relic, matched over the three seeds. Each cell is Hub arrivals / scenarios, with total defeats in parentheses. Azhvielle has six cases per cell because both her freeze and arcane plans were included; the other Drifters have three.

| Drifter | C0 | C1 | C2 | C3 |
| --- | ---: | ---: | ---: | ---: |
| Branoc | 3/3 (0) | 3/3 (0) | 3/3 (0) | 3/3 (0) |
| Azhvielle | 0/6 (64) | 0/6 (52) | 1/6 (75) | 0/6 (62) |
| Zhaivra | 1/3 (24) | 2/3 (21) | 1/3 (24) | 2/3 (21) |
| Joruun | 3/3 (7) | 3/3 (2) | 3/3 (7) | 3/3 (2) |

For the policy-matched C1/no-relic cases, Branoc and Joruun cleared the Surface in 3/3 seeds; Zhaivra reached the Hub in 2/3; Azhvielle's arcane-loop plan reached the final boss in only one of three seeds and failed there. Azhvielle's other C1 skills-first runs also stopped at the Warrior Pair, Goblin Pair, or Warrior Solo depending on strategy and seed. Turning Surface Momentum off reduced several defeat totals, but did not alone resolve the early-starter disparity. Experimental Mana costs alone likewise did not produce reliable all-starter access.

The Constitution-only policy is diagnostic, not a progression recommendation. At the first Warrior Pair, the Drifter had reached Level 2, spent all three available Growth Points on Constitution, and had bought no new skill. That changed Constitution as follows: Branoc 14→17, Azhvielle 7→10, Zhaivra 8→11, and Joruun 10→13; other base attributes were unchanged. This allocation materially improves the test outcomes, but the fact that it is required for the only across-the-board 8-defeat success is itself a discoverability and build-diversity concern.

### C1 Protection Policy Matrix

The following matched-seed results use C1, current Azhvielle costs, and the 20% Surface Protection overlay. Each cell is Hub arrivals / 3 runs, unique target-encounter victories / 12, total defeats. The representative strategies were Branoc Brace/Ironwake, Azhvielle Arcane Loop, Zhaivra Prepared Poison, and Joruun Storm Full.

| Advancement policy | Branoc | Azhvielle | Zhaivra | Joruun |
| --- | --- | --- | --- | --- |
| Skills-first | 3/3; 12/12; 1 | 0/3; 9/12; 37 | 0/3; 9/12; 28 | 0/3; 9/12; 25 |
| Constitution-only | 3/3; 12/12; 0 | 3/3; 12/12; 5 | 3/3; 12/12; 0 | 3/3; 12/12; 0 |
| Attributes-first specialist | 3/3; 12/12; 0 | 0/3; 7/12; 39 | 1/3; 10/12; 27 | 0/3; 9/12; 27 |
| Attributes-first balanced | 3/3; 12/12; 0 | 0/3; 9/12; 31 | 2/3; 11/12; 18 | 0/3; 9/12; 24 |

Extending promising final-boss stalls to 50 failed attempts per encounter did not rescue skills-first Azhvielle, Zhaivra, or Joruun: each remained 0/3 Hub arrivals. Azhvielle's three specialist/balanced attribute-first cases also remained incomplete at that bound. Zhaivra's balanced build reached 3/3 only after the extended run, with 11 total defeats in the rescued seed. Joruun's balanced build reached 2/3 within eight defeats and 2/3 after extension; the remaining seed was still capped. Thus the Protection overlay is meaningful but not sufficient for ordinary advancement policies.

Under the tested Constitution-only policy, the smallest successful lab package was C1 plus the 20% Surface Protection overlay, with current Mana costs: all four Drifters reached the Hub and cleared all 12 target encounters in all three seeds, within the eight-defeat bound. That is a reproducible success condition, not yet a credible product resolution: it depends on spending every early Growth Point on Constitution and, for Azhvielle, the successful route still required five total defeats across three seeds. C0 plus Protection and Constitution-only also produced Azhvielle Hub arrival in all three seeds only after extending one seed to 50; the defeat totals were 3, 4, and 10. C1 substantially reduced retries for her in this build.

### Relic and Character-Mechanic Results

The initial single-relic comparison used each Drifter's policy selected from paired C0 no-relic runs; it did not force the same advancement policy across characters. Under that selection, Vitality did not resolve the non-Branoc failures. Protection produced Hub arrival in 3/3 seeds for Zhaivra and Joruun, while their Vitality results were 0/3 and 1/3 respectively. Branoc arrived 3/3 with either Vitality or Protection. Azhvielle reached 0/3 with Vitality, Protection, or Arcane Reserve under her selected skills-first policy. Her C0 Vitality+Protection combination also failed to provide reliable access. Arcane Reserve was tested for Azhvielle and Joruun only; it yielded 0/3 and 2/3 Hub arrivals respectively under those selected policies.

The expanded Protection matrix verified class-specific combat choices in the actual runtime. The added Branoc Brace policy used 29 Brace actions and 58 Ironwake Dismemberment actions in each three-seed Surface set and reached the Hub 3/3 without any relic or defeats. The candidate-path controllers used Azhvielle's Arcane Loop, Zhaivra's Prepared Poison/Infused Barb, and Joruun's full Storm setup/payoff. These are distinct tactical routes; the evidence does not show that their successful advancement policy is obvious to a new player.

### Azhvielle Resource and Pressure Check

With Protection and Constitution-only advancement, current-cost C1 Azhvielle reached the Hub 3/3 with five total defeats. Paired C3 runs (Momentum off, experimental 3/2/5 costs) reached 3/3 with one total defeat. Neither arm recorded insufficient-Mana actions or zero-Mana turns. In the C1 skills-first Protection matrix, Azhvielle entered the final boss with full Mana and repeatedly failed to defeat its first enemy; the three-seed set remained incomplete after 50 attempts per boss encounter. The C2 skills-first seed that stopped at Elite Patrol was not extended because it had only cleared two target encounters; its two final-boss stalls were extended to 50 and remained incomplete. All three C3 final-boss stalls were extended to 50 and remained incomplete. The cost reduction therefore improves the successful Con-only route's effort but does not repair the skills-first bottleneck. The evidence does not justify adopting the experimental spell prices as the solution.

Across the C1+Protection, Constitution-only boss attempts, mean resolved incoming damage per enemy action phase / outgoing HP damage per player attack / attacks to first enemy defeat / healing restored per attempt were approximately: Branoc 9.6 / 14.6 / 25 / 137; Azhvielle 10.7 / 8.6 / 41 / 655; Zhaivra 11.8 / 14.7 / 24 / 206; Joruun 6.4 / 19.0 / 7 / 109. These averages include retry attempts where present; Azhvielle's boss average includes four attempts across the three runs. Maximum consecutive Defend actions were three for Azhvielle and Joruun in at least one attempt, and zero for Branoc reference and Zhaivra in this selected policy. The separate Brace policy exercised Branoc's authored defense/payoff. The largest remaining disparity is Azhvielle's slow boss damage and substantial healing demand, not inability to purchase or spend Mana.

The archive also records per-encounter entry/exit HP and Mana, Growth Point expenditure, skills, move/event counts, first-enemy kills, healing, defenses, enemy action phases, and failed/retried attempts. DoT and direct-damage accounting follows the resolved combat events, rather than a parallel simulator.

### Adjustment Ledger and Disposition

| Candidate | Exact diagnostic value | Evidence | Assessment |
| --- | --- | --- | --- |
| Surface Momentum boundary | Disabled on Surface for both factions; normal M7 Momentum remains from Floor I | C1 reduced retry pressure in some comparisons; with Protection and Con-only, four characters reached 3/3 within the cap | Consistent with the intended Surface-to-Floor-I boundary, but not sufficient without a highly defensive allocation |
| Temporary Surface protection | 20% incoming damage reduction, one-damage minimum; no persistent stat or save change | Strongest single relic sensitivity; improved Zhaivra/Joruun C0 access and supports the C1 Con-only path for all four | Smallest successful lab package when combined with Con-only Growth Point spending; still not enough for skills-first viability |
| Vitality | +30 maximum/current HP, Surface-only | Generally weaker than Protection for Zhaivra and Joruun; did not rescue Azhvielle's selected policy | Do not prefer over Protection on this evidence |
| Arcane Reserve | +40 maximum/current Mana, Surface-only | Did not provide reliable Azhvielle access; Joruun 2/3 under selected C0 policy | No broad need demonstrated |
| Azhvielle Mana costs | Gloamweight 3, Mournglass 2, Gravemantle 5 | Reduced losses in a Con-only+Protection comparison, but skills-first remained 0/3 even with the experimental costs and 50-attempt extension | Keep as a diagnostic candidate only; not a viability fix |
| Early Growth Point behavior | Spend all three level-up points on Constitution | Only tested advancement policy with 3/3 completion for every starter under C1+Protection | Not a product adjustment; the shared optimization signal is a warning that skill-first/specialist builds lack credible Surface access |

**Disposition:** B2.2D found no adjustment set that demonstrates credible, reasonably discoverable all-starter viability across the tested advancement policies. The smallest bounded success condition is C1 + 20% Surface Protection + Constitution-only early advancement, but this is not recommended for implementation as a completed fix because it suppresses early skill investment and leaves Azhvielle's boss slow. The 3/2/5 Mana costs do not resolve that underlying problem. No starting attributes, resource scaling, encounter compositions, rewards, Rest positions, or production mechanics were changed. Further Surface-local design or counterfactual work requires owner direction; the prior Goblin Warrior removal candidate was not retested or expanded under this authorization.

### Evidence and Qualification

The archives were generated against B1 baseline `fdfa0a9b3ddc9dcf1ef41680ce411c35e4b1ff92` using Python 3.12.14 and paired seeds `20261201`, `20261202`, and `20261203`.

- Main 360-run advancement/C0-C3/relic archive: `docs/current/milestones/b2-2d-surface-advancement-relic-experiment.json.gz`; SHA-256 `D42D6A0EAFB17F4B868F91B130E6BA09413CA6DDDA11A913FA28B121C38BCEA5`.
- Fixed-policy combined Vitality+Protection follow-up: `docs/current/milestones/b2-2d-azh-vitality-protection-followup.json.gz`; SHA-256 `7EE733D165166E4423B9BBE29C4431EC0569AEC73E10EA7DDC82A86B58624E07`.
- Expanded policy/retry follow-up: `docs/current/milestones/b2-2d-azh-vitality-protection-policy-followup.json.gz`; SHA-256 `3E67216AAA7C4FDB7DA84B7F60713E5E81BF25C38A1870BBEDEB2D2921EC72F7`.

The supplemental archive embeds the exact generator/harness SHA-256 values, source archive digest, run command, runtime version, scenario summaries, and full traces. Measurement changes are confined to audit tools, their tests, this report, and generated evidence; no gameplay or authored numerical source changed. MicroPython qualification is not applicable because the shared runtime and production code were untouched.

**STOP:** B2 remains OPEN. This evidence authorizes no production adjustment. B2.3 and M9 remain unauthorized pending owner disposition.

## B2.2E | Surface Encounter Pressure

**Status:** Diagnostic evidence delivered for owner review. No gameplay or authored content changed.

The study used the approved B2.2D evidence baseline `8ceb955dc6b11e925a27f686cbe2942156b24fc4`, the live Python `create_new_game` / `OverworldSession` / `Battle` / reward / recruitment paths, skills-first specialist advancement, Surface Momentum disabled for both factions, paired seeds `20261201`-`20261203`, and an eight-failure-per-encounter cap. The temporary 20% Protection overlay was applied only to the Surface diagnostic scenarios and was not persisted.

The 258 scenarios comprise 120 four-Drifter composition cases, 30 Azhvielle experimental-cost cases, 60 Arcane Loop pressure cases comparing current and experimental Mana costs, and 48 focused Arcane target/action cases. The primary Azhvielle viability policy is the previously measured `freeze_budgeted` policy; Arcane-specific measurements use `arcane_loop`. This separates a reasonable Frost-control route from explicit testing of Arcane setup/payoff and targeting.

### Hub Access

Each cell is Hub arrivals out of three paired seeds, ordered Branoc / Azhvielle / Zhaivra / Joruun. All primary cases use the current authored Mana costs; `Protection` is the diagnostic 20% incoming-damage candidate.

| Counterfactual roster | No Protection | Protection |
| --- | --- | --- |
| Authored | 2/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 0/3, 0/3 |
| Warrior Pair: one Warrior replaced by Goblin | 3/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 0/3, 0/3 |
| Shaman Pair: one Shaman replaced by Goblin | 2/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 0/3, 0/3 |
| Goblin Lord: Warrior removed | 2/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 2/3, 0/3 |
| All three changes | 3/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 1/3, 1/3 |

Every Hub arrival in this table had the real 65g first-recruitment offer available and affordable under the test-only battle override. No composition package met the requirement for credible access by all four starters. The Warrior Pair change did not improve non-Branoc Hub access in these paired runs. The Shaman Pair change alone showed no non-Branoc Hub arrival. Removing the Lord's Warrior produced the strongest isolated result for Zhaivra under Protection, but did not resolve Azhvielle or Joruun in the primary policy.

### Azhvielle Audit

The primary Frost-budgeted skills-first policy reached the Goblin Lord in many cases but won none of 152 recorded Lord attempts at current costs; the same policy with the experimental 3/2/5 costs also produced no Hub arrival in its 30 scenarios. Failures elsewhere included the Warrior Pair, Shaman Pair, and Elite Patrol. The experimental costs therefore did not repair the measured access problem.

The separate Arcane Loop audit verified that the harness actually selects Gravemantle Rupture to establish its authored setup, then consumes Overcharge with another spell. The authored move profile is Gloamweight Sepulcher (15 power, 86% accuracy, 8 Mana), Mournglass Bloom (12, 90%, 6 Mana), Gravemantle Rupture (17, 80%, 12 Mana), and Causality Nullwake (30, 100%, Super). The Goblin Lord's tested base mitigation is 1 against magical and 2 against hybrid damage; this is not unusually high. Observed Arcane Loop hit rates were close to authored accuracy: roughly 80-81% for Gravemantle, 85-88% for Gloamweight, and 94-99% for Causality Nullwake. Misses contribute, but the evidence does not identify them as the sole bottleneck.

Target selection materially changed output. In the authored Lord encounter, Arcane Loop damage per player attack averaged 18.5-19.5 with adds-first targeting and 24.0-26.4 with Lord-first targeting, depending on the action policy. Lord-first attacks still did not defeat the authored boss in the paired target comparison. For the two-enemy Lord roster plus Protection, Lord-first pressure produced one Hub arrival in six paired journeys (seed `20261202`); it is an isolated success, not robust viability.

The experiment also compared guarded/control-first play with an aggressive pressure policy that Defends zero times and heals at a lower HP threshold. Guarded Arcane cases spent actions on healing and Defend; removing Defend increased offensive output but did not clear the authored Lord. Arcane setup and payoff were repeatedly triggered, and Lord-first targeting improved their practical focus. Some setup/payoff target changes occur after the setup target has already fallen, so they are not all wasted actions. This indicates a real target-priority opportunity, while leaving survivability and total enemy pressure unresolved.

Across 120 Arcane pressure Lord attempts per Mana profile, current costs averaged 19.5 HP damage per attack and about 110 Mana spent per attempt, with no victories. Experimental costs averaged 20.4 damage per attack and about 67 Mana spent, also with no victories. Lower costs improve resource efficiency but did not establish a reliable kill. The level-7 Azhvielle boss attempts had about 28 Intelligence after skill-first advancement; the result is not explained by failing to invest in her role or by a complete lack of Arcane execution. The measured issue is the combination of incoming pressure, time needed to remove enemies, and targeting/action choices. No spell-power change is supported by this study alone.

### Reward and Economy Consequences

The following are base per-enemy catalog totals if the canonical encounter roster is changed. XP recipients still receive existing individual Intuition adjustments.

| Encounter | Authored roster payout | Proposed roster payout | Base change |
| --- | --- | --- | --- |
| Warrior Pair | 120 XP, 10g, 2 Goblin Scrap | 100 XP, 8g, 2 Goblin Scrap | -20 XP, -2g, no item change |
| Shaman Pair | 180 XP, 14g, 2 Goblin Scrap | 130 XP, 10g, 2 Goblin Scrap | -50 XP, -4g, no item change |
| Goblin Lord | 300 XP, 18g, 4 Goblin Scrap, 1 Goblin Lord Core | 240 XP, 13g, 3 Goblin Scrap, 1 Goblin Lord Core | -60 XP, -5g, -1 Goblin Scrap |
| All three | - | - | -130 XP, -11g, -1 Goblin Scrap |

The test-only override replaced battle participants but deliberately left the canonical `EncounterSpec` unchanged. Actual encounter payout therefore stayed authored, as required for a combat-isolation experiment. In production, `get_encounter_rewards()` and `get_encounter_item_rewards()` derive payout from that canonical roster; changing it would apply the base deltas above without any separate reward edit. The current Surface return banks 75g and first recruitment costs 65g. The all-three roster change projects 64g, one gold short of recruitment; the individual changes project 73g, 71g, and 70g respectively. This is a material progression/economy consequence, not a reason to silently increase rewards.

### Disposition

No complete adjustment package is recommended for implementation: all-starter access remains unmet. The smallest promising partial candidate for further owner review is the Lord Warrior removal with the existing 20% Protection sensitivity; it reached 5/12 primary cases (Branoc 3/3, Zhaivra 2/3, Azhvielle 0/3, Joruun 0/3), plus the single separate Azhvielle Lord-first success. It does not meet the stated acceptance target. The combined three-composition package with Protection also reached only 5/12 and would reduce the first-outing gold projection below the 65g recruitment cost.

Further work should stay Surface-local and focus on the remaining starter-specific stalls, especially the Goblin Lord/Warrior Pair pressure and the early-route failures seen under Arcane targeting. Any next proposal must preserve early skill investment and demonstrate all-four access without making Constitution-only investment mandatory. No production changes, reward adjustments, or new relic/equipment mechanics were made. B2 remains OPEN; B2.3 and M9 remain unauthorized.

### Evidence

- Deterministic full-trace archive: `docs/current/milestones/b2-2e-surface-encounter-pressure.json.gz`; SHA-256 `15E24A78FF5516954F81353A911CD9C2A4FBB718BFE0BAB924E94387AF5974FA`.
- 258 scenarios; three paired seeds; eight failures per encounter; Python 3.12.14.
- Reproduction: `python root/tools/b2_2e_surface_encounter_pressure.py --output docs/current/milestones/b2-2e-surface-encounter-pressure.json.gz`.
- The archive records the exact measurement-tool and harness digests, scenario settings, progression, battles, retries, actual reward settlements, recruitment eligibility, and Azhvielle spell/Arcane traces.
- Focused audit tests: 35 passed. No MicroPython matrix was required because production/shared-runtime files were not changed.

**STOP:** This is measurement evidence only. B2 remains OPEN; B2.3 and M9 remain unauthorized pending owner disposition.

## B2.2F | Surface Difficulty Calibration

**Status:** Diagnostic profile returned for owner review. No production gameplay, authored content, rewards, progression, Drifter attributes, or combat kits changed.

The experiment started each journey from New Game and used the qualified B1 gameplay baseline `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`, with the current B2 measurement worktree at `39f34505704bfb29e8550418f014bc0553fb333c`. All scenarios disabled Surface Momentum for both factions, then used the existing Python session, encounter, combat, recovery, reward, and recruitment paths. Seeds `20261201`-`20261203` were paired across settings. Every scenario was capped at eight defeats per encounter; capped and incomplete journeys remain in the evidence.

The damage-only stage contains 144 journeys: four enemy-attributed resolved-damage settings (100%, 80%, 65%, 50%) × four starting Drifters × three advancement policies × three seeds. The 80% setting uses the same 20% reduction amount as the prior diagnostic Protection candidate, but applies it at the final resolved-damage boundary for a directly comparable percentage test; it is not a production item or a simulation of Protection's earlier mitigation ordering. The other percentages use the same boundary. Positive damage is floored to an integer with a one-damage minimum. The source filter excludes player-attributed damage. An additional 108 journeys tested enemy HP at 80%, 65%, and 50% with enemy damage left at 100%; only live enemy instances were adjusted, not catalog definitions.

Policies retain the prior B2 definitions: `skills_first`; `attributes_first_balanced` (alternating Constitution and role attribute, without purchasing skills); and `constitution_only`. The balanced policy is not a skill-purchasing build. Character strategies were Branoc Brace/Ironwake, Azhvielle budgeted Freeze, Zhaivra prepared Poison/Infusion, and Joruun full Storm setup/payoff, each with its established character-specific target/action policy. The three-defeat-per-encounter threshold below is a diagnostic description of a modest retry profile, not an approved product rule.

### Damage Results

Cells are affordable first-recruitment offers out of three paired seeds, in order Branoc / Azhvielle / Zhaivra / Joruun. “Affordable” means the real offer was available at the recorded shared-gold balance; it does not claim the recruit was purchased.

| Enemy damage remaining | Skills-first | Balanced attributes | Constitution-only |
| ---: | --- | --- | --- |
| 100% | 2/3, 0/3, 0/3, 0/3 | 0/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 2/3, 3/3 |
| 80% | 3/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 2/3, 0/3 | 3/3, 3/3, 3/3, 3/3 |
| 65% | 3/3, 0/3, 0/3, 0/3 | 3/3, 0/3, 3/3, 3/3 | 3/3, 3/3, 3/3, 3/3 |
| 50% | 3/3, 0/3, 3/3, 1/3 | **3/3, 3/3, 3/3, 3/3** | 3/3, 3/3, 3/3, 3/3 |

At 50% damage with balanced attributes, all 12 journeys reached the Hub with an affordable 65g first-recruitment offer. Every run retained the authored 75g Surface return, ended at level 9, and had no more than one total defeat (Azhvielle: 1, 1, 0; Branoc, Zhaivra, Joruun: 0 in each of their three runs). No retry cap was reached. Thus 50% is the highest tested damage setting (least reduction) that passed this specific all-starter balanced-policy screen; 65% failed because Azhvielle reached 0/3. At 80%, the balanced policy also failed for Azhvielle and Joruun, while Zhaivra reached only 2/3.

That result does **not** establish reliable access for skills-first advancement. Even at 50%, skills-first produced Azhvielle 0/3 (all three journeys reached the eight-defeat cap at the Goblin Lord), Joruun 1/3 (two cap-reaching runs), and Zhaivra 3/3 but with one seed requiring seven defeats at a single encounter. A stricter diagnostic screen requiring both skills-first and balanced advancement to achieve at least 2/3 affordable arrivals for every starter therefore has **no passing damage setting**. The 50% candidate demonstrates a non-Constitution-only route, but it does not demonstrate that early skill purchases are robustly viable. Constitution-only reached all four 3/3 at 80%, but remains a comparison policy, not a recommended forced build.

### Enemy HP Sensitivity

Reducing only live Surface enemy HP while leaving resolved incoming damage at 100% did not produce all-starter access. Across the 80%, 65%, and 50% HP settings, Azhvielle remained 0/3 in the balanced policy; at 50% enemy HP she reached only 1/3 under Constitution-only. No HP-only setting passed the four-starter screen. This separates a large incoming-damage-pressure effect from simply shortening fights through lower enemy HP. The HP experiment did not combine reduced HP with reduced damage.

### Economy and Scope

At the successful 50%-damage balanced-policy endpoint, the authoritative journey retained 75g and the recruitment offer cost 65g, leaving the established 10g difference. The measurement did not alter or supplement gold, drops, inventory, or recruitment rules. The Surface enemy roster and rewards were unchanged. Normal shared Momentum remains the intended dungeon behavior; this experiment only disables it on the Surface as instructed.

The reported values are diagnostic multipliers applied to enemy-attributed resolved damage for Surface instances only. They are not proposed global enemy-stat changes, and no conclusion is made about their effect on Floor I or later difficulty. The HP sweep similarly changed only scenario-local enemy instances. Enemy status damage was included in the source-aware instrumentation, but no enemy-attributed status-damage ticks occurred in the recorded Surface scenarios.

### Recommendation and Limits

**Candidate for owner consideration:** 50% of current enemy-attributed resolved damage on the Surface, with the existing roster and reward economy unchanged. It is the only tested damage-only setting that delivered 3/3 affordable recruitment access for every starter under the balanced attribute policy, with zero to one defeat per journey. HP reduction alone was insufficient.

This is a severe Surface-only reduction and leaves a meaningful limitation: it does not make skills-first Azhvielle viable, and it does not make skills-first Joruun reliable. If the acceptance target requires early skill purchasing to work credibly for every Drifter, these measurements do not establish a passing profile; additional Surface-specific investigation or a narrower mechanic change would be needed. No production setting is approved by this report. B2 remains OPEN; B2.3 and M9 remain unauthorized.

### Evidence and Qualification

- Deterministic evidence archive: `docs/current/milestones/b2-2f-surface-difficulty-calibration.json.gz`; SHA-256 `07ADF6F81E7DF7CE2710158BDBA81DEB1F3679D44EBF0E5DF281FF7C1CC44CCD` (10,458,581 bytes).
- Scope: 144 damage-only journeys and 108 HP-only journeys; paired seeds `20261201`-`20261203`; Python 3.14.6.
- Reproduction: `python root/tools/b2_2f_surface_difficulty_calibration.py --output docs/current/milestones/b2-2f-surface-difficulty-calibration.json.gz`.
- The archive includes per-seed full session traces, encounter outcomes, progression, recruitment eligibility, local HP overrides, damage application evidence, and tool/harness digests.
- Focused B2.2 regression suites: 48 passed. No MicroPython matrix is applicable because production/shared-runtime code was not modified.

**STOP:** This is diagnostic evidence only. B2 remains OPEN. No production changes, B2.3 implementation, or M9 work are authorized.

### B2.2F Follow-up | Mixed Advancement Validation

**Status:** Follow-up evidence delivered for owner review. The provisional profile remains diagnostic only; no production values or gameplay code changed.

This follow-up used the same qualified B1 gameplay baseline, Surface-only 50% enemy-attributed resolved damage, disabled Surface Momentum for both factions, current Mana costs, no relic, full authored enemy HP, and unchanged encounters/rewards. It expanded the paired cohort from three to twelve seeds (`20261201`-`20261212`), running both mixed policies for each of the four starters: 96 New Game journeys through the authoritative gameplay/session and settlement path.

Both policies purchased each Drifter's eligible A01 and P01 skills through the real advancement service before investing remaining Growth Points:

- `skill_balanced`: the existing balanced cycle produced seven Constitution increases and six role-stat increases per run: Branoc Strength, Azhvielle Intelligence, Zhaivra Dexterity, Joruun Spirit.
- `skill_tempered`: the existing tempered cycles produced Branoc 9 Constitution / 4 Strength; Azhvielle 4 Constitution / 9 Intelligence; Zhaivra 4 Constitution / 9 Dexterity; Joruun 4 Constitution / 9 Spirit.

Thus both arms combine early skill purchases with meaningful Constitution and offensive/role-stat investment. The tempered cycle is more role-heavy for Azhvielle, Zhaivra, and Joruun, and more Constitution-heavy for Branoc. The prior `skills_first` result in the initial B2.2F matrix used specialist-only stat growth and was not this mixed policy.

Each cell reports affordable first-recruitment offers / 12 seeds, median total defeats among successful Hub arrivals, maximum total defeats among arrivals, and retry-cap runs.

| Mixed advancement | Drifter | Affordable offers | Median defeats | Maximum defeats | Retry-cap runs |
| --- | --- | ---: | ---: | ---: | ---: |
| Skill + balanced | Branoc | 12/12 | 0 | 0 | 0/12 |
| Skill + balanced | Azhvielle | 12/12 | 0 | 2 | 0/12 |
| Skill + balanced | Zhaivra | 12/12 | 0 | 1 | 0/12 |
| Skill + balanced | Joruun | 12/12 | 0 | 1 | 0/12 |
| Skill + tempered | Branoc | 12/12 | 0 | 0 | 0/12 |
| Skill + tempered | Azhvielle | 3/12 | 2 | 2 | 9/12 |
| Skill + tempered | Zhaivra | 12/12 | 0 | 2 | 0/12 |
| Skill + tempered | Joruun | 11/12 | 4 | 6 | 1/12 |

Every arrival had the unchanged 75g Surface return and an affordable 65g first-recruitment offer. All 96 journeys recorded both skill purchases plus spending in Constitution and the character's role stat. The skill-balanced profile had no retry-cap cases; no individual arrival required more than two total defeats. Under the role-heavier profile, Azhvielle's nine capped runs and Joruun's one capped run ended at the Goblin Lord. Azhvielle's three tempered successes required no more than two total defeats; Joruun's 11 arrivals had a median of four and a maximum of six.

### Follow-up Interpretation

The 50% Surface damage candidate now has repeatable evidence for one ordinary mixed build per starter: investing first in both an active and passive skill, then dividing remaining Growth Points between Constitution and the role stat reached all four Hubs in 12/12 paired runs apiece. This addresses the prior evidence gap where skill purchasing had only been combined with specialist-only stat allocation. It does not establish that every build succeeds: the more offensive tempered path was notably unreliable for Azhvielle and had one Joruun failure. The owner need not require that every allocation succeed, but the tested profile remains a very large Surface-only damage reduction and is not approved for implementation here.

**Recommendation for owner review:** retain 50% enemy-attributed resolved Surface damage as the leading candidate for the stated goal of credible all-starter viability with early skills and balanced survivability/offense investment. Do not change enemy HP, compositions, abilities, rewards, attributes, Mana costs, the 75g Surface return, or the 65g recruitment cost. Approval of the candidate is still a product decision; this evidence authorizes no B2.3 work.

### Follow-up Evidence and Qualification

- Deterministic trace archive: `docs/current/milestones/b2-2f-mixed-advancement-followup.json.gz`; SHA-256 `849D8DF358715F434CF55197394051F3D52298E6ECA37C90A194AC1CB01BA64C` (2,986,891 bytes).
- 96 scenarios: two mixed policies × four Drifters × twelve paired seeds; Python 3.14.6.
- Reproduction: `python root/tools/b2_2f_mixed_advancement_followup.py --output docs/current/milestones/b2-2f-mixed-advancement-followup.json.gz`.
- Focused follow-up tests: 4 passed. The complete root suite is recorded with the final implementation commit and hosted CI.
- The archive includes every seed's skill purchases, attribute expenditures, encounters, defeats/retries, recruitment offer and balance, damage application evidence, full gameplay traces, and source digests.

**STOP:** B2 remains OPEN. No numerical changes are approved. B2.3 and M9 remain unauthorized.

## B2.2G | Difficulty Refinement

**Status:** Paired diagnostic evidence delivered for owner review. No production gameplay or authored values changed.

The study used the qualified B1 gameplay baseline `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf` and the accepted skill-plus-balanced advancement policy from B2.2F. Each New Game journey purchased the eligible A01/P01 skills through the real advancement service, then followed the balanced seven-Constitution / six role-stat Growth Point allocation. The four existing character-specific combat strategies and paired seeds `20261201`-`20261212` were held constant.

The core matrix contains 192 journeys: 75%, 70%, 65%, and the established 50% Surface enemy-damage reference × four starters × twelve seeds. A separate 36-journey Azhvielle arm repeats the 75%, 70%, and 65% cases with the diagnostic 3/2/5 Mana costs. Surface Momentum remained disabled for both sides, enemy HP stayed at authored values, no relic was used, rewards and encounter compositions were unchanged, and the existing eight-defeat-per-encounter cap remained in force.

The diagnostic multiplier is applied only to enemy-attributed resolved damage to Drifters during the Surface, after combat resolution and before HP removal; the existing source-aware instrumentation also covers enemy-attributed status damage. It does not change enemy profiles, the canonical damage resolver, dungeon encounters, or production values. All four starters retained the real 75g Surface return and 65g first-recruitment offer.

### Hub Access and Pressure

Each cell reports affordable Hub arrivals / 12, median and maximum total defeats per seed, runs reaching the eight-defeat cap at one encounter, mean healing actions per journey, pooled actual HP damage per enemy action phase, and median current HP / Mana at Hub for successful arrivals. The pressure measure includes retries and reflects this particular character strategy and paired sample; it is not a standalone enemy-damage value.

| Enemy damage retained | Drifter | Hub / affordable | Defeats median / max; cap runs | Healing actions / journey | HP damage / enemy phase | Median Hub HP / Mana |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 75% | Branoc | 11/12 | 2.5 / 8; 1 | 51.42 | 8.79 | 89 / 4 |
| 75% | Azhvielle | 0/12 | 8 / 10; 12 | 33.00 | 11.27 | — |
| 75% | Zhaivra | 0/12 | 8 / 9; 12 | 21.08 | 12.19 | — |
| 75% | Joruun | 4/12 | 8 / 9; 8 | 27.50 | 11.65 | 112 / 4 |
| 70% | Branoc | 12/12 | 0 / 2; 0 | 26.33 | 6.86 | 91 / 4 |
| 70% | Azhvielle | 0/12 | 8 / 9; 12 | 36.92 | 10.68 | — |
| 70% | Zhaivra | 2/12 | 8 / 8; 10 | 22.00 | 10.98 | 36.5 / 2 |
| 70% | Joruun | 10/12 | 2.5 / 8; 2 | 18.42 | 9.98 | 100.5 / 5 |
| 65% | Branoc | 12/12 | 0 / 0; 0 | 15.42 | 5.65 | 90 / 4 |
| 65% | Azhvielle | 0/12 | 8 / 8; 12 | 45.92 | 9.78 | — |
| 65% | Zhaivra | 7/12 | 4 / 8; 5 | 21.17 | 9.55 | 29 / 2 |
| 65% | Joruun | 12/12 | 3 / 5; 0 | 17.00 | 8.68 | 106.5 / 2 |
| 50% reference | Branoc | 12/12 | 0 / 0; 0 | 11.17 | 4.62 | 114.5 / 4 |
| 50% reference | Azhvielle | 12/12 | 0 / 2; 0 | 21.17 | 6.18 | 63.5 / 46 |
| 50% reference | Zhaivra | 12/12 | 0 / 1; 0 | 8.17 | 6.05 | 41.5 / 2 |
| 50% reference | Joruun | 12/12 | 0 / 1; 0 | 6.33 | 4.92 | 108.5 / 2 |

Every failed journey in the 75%, 70%, and 65% core groups stopped at the authored Goblin Lord after reaching the per-encounter retry cap. At 75%, only Branoc reached the Hub in most seeds; at 70%, Branoc and Joruun did; at 65%, Branoc and Joruun reached 12/12, while Zhaivra reached 7/12 and Azhvielle 0/12. The 50% reference again reached the Hub with an affordable recruitment offer in all 48 core journeys, with zero to two defeats per run and no retry-cap cases. Branoc had no defeats in any of those twelve runs, showing the concern that this shared profile is comparatively forgiving for him.

### Azhvielle Mana-Cost Arm

All 36 experimental-cost journeys also reached the Goblin Lord and hit the retry cap: 0/12 Hub arrivals at each damage setting, identical to the paired current-cost cases. The 3/2/5 costs were applied and recorded, but the existing `freeze_budgeted` policy used only Mournglass Bloom; it did not cast Gloamweight Sepulcher or Gravemantle Rupture.

| Enemy damage retained | Hub current / experimental | Retry-cap runs current / experimental | Mournglass casts current / experimental | Mournglass Mana spent current → experimental |
| ---: | ---: | ---: | ---: | ---: |
| 75% | 0/12 / 0/12 | 12 / 12 | 554 / 554 | 3,324 → 1,108 |
| 70% | 0/12 / 0/12 | 12 / 12 | 543 / 543 | 3,258 → 1,086 |
| 65% | 0/12 / 0/12 | 12 / 12 | 540 / 540 | 3,240 → 1,080 |

The reduced costs cut recorded Mournglass Mana expenditure by two-thirds, but did not change spell casts, healing frequency, encounter outcomes, or Hub access. Neither profile produced a Mana-depleted turn or an action rejected for insufficient Mana in these scenarios. Thus these results do not support Mana cost as the cause of Azhvielle's measured stall, nor do they support 3/2/5 as a viability fix. This conclusion is limited to the tested strategy: the other two spells were not exercised in this arm.

### Disposition

No setting from 65% through 75% provided credible all-starter Hub access under this established skill-plus-balanced policy. The closest higher-difficulty result, 65%, left Azhvielle at 0/12 and Zhaivra at 7/12; the Azhvielle Mana-cost experiment did not change either outcome. The only tested setting with 12/12 affordable access for every starter remains the 50% reference, but it also produced no Branoc defeats and low defeat counts for the other starters. These data expose the intended difficulty-versus-viability tradeoff; they do not establish a satisfactory new shared percentage.

**Recommendation:** Do not select 65%, 70%, or 75% as an all-starter Surface profile on this evidence, and do not treat Azhvielle's Mana discount as a remedy for her present stall. Retain 50% solely as the viable comparison point while the owner decides whether that tradeoff is acceptable or whether a narrower Surface-local investigation is needed. No production setting or numerical change is approved. B2 remains OPEN; B2.3 and M9 remain unauthorized.

### Evidence and Qualification

- Deterministic full-trace archive: `docs/current/milestones/b2-2g-surface-difficulty-refinement.json.gz`; SHA-256 `6BF257005858BD40AF40306E44053EA4DCB4765774D2DDBFF141CD5F4DEDCACA` (9,802,833 bytes).
- 228 journeys: 192 core and 36 paired Azhvielle cost experiments; twelve seeds; Python 3.14.6.
- Reproduction: `python root/tools/b2_2g_surface_difficulty_refinement.py --output docs/current/milestones/b2-2g-surface-difficulty-refinement.json.gz`.
- The archive contains per-seed session/combat traces, progression, battle-entry and post-settlement resources, healing events, damage-source evidence, retry/Hub results, spell costs and usage, and exact tool/harness digests.
- Focused B2.2G tests: 2 passed. The root suite and exact hosted qualification are run against the final evidence candidate. No MicroPython matrix is required because production/shared-runtime code was not changed.

**STOP:** This is diagnostic evidence only. B2 remains OPEN; no production changes, B2.3 implementation, or M9 work are authorized.

## B2.3A | Azhvielle Starting Spell Economy Correction

**Status:** Owner-authorized, narrowly scoped production correction. This does not close B2 or authorize any other B2.3 work.

The canonical Azhvielle move costs are globally corrected as follows:

| Ability | Previous Mana cost | Approved Mana cost |
| --- | ---: | ---: |
| Gloamweight Sepulcher | 8 | 4 |
| Mournglass Bloom | 6 | 3 |
| Gravemantle Rupture | 12 | 6 |

The lower costs support the intended Frost and Arcane mechanics: three successful Mournglass applications now cost 9 Mana total, and Gravemantle Rupture followed by Gloamweight Sepulcher costs 10 Mana total. The change applies wherever these authored moves are used, not only on the Dungeon Approach.

Only the three authored `resource_cost` values change. Spell power, accuracy, scaling, Frost accumulation, Arcane Overcharge, Gravemantle Break, backlash, Instability, all resource capacities, starting attributes, other Drifter kits, enemy content, Momentum, Surface settings, progression, rewards, and economy remain unchanged. Existing weapon-component modifiers are not rebalanced; their effect is derived from the corrected canonical move costs under the existing projection rules. The sealed M8.2 component deltas remain intact, with their updated Gloamweight effective-cost consequence recorded in that package.

Historical B2.2 measurements and archives remain immutable records of the costs in effect when measured. Their diagnostic 3/2/5 experiment and references to the former 8/6/12 authored costs are not current product values.

**Boundary:** This approval covers only the three costs above. B2 remains OPEN; all other B2.3 adjustments, B2 closure, and M9 remain unauthorized.

## B2.3B | Mournglass Bloom AoE Feasibility Study

**Status:** Diagnostic study complete; no production AoE change is recommended. B2 remains OPEN.

The study uses the B2.3A baseline at `8a170b987f4b3e1425017dd5e8fad59b420e7ccb`, including the approved global Azhvielle Mana costs of 4/3/6 and Mournglass Bloom at 3 Mana. It evaluates the unchanged canonical control, a 33% secondary-damage / 25% secondary-Frost profile, and a 50% / 25% profile.

### Method

Phase 1 ran 18 authoritative New Game journeys: three profiles × 65% and 75% retained enemy-attributed Surface damage × paired seeds `20261201`–`20261203`. Both factions had Surface Momentum disabled. All journeys used Azhvielle's existing `freeze_budgeted` policy, skills-first balanced advancement, authored enemy HP/compositions/rewards, no relic, and the existing eight-defeat-per-encounter cap. The journey harness handled combat, healing, retries, recovery, rewards, and progression.

The control leaves Mournglass on the canonical resolver. Experimental casts retain that same primary resolution, then apply secondary damage through the existing `_apply_damage` path with the coefficient applied to scaled power before target defenses. Secondary hits cannot independently crit or add Mana, Super, or Momentum. Frost rolls are deterministic per scenario, cast, target, and purpose, isolated from the canonical battle RNG, and paired across profiles so extra splash checks cannot shift later primary hit/critical draws. An initial pilot with a shared random stream was discarded; only the isolated-stream rerun below is evidence.

Phase 2 contains 120 bounded cases: 36 single-cast AoE cases over levels 1/25/75 and one-to-four enemies; 36 same-level comparisons with Scepter Sweep, Gloamweight Sepulcher, and Gravemantle Rupture; 36 three-cast, no-enemy-response saturation cases over two-to-four enemies at neutral and maximum Drifter Momentum; and 12 passive/component sensitivity cases. It uses actual PlayerState XP, Growth Point, passive-purchase, equipment, and combat services. Enemies retain authored mitigation; their live HP is raised only to prevent a one-cast measurement from ending early. The three-cast cases are an upper-bound stress lens, not a normal battle simulation.

### Surface Outcomes

All six profile/damage groups reached the retry cap at `surface_goblin_lord`; none reached the Hub. Each group had 24 Goblin Lord attempts across three journeys, all losses, and no boss victory. Total defeats can exceed 24 because some journeys also lost an earlier encounter before reaching the Lord.

| Damage retained | Profile | Hub arrivals | Defeats total (mean/journey) | Mean primary damage/journey | Mean splash damage/journey | Mean damage/player action |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 65% | Control | 0/3 | 24 (8.0) | 618.3 | 0.0 | 3.67 |
| 65% | Conservative | 0/3 | 25 (8.3) | 673.0 | 258.3 | 4.27 |
| 65% | Moderate | 0/3 | 25 (8.3) | 632.3 | 408.7 | 4.33 |
| 75% | Control | 0/3 | 24 (8.0) | 622.0 | 0.0 | 4.11 |
| 75% | Conservative | 0/3 | 27 (9.0) | 686.3 | 264.7 | 4.81 |
| 75% | Moderate | 0/3 | 28 (9.3) | 675.3 | 428.3 | 5.09 |

| Damage retained | Profile | Mean enemy action phases | Mean healing actions / HP restored | First enemy defeated | Mean actions to first defeat* | Mournglass Mana / all-combat Mana per journey |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 65% | Control | 238.3 | 43.0 / 1,109.3 | 21/45 battles | 6.10 | 135 / 768.3 |
| 65% | Conservative | 280.7 | 54.0 / 1,397.7 | 21/46 battles | 7.81 | 138 / 1,071.3 |
| 65% | Moderate | 313.3 | 61.0 / 1,599.7 | 21/46 battles | 7.52 | 138 / 1,104.7 |
| 75% | Control | 183.7 | 32.3 / 786.3 | 21/45 battles | 5.67 | 135 / 1,201.7 |
| 75% | Conservative | 187.7 | 32.3 / 794.0 | 21/48 battles | 8.38 | 144 / 910.7 |
| 75% | Moderate | 202.7 | 35.0 / 857.3 | 21/49 battles | 8.48 | 147 / 913.7 |

`*` Conditional mean among battle entries where the tracked first enemy was defeated; Azhvielle has one player command per turn. The two Mana figures are mean Mournglass-only spending and mean total player combat-action Mana spending per journey. Full per-battle measures remain in the archive.

Splash raised total damage, but did not increase the number of recorded first-enemy kills: each group killed the tracked first enemy in 21 battles. Conditional turns to that kill were higher in both experimental profiles. At 65%, experimental groups also recorded more enemy action phases, healing, and HP restoration than control. The added damage therefore did not translate into reduced pressure or successful Surface progression under this policy.

| Damage retained | Profile | Secondary Frost attempts / applications / triggers | Primary Frost triggers | Peak enemies frozen together | Backlash checks / events |
| ---: | --- | ---: | ---: | ---: | ---: |
| 65% | Control | 0 / 0 / 0 | 32 | 1 | 32 / 3 |
| 65% | Conservative | 176 / 37 / 0 | 40 | 1 | 40 / 4 |
| 65% | Moderate | 166 / 36 / 0 | 34 | 1 | 34 / 3 |
| 75% | Control | 0 / 0 / 0 | 34 | 1 | 34 / 7 |
| 75% | Conservative | 181 / 40 / 0 | 41 | 1 | 41 / 3 |
| 75% | Moderate | 174 / 40 / 0 | 36 | 1 | 36 / 2 |

The secondary Frost application rate was near its authored experimental 25% chance. No secondary Frost application triggered a freeze during these journeys. The observed campaign maximum was one simultaneously frozen enemy; the primary Frost effects continued to operate as authored. The table counts the canonical primary check and any eligible single secondary backlash check once per cast; it shows no per-target backlash multiplication.

### Goblin Lord

Every group made 24 Lord attempts and lost all 24. Across those attempts, control dealt 1,040/1,008 primary damage at 65%/75% and no splash; conservative dealt 1,120/1,104 primary plus 630/621 splash; moderate dealt 1,040/1,040 primary plus 975/975 splash. Lord-attempt healing actions were respectively 104/55 for control, 129/55 for conservative, and 155/57 for moderate. Each group spent 216 Mournglass Mana on the Lord attempts. Neither experimental profile converted its extra damage into a Lord clear.

### Scaling Guardrails

With a successful, noncritical cast against authored Goblin mitigation and no passive/component bonus, the base primary damage was 14 at level 1, 19 at level 25, and 25 at level 75; every Mournglass cast cost 3 Mana. AoE columns show total damage across four enemies; other moves show one-target damage:

| Level | Control | Conservative | Moderate | Scepter Sweep | Gloamweight | Gravemantle |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 14 | 26 | 35 | 7 / 0 Mana | 18 / 4 Mana | 20 / 6 Mana |
| 25 | 19 | 37 | 46 | 7 / 0 Mana | 24 / 4 Mana | 27 / 6 Mana |
| 75 | 25 | 49 | 61 | 7 / 0 Mana | 32 / 4 Mana | 36 / 6 Mana |

On one target, Gloamweight and Gravemantle deal higher damage than Mournglass, while the free Scepter Sweep remains a no-Mana fallback; the primary hit also preserves a reason to use the Arcane route. Splash supplies a growing multi-target advantage, as intended. At level 75, the moderate four-target case deals 61 total damage for 3 Mana, versus 32/4 for Gloamweight and 36/6 for Gravemantle. With the authored P01/P04 passives and Grade-IV haft sensitivity combined, that moderate case reached 91 total damage across four targets (37 primary); the Grade-IV component remains progression-gated. This is a material later-game crowd-output guardrail, not an observed Surface journey result.

In the three-cast stress cases, three accepted casts spent 9 Mana, Super gain was at most 30 and remained once per cast rather than per target, and Momentum changed only through the primary attacks. The maximum simultaneous freeze observed was two of three enemies at level 25; the four-enemy cases peaked at one, not a routinely frozen formation. No enemy responses or status-duration progression were included, so these results bound immediate saturation rather than prove normal combat uptime.

### Disposition

Neither candidate meets the feasibility target. The 33%/25% profile added damage but produced no Hub arrival, no Lord victory, no additional first-enemy kills, and no secondary freeze triggers at either tested damage setting. The 50%/25% profile produced more splash damage but the same progression outcome; it also increased healing and enemy action phases in the 65% group. The scaling pass confirms that higher coefficients amplify the intended crowd benefit and that endgame passive/component combinations deserve care, but it does not justify escalating beyond the authorized profiles.

**Recommendation:** Do not advance either profile to production from this study. No stronger coefficient or Frost probability is proposed. The control's identical 0/3 Hub access in every group confirms the existing Azhvielle stall under these exact Surface settings; splash alone did not resolve it. B2 remains OPEN. No production combat, authored content, reward, progression, or balance values were modified; B2.3 production AoE and M9 remain unauthorized.

### Evidence and Qualification

- Reproducible full-trace archive: `docs/current/milestones/b2-3b-mournglass-aoe-feasibility.json.gz`; SHA-256 `98E3D04F8E28DE149A846CD2088C771E14B38B8A5CBF6BBAE0F13237B10CD9F6` (572,028 bytes).
- 18 chronological New Game journeys plus 120 Phase 2 cases; Python 3.14.6; paired seeds `20261201`–`20261203`.
- Reproduction: `python root/tools/b2_3b_mournglass_aoe_feasibility.py --output docs/current/milestones/b2-3b-mournglass-aoe-feasibility.json.gz`.
- The archive contains scenario traces, per-battle records, per-cast splash/Frost evidence, resource use, scaling cases, and SHA-256 digests for the diagnostic tool and authoritative source modules.
- Focused diagnostic tests: 12 passed, including canonical-control equivalence, target mitigation ordering, missed/defeated primary behavior, no independent crit/resource/Super/Momentum, single-backlash behavior, paired isolated Frost rolls, and injection cleanup.
- No production/shared-runtime files changed; the MicroPython runtime matrix is not applicable to these diagnostic tools, tests, and planning record.

**STOP:** Measurement evidence only. B2 remains OPEN; no production AoE implementation or M9 work is authorized.

## B2.3C | Resource-Aware Mournglass Policy Reassessment

### Scope and predeclared policy

B2.3C repeats the B2.3B 18-journey Surface matrix with a separate, resource-aware Frost policy. The earlier `freeze_budgeted` strategy and its results remain unchanged in the B2.3B archive. This diagnostic policy change is not a production defect correction.

The complete move-selection rules were fixed before collecting the new journeys:

1. Preserve the existing `control_first` action order: Healing Potion at or below 45% HP; Mana Potion at or below 25% Mana; use an offered Super; Heal at or below 52% HP; Defend at or below 38% HP; otherwise Attack.
2. During move selection, use Scepter Sweep without spending Mana if it can finish the sole remaining enemy under the canonical noncritical scaled-damage estimate after base defense, or if every living enemy is currently Frozen.
3. Otherwise, if Mournglass Bloom is enabled, complete a Frost sequence on an unfrozen target with at least two charges; if none is pending, apply/advance Frost on an unfrozen target. There is no cast-count ceiling and no reserved-Mana threshold.
4. If Mournglass is unavailable, use the best enabled Mana attack under the existing authored power/accuracy-per-Mana ranking. If no Mana attack is enabled, use the best enabled non-Mana move.
5. Target an unfrozen enemy with the most existing Frost charges first, breaking ties by the existing threat rank and HP. With no charged unfrozen target, apply the existing boss-adds-first rule, then select lowest HP and threat rank.

The decisions use current HP and Mana, enemy HP, Frost/Frozen state and authored move data. The policy does not inspect future RNG, enemy intent, or the selected AoE profile. The same rules apply to Control, Conservative and Moderate.

### Measurement matrix

Use the current B2.3A baseline with Azhvielle's approved 4/3/6 Mana costs and the B2.3B diagnostic resolver. Repeat exactly three profiles (Control 0%/none, Conservative 33%/25%, Moderate 50%/25%), retained Surface enemy damage 65% and 75%, and seeds `20261201`–`20261203`: 18 New Game journeys total. Surface Momentum remains disabled for both factions; skills-first balanced advancement, authored HP/compositions/rewards, the eight-defeat encounter cap, isolated secondary Frost RNG and all other B2.3B mechanics remain fixed. B2.3B Phase 2 scaling evidence is retained and is not rerun.

The new report must retain B2.3B journey and combat measures and add per-encounter Mournglass counts; Scepter use while Mournglass remains affordable with its recorded reason; Mana at battle outcomes, depletion and insufficient-Mana events; enemy HP removed and actions to each elimination; Frost-prevented enemy action opportunities; Healing/Defend relative to offense; and secondary Frost applications/freezes. Interpret differences in the control as policy effects and differences among profiles as the AoE effects under this corrected policy.

### Results and Comparison

The resource-aware policy was applied to the authorized 18 journeys only: six profile/damage groups, three paired seeds per group. Per-seed outcomes were:

| Damage retained | Profile | Seed 20261201 | Seed 20261202 | Seed 20261203 |
| ---: | --- | --- | --- | --- |
| 65% | Control | Hub, 1 defeat | Hub, 5 defeats | Hub, 0 defeats |
| 65% | Conservative | Hub, 4 defeats | stopped at Lord, 9 defeats | Hub, 3 defeats |
| 65% | Moderate | Hub, 4 defeats | Hub, 2 defeats | Hub, 0 defeats |
| 75% | Control | stopped at Lord, 8 defeats | stopped at Lord, 10 defeats | stopped at Lord, 9 defeats |
| 75% | Conservative | stopped at Lord, 8 defeats | stopped at Lord, 9 defeats | stopped at Lord, 8 defeats |
| 75% | Moderate | Hub, 9 defeats | stopped at Lord, 9 defeats | stopped at Lord, 8 defeats |

Every failed journey stopped at the eight-defeat Lord retry cap. B2.3B values below are read from its unchanged archived summary; they were not regenerated. The C values are from the newly captured traces.

| Damage | Profile | Hub arrivals B2.3B → C | Total defeats B2.3B → C | Lord wins/attempts B2.3B → C | Lord Mournglass casts/attempt B2.3B → C |
| ---: | --- | ---: | ---: | ---: | ---: |
| 65% | Control | 0/3 → 3/3 | 24 → 6 | 0/24 → 3/9 | 3.0 → 11.7 |
| 75% | Control | 0/3 → 0/3 | 24 → 27 | 0/24 → 0/24 | 3.0 → 5.8 |
| 65% | Conservative | 0/3 → 2/3 | 25 → 16 | 0/24 → 2/17 | 3.0 → 7.9 |
| 75% | Conservative | 0/3 → 0/3 | 27 → 25 | 0/24 → 0/24 | 3.0 → 6.0 |
| 65% | Moderate | 0/3 → 3/3 | 25 → 6 | 0/24 → 3/7 | 3.0 → 11.7 |
| 75% | Moderate | 0/3 → 1/3 | 28 → 26 | 0/24 → 1/24 | 3.0 → 5.8 |

The policy change is material: at 65%, canonical single-target Control moved from no Hub arrivals and 24 failed Lord attempts to all three journeys reaching the Hub, with three Lord wins in nine attempts. This isolates the arbitrary cast budget as a major suppression of measured viability. At 75%, the corrected Control still reached no Hub and lost all 24 Lord attempts.

| Damage | Profile | Primary/splash damage per journey B2.3B → C | Enemy action phases B2.3B → C | Healing actions B2.3B → C | HP restored B2.3B → C | Damage/action B2.3B → C |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 65% | Control | 618.3/0 → 1,071/0 | 238.3 → 159.3 | 43.0 → 31.0 | 1,109.3 → 816.7 | 3.67 → 4.34 |
| 75% | Control | 622/0 → 1,228.3/0 | 183.7 → 199.7 | 32.3 → 37.3 | 786.3 → 934.3 | 4.11 → 3.85 |
| 65% | Conservative | 673/258.3 → 1,178.7/295.3 | 280.7 → 179.0 | 54.0 → 31.7 | 1,397.7 → 821.3 | 4.27 → 5.05 |
| 75% | Conservative | 686.3/264.7 → 1,198/361.7 | 187.7 → 191.0 | 32.3 → 35.0 | 794.0 → 885.3 | 4.81 → 4.93 |
| 65% | Moderate | 632.3/408.7 → 948.3/285.3 | 313.3 → 143.7 | 61.0 → 28.7 | 1,599.7 → 740.3 | 4.33 → 5.34 |
| 75% | Moderate | 675.3/428.3 → 1,242.7/620.7 | 202.7 → 210.7 | 35.0 → 39.7 | 857.3 → 1,020.3 | 5.09 → 5.51 |

The control's 65% improvement is attributable to the corrected decision policy, not AoE. Under the corrected policy, the 65% Moderate group had the same 3/3 Hub arrival rate as Control, but recorded seven rather than nine total Lord attempts across those three journeys, along with fewer overall enemy action phases, healing actions, and HP restoration. Conservative reached only 2/3 and had more enemy action phases than Control. At 75%, Moderate produced one Hub arrival but did not reduce average enemy action phases, healing, or HP restoration relative to Control; that single success is not evidence of consistent pressure reduction.

Across the new policy traces, mean offensive actions to first enemy elimination ranged from 3.18 to 3.50 among battles where that enemy was eliminated. Mean total support actions (Healing plus Defend) per offensive action ranged from 1.14 to 1.55. Mean offensive/healing/Defend actions per battle, and the action count for each enemy elimination, are retained in the archive. Scepter was selected while Mournglass remained affordable only four times: twice at each damage setting in Moderate, always to finish the sole low-HP enemy without spending Mana. No other profile used it while Mournglass was affordable.

| Damage | Profile | Secondary Frost attempts/applications/freezes | Peak simultaneously Frozen | Enemy action opportunities prevented by Frost | Mean Mana at defeat/victory |
| ---: | --- | ---: | ---: | ---: | ---: |
| 65% | Control | 0/0/0 | 1 | 58 | 36.5 / 18.9 |
| 75% | Control | 0/0/0 | 1 | 63 | 44.4 / 20.4 |
| 65% | Conservative | 206/47/1 | 2 | 72 | 41.4 / 23.3 |
| 75% | Conservative | 250/57/1 | 2 | 76 | 43.7 / 24.0 |
| 65% | Moderate | 118/35/2 | 2 | 58 | 35.8 / 25.1 |
| 75% | Moderate | 247/53/0 | 1 | 79 | 45.0 / 25.5 |

Secondary Frost produced only zero to two actual freezes per group, and no group froze more than two enemies simultaneously. This is not evidence of formation-wide freeze saturation. There were no insufficient-Mana events; only one Mana-depletion event in each Control group and none in the AoE groups. Mean Mana remaining at defeat was 35.8–45.0. The Lord-only means likewise show 34.3–45.7 Mana at defeat and 8.0–25.1 Mana at victory. These losses are primarily incoming-damage/survivability failures, not running out of Mana before the fight ends.

### Interpretation

1. **Casting restriction:** Yes. Removing the fixed three-cast cap materially changed 65% Surface viability, including in single-target Control. The 75% Control result remains unsuccessful.
2. **Canonical single target:** Adequate for Hub access at 65% in these three seeds (3/3 arrivals; three Lord wins in nine attempts), but not at 75% (0/3 arrivals; 0/24 Lord wins).
3. **AoE pressure and elimination:** Moderate at 65% is a promising efficiency signal relative to corrected Control: fewer Lord attempts, action phases, healing and restored HP, with slightly fewer offensive actions to first elimination. It does not improve the 3/3 arrival rate. Conservative is weaker. At 75%, neither profile consistently reduces incoming pressure.
4. **Frost saturation:** No material saturation appeared at these settings; secondary freezes were rare and the simultaneous maximum was two.
5. **Profile comparison:** Conservative is not sufficient to outperform corrected single-target progression. Moderate is a candidate for owner review at 65% only; the 75% sample is mixed and does not establish robust benefit. The sample is three seeds per group, so the result is directional, not a balance guarantee.
6. **Mana:** Azhvielle generally dies with substantial Mana. The experiment points to incoming pressure as the principal remaining failure condition rather than spell-cost exhaustion.

This is a candidate signal only, not production approval. It does not establish later party-combat balance; the B2.3B Phase 2 scaling evidence remains unchanged and applicable as a separate guardrail. No stronger coefficient or Frost probability is proposed, and no further experiments are authorized here.

### Evidence and Qualification

- Reproducible 18-journey trace archive: `docs/current/milestones/b2-3c-mournglass-policy-reassessment.json.gz`; SHA-256 `D93CE782D5F207ECD2FF8F13C654965889C5D7203F04968CC0EB7BB7E40794E7` (547,441 bytes).
- The archive contains all 18 per-journey and per-battle traces, per-encounter Mournglass counts, actions and damage for each enemy elimination, Mana-at-outcome flow checks, Frost events, and the exact archived B2.3B aggregate reference. The aggregate correction was recomputed from the stored 18 traces; `summary_reconciliation.journeys_rerun` is `0`.
- The B2.3B reference archive remains unchanged: SHA-256 `98E3D04F8E28DE149A846CD2088C771E14B38B8A5CBF6BBAE0F13237B10CD9F6`. Its exact-SHA hosted CI run [46915314936](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46915314936) passed.
- Focused B2.3C/B2.3B/Azhvielle regression tests after the summary correction: 39 passed, including the immutable historical-reference and separated-aggregate checks.
- Full local root suite on Python 3.14.6 (2,985 tests, run before the final two archive-summary regression cases): 2,942 passed; 43 failed before child-process execution, all at Windows `_winapi.DuplicateHandle` with `OSError: [WinError 6] The handle is invalid`. The failures are subprocess-based tooling/forced-overlay probes, including content scaffolding, forced compatibility overlays, and a session import probe; no gameplay assertion failed. A representative subprocess test passed in isolation under a PTY, while a larger PTY attempt stopped before test collection in Colorama's console-handle probe (`WinError 0xc0000008`), further identifying the local handle environment as the problem. The final B2.3C/B2.3B/Azhvielle focused rerun passed 39/39 after those corrections. Hosted exact-SHA qualification for this candidate remains pending.
- Diagnostic-only files are the B2.3C tool, its focused tests, this report, and the evidence archive. No production gameplay, combat, authored content, save, or runtime files changed; no MicroPython matrix is applicable.

**STOP:** Measurement evidence only. B2 remains OPEN; no production AoE implementation, further experiments, B2 closure, or M9 work is authorized.

## B2.3D | Combat Policy Audit, Correction and Qualification

### Scope and preservation

This diagnostic-only package starts from B2.3A at `8a170b9` and repository baseline `137fcd3daad3b503b8b5f0e6e847b91efb72bc4e`. It adds separately named `b2_3d_*` decision policies; historical policies, tools, and evidence remain unchanged. No production gameplay, authored content, save, runtime, or balance files were modified. In particular, the only Azhvielle Mana costs used are the already-approved global 4/3/6 values.

The audit reviewed input/action choice, legal move/target choice, healing and Defend, Super, Mana, consumables and infusion preparation, status application and refresh, available skills, attributes/equipment/passives, setup/payoff, retry/restoration, and advancement. Confirmed limitations in the earlier diagnostic policies were:

| Policy | Confirmed limitation |
| --- | --- |
| Shared | Independent move and target heuristics could break a target-specific setup; base power times accuracy omitted actual mitigation, current HP, status value, resource costs, and action denial. Recovery, defense, Super, and offense lacked a consistent state-aware comparison. |
| Branoc | Brace was selected largely because it was available, with a preferred follow-up coupled to that choice; alternatives and physical versus magical pressure were not consistently compared. |
| Azhvielle | The earlier cast cap was artificial. The later Frost policy removed it but still forced a Frost-first sequence and separate target choice, without comparing Frost denial to Arcane payoff or immediate elimination. |
| Zhaivra | Infusions were limited to the Lord and Poison was favored by study configuration; emergency recovery, recipe value, status refresh, free attacks, Mana cost, and Defend were not evaluated consistently. |
| Joruun | A fixed HP/Shaman threshold and predetermined sequence ignored shorter payoffs, affordability, hit risk, survival cost, and target consistency. |

These are confirmed decision-policy deficiencies, not production defects. Several behaviors also represent legitimate tradeoffs; the audit does not claim an automated policy is a universally optimal player.

### Corrected diagnostic policy

The four policy IDs are `b2_3d_branoc`, `b2_3d_azhvielle`, `b2_3d_zhaivra`, and `b2_3d_joruun`. A shared deterministic evaluator considers currently legal move/target pairs using the authoritative resolver's current hit chance, damage, mitigation, attributes, equipment, passives, statuses, resource affordability, and active modifiers. It evaluates healing, carried potions, Defend, infusion, and an offered Super alongside attacks. Target-specific setup and payoff are scored as one pair and reevaluated after every resolved action. Ties use authored move name and stable target ID.

The evaluator reads only current state, authored definitions, currently available options, and the configured Surface damage profile. Its estimates do not mutate state or draw RNG; no future RNG, undisclosed intent, or future outcome is read. The complete formulas, assumptions, candidate alternatives, and decision trace are retained in the evidence archive.

Character-specific behavior preserves their authored identities: Branoc weighs physical Brace protection and its heavy-attack payoff against immediate elimination; Azhvielle weighs unrestricted Frost control and Arcane setup/payoff against direct damage and survival; Zhaivra values Fire/Poison by incremental authored potency and remaining status value, and prepares only when the expected recipe payoff exceeds alternatives; Joruun compares direct, partial, and full same-target Storm sequences, including affordability and Conductive stun chance.

### Behavioral qualification

Focused policy tests: **31 passed**. They exercise decisions rather than only function presence: free finishing hits, setup versus elimination, active Brace payoff and physical/magical pressure, unrestricted Mournglass and pending Frost control, Arcane payoff and target preservation, contextual infusion/status refresh and emergency recovery, partial/full Storm and same-target payoff, unaffordable actions, Super comparison, deterministic evaluation without state/RNG mutation, and injection cleanup. Archive summary tests cover the actual nested status-outcome shape and exact historical condition matching.

The campaign trace records all selected actions, move/target pairs, the leading alternatives considered, scores/components, per-enemy elimination timing, damage/status outcomes, resources, and session progression. Some tested options (including Brace, Defend, healing, infusion, and Super) need not be selected in a journey; zero observed use is recorded rather than implied as successful use.

### Fixed campaign reassessment

Exactly 24 New Game journeys were run: Branoc, Azhvielle, Zhaivra, and Joruun; 65% and 75% retained Surface enemy-attributed damage; seeds `20261201`–`20261203`; skills-first balanced advancement; eight-defeat encounter cap. Surface Momentum was disabled for both sides, enemy HP/composition/rewards stayed authored, with no relic or experimental AoE. Every run used the same configured policy for its character and damage setting. The matrix did not alter builds, supplies, retries, or seeds.

| Drifter | Damage retained | Hub / affordable first recruitment | Seed outcomes (20261201 / 02 / 03) | Defeats | Goblin Lord wins / attempts |
| --- | ---: | ---: | --- | ---: | ---: |
| Branoc | 65% | 3/3 / 3/3 | Hub 0 / Hub 0 / Hub 0 | 0 | 3/3 |
| Branoc | 75% | 3/3 / 3/3 | Hub 3 / Hub 3 / Hub 1 | 7 | 3/10 |
| Azhvielle | 65% | 0/3 / 0/3 | Lord cap (journey defeats 8) / Lord cap (8) / Lord cap (9*) | 25 | 0/24 |
| Azhvielle | 75% | 0/3 / 0/3 | Lord cap 8 / 8 / 8 | 24 | 0/24 |
| Zhaivra | 65% | 0/3 / 0/3 | Lord cap 8 / 8 / 8 | 24 | 0/24 |
| Zhaivra | 75% | 0/3 / 0/3 | Lord cap 8 / 8 / 8 | 24 | 0/24 |
| Joruun | 65% | 2/3 / 2/3 | Hub 7 / Lord cap 8 / Hub 1 | 16 | 2/18 |
| Joruun | 75% | 0/3 / 0/3 | Lord cap (journey defeats 8) / Lord cap (8) / Lord cap (9*) | 25 | 0/24 |

`Hub n` gives defeats before reaching the Hub; every failed run stopped at `surface_goblin_lord`. `*` means one additional earlier route defeat (Azhvielle: Warrior Pair; Joruun: Elite Patrol); the Goblin Lord itself reached exactly eight defeats. Totals below aggregate the three journeys in each condition. “Direct / HP removed” distinguishes direct attacks from actual total enemy HP removed including status damage. “First elimination” is the mean number of player attack actions to defeat the tracked first enemy, across recorded battles where it was defeated; the range is shown in parentheses.

| Drifter | Damage | Direct damage / total HP removed | Damage received; enemy phases / actions; received per phase | Attack actions / healing actions (HP restored) / Defend / preparation / Super | Mana spent; per-move breakdown | First elimination, mean (range) |
| --- | ---: | ---: | --- | --- | --- | --- |
| Branoc | 65% | 3,555 / 3,555 | 1,767; 256 / 440; 6.90 | 248 / 26 (857) / 0 / 0 / 0 | 0 | 9.88 (4–26) |
| Branoc | 75% | 5,680 / 5,680 | 4,205; 431 / 805; 9.76 | 380 / 58 (1,961) / 6 / 0 / 0 | 0 | 9.83 (4–24) |
| Azhvielle | 65% | 6,522 / 6,902 | 5,538; 498 / 1,122; 11.12 | 414 / 70 (1,731) / 15 / 0 / 0 | 920: Gloamweight 116, Gravemantle 462, Mournglass 342 | 6.10 (4–10) |
| Azhvielle | 75% | 5,558 / 5,953 | 5,283; 416 / 909; 12.70 | 356 / 62 (1,506) / 6 / 0 / 0 | 925: Gloamweight 136, Gravemantle 390, Mournglass 399 | 5.71 (4–9) |
| Zhaivra | 65% | 7,439 / 7,481 | 6,147; 548 / 1,063; 11.22 | 457 / 82 (2,136) / 11 / 3 / 0 | 859: Hollowstring Trine 844, Infused Barb 15 | 7.14 (3–13) |
| Zhaivra | 75% | 6,462 / 6,504 | 5,918; 464 / 867; 12.75 | 376 / 72 (1,888) / 13 / 3 / 0 | 847: Hollowstring Trine 832, Infused Barb 15 | 5.67 (3–12) |
| Joruun | 65% | 7,488 / 7,488 | 6,190; 654 / 1,224; 9.46 | 547 / 100 (2,950) / 12 / 0 / 0 | 1,040: Hydro Whip 112, Lightning Palm 448, Tempest Surge 438, Lightning Storm 42 | 8.43 (3–31) |
| Joruun | 75% | 7,242 / 7,242 | 6,747; 573 / 1,171; 11.77 | 474 / 83 (2,348) / 15 / 0 / 0 | 1,240: Hydro Whip 136, Lightning Palm 525, Tempest Surge 558, Lightning Storm 21 | 6.10 (3–9) |

No journey recorded an insufficient-Mana event, Mana-depletion event, healing/Mana potion use, or Super activation. The archive retains remaining HP/Mana at every battle outcome and at journey end, plus exact per-encounter measures. The supplied paths do not include a carried starting consumable stock; no supplies were granted by this study.

### Character-specific evidence

- **Branoc:** Brace itself was selected zero times in the 24 journeys; six ordinary Defend actions were selected at 75%. There was therefore no campaign Brace-to-Ironwake payoff to count. Ironwake was used 217 times at 65% and 349 times at 75%; controlled tests demonstrate Brace selection under meaningful physical pressure, no selection for magical pressure alone, and use of an already-active heavy payoff. Its absence in this campaign is an observed outcome, not a claim that Brace was unavailable.
- **Azhvielle:** At 65%/75%, respectively, Mournglass was selected 114/133 times, Rupture 77/65, and Gloamweight 29/34. One Scepter Sweep occurred at 65%, as a free attack; none at 75%. Frost recorded 31/36 triggers and 380/395 actual Frostbite tick damage. Arcane recorded 77/65 Overcharge gains, 74/62 consumptions, and 67/55 Break applications. Thus both routes were used, but neither condition produced a Lord victory. The three 65% journeys lost at the Lord with substantial Mana remaining; this was not a pre-boss Mana-exhaustion stall.
- **Zhaivra:** The policy selected Fire infusion three times per damage group (once in each journey); it selected Poison zero times. Realized Burn tick damage was 42 in each aggregate group; Poison tick damage was zero. The archive retains recipe availability, per-target Fire/Poison projections and alternatives, and exact status durations/refreshes. Tests exercise contextual Fire/Poison choice and declining a wasteful refresh. The observed authored starting inventory and route produced Fire preparation, not a Poison comparison during the 24 campaign runs.
- **Joruun:** Same-target setup/payoff was explicitly recorded: 12 setup and 50 payoff decisions at 65%, and 6 setup and 64 payoff decisions at 75%. Conductive applications/consumptions were 12/12 and 10/10; Turbulence applications/consumptions were 55/50 and 65/60; Lightning Storm triggered 6 and 3 times. These results include direct Reed-Cut Staff and Lightning Palm use, partial setup, and full Storm outcomes; tests separately establish when partial/full setup, stun, and immediate elimination are preferred. The archive includes candidate sequence scores, affordability, target identity, and resolved combat outcomes.

### Historical comparison and interpretation

The archive contains 24 exact-seed/condition comparisons from the existing B2.3C Azhvielle and B2.2G core evidence. They use preserved prior outputs; no historical journey was regenerated. The decision policies differ, and action changes also alter downstream RNG alignment, so these are historical policy comparisons, not isolated causal estimates.

| Drifter | Damage | Historical arrivals / defeats | B2.3D arrivals / defeats | Reference |
| --- | ---: | ---: | ---: | --- |
| Branoc | 65% | 3/3 / 0 | 3/3 / 0 | B2.2G `brace_ironwake` |
| Branoc | 75% | 2/3 / 18 | 3/3 / 7 | B2.2G `brace_ironwake` |
| Azhvielle | 65% | 3/3 / 6 | 0/3 / 25 | B2.3C `freeze_resource_aware` |
| Azhvielle | 75% | 0/3 / 27 | 0/3 / 24 | B2.3C `freeze_resource_aware` |
| Zhaivra | 65% | 2/3 / 15 | 0/3 / 24 | B2.2G `prepared_poison` |
| Zhaivra | 75% | 0/3 / 24 | 0/3 / 24 | B2.2G `prepared_poison` |
| Joruun | 65% | 3/3 / 9 | 2/3 / 16 | B2.2G `storm_full` |
| Joruun | 75% | 1/3 / 19 | 0/3 / 25 | B2.2G `storm_full` |

The earlier B2.3C evidence confirms that removing Azhvielle's artificial cast ceiling materially improved its specialized Frost policy at 65% (0/3 to 3/3 in that study). The current general tactical policy does not reproduce that outcome: Azhvielle reaches 0/3 at 65% despite using Frost and Arcane. This is a **remaining tactical-policy limitation**, not evidence that Azhvielle's production kit itself is nonviable; the specialized historical policy succeeded on these three seeds. Likewise, Zhaivra and Joruun outcomes do not establish that the current policies outperform their historical policies. Branoc remains the reliable reference in this matrix. More work on the surrogate may be necessary before it can support broad balance claims.

Answers to the requested questions:

1. Historical policy limitations demonstrably mattered, especially Azhvielle's arbitrary cast cap in B2.3B. The B2.3D comparison shows the new policies are not uniformly better: Branoc improved at 75%, while Azhvielle, Zhaivra, and Joruun regress on some matched outcomes. No single numerical “policy effect” is justified by these three-seed comparisons.
2. Zhaivra did not improve to Hub access in this sample. The policy used the available Fire preparation and recorded actual Burn damage, but all six journeys stopped at the Lord.
3. Joruun's policy made partial/full same-target decisions and two 65% journeys reached the Hub; it did not improve on the historical matched result of 3/3.
4. Branoc remains a reliable introductory reference: 3/3 Hub arrivals at both tested damage levels. Brace was not selected in campaign play, though its contextual behavior passed controlled tests.
5. Azhvielle used Frost and Arcane routes together, but both tested conditions remained 0/3 at Hub. Its 65% result conflicts with the better specialized B2.3C outcome and therefore remains unresolved at the policy level.
6. No. Only Branoc reached the Hub 3/3; Joruun reached it 2/3 at 65%, while Azhvielle and Zhaivra reached it 0/3.
7. At 75%, only Branoc was viable in these runs (3/3). No other Drifter reached the Hub.
8. Branoc demonstrates that this setting supports at least one reliable path. For the remaining failures, existing successful historical policies prevent confidently attributing the result to production gameplay; diagnostic-policy adequacy remains unresolved. Three paired seeds also leave substantial statistical uncertainty.
9. No further production adjustment is justified by this reassessment. The evidence is not a stable enough surrogate comparison to support balance changes.

### Evidence and qualification

- Reproducible complete-trace archive: `docs/current/milestones/b2-3d-combat-policy-reassessment.json.gz`, 2,085,580 bytes; SHA-256 `E2F1CFEDF356C96BE577865984ADD40EF268C66ECDACFA94B58C966DF1D1B3D9`. The archive bytes were not regenerated or modified. Reconciliation verified 24 scenarios, 276/276 source fingerprints against the current tree, and exact equality between the stored summary and a fresh `summarize(scenarios)` result.
- The archive stores all 24 journeys, per-encounter/per-battle traces, choices and leading alternatives, target identity, per-enemy eliminations, resource and status evidence, final state, the 24 matched historical rows, runtime identity, and 276 source SHA-256 fingerprints. Python 3.14.6; baseline `137fcd3daad3b503b8b5f0e6e847b91efb72bc4e`.
- Reproduce with `PYTHONPATH=root/.venv/Lib/site-packages;root/src;root/tools;root/tests python root/tools/b2_3d_tactical_policy_reassessment.py --output docs/current/milestones/b2-3d-combat-policy-reassessment.json.gz`.
- Focused diagnostic regression tests: **31 passed**. Full local root suite on Python 3.14.6: **2,975 passed, 43 failed**. The failures are subprocess-based tooling/content/forced-overlay probes blocked at Windows `_winapi.DuplicateHandle` with `OSError: [WinError 6] The handle is invalid`; all B2.3D tests passed in that full run. This environment limitation is not attributed to the diagnostic changes. Compilation and exact-SHA hosted qualification are recorded with the delivery commit. This change contains no production runtime modifications; the pinned MicroPython matrix is not applicable.
- Historical B2.3C evidence remains unchanged at SHA-256 `D93CE782D5F207ECD2FF8F13C654965889C5D7203F04968CC0EB7BB7E40794E`; B2.2G evidence remains unchanged at `6BF257005858BD40AF40306E44053EA4DCB4765774D2DDBFF141CD5F4DEDCACA`.

**STOP:** Corrected diagnostic policy and bounded reassessment only. B2 remains OPEN. No production balance changes, additional matrix, B2 closure, or M9 work is authorized.

## B2.3E | Diagnostic Integration Qualification and Localized Surface Evaluation

### Scope and integrity corrections

B2.3E is a diagnostic-only evaluation from repository baseline `611dbd4ca78a20eda4be1a225c0667ed41036467`. It preserves the production B2.3A 4/3/6 Azhvielle Mana costs and all other production behavior. B2.3D remains preserved as historical evidence, but its generalized evaluator is not an acceptance authority.

The integration audit corrected the reused diagnostic assumptions and adapters before collecting this cohort:

- Super availability is read from `BattleView.super_meter.activation_offered`, separately from ordinary `action_options`. The adapters submit the offered Super move and legal target through actual Battle commands, then record activation, resource consumption, and combat-log resolution. The final cohort records 75 Super offers, 64 selected activations, and 64 resolutions; every selected activation resolved. Azhvielle's seven unselected offers coincided with the policy completing Frost control; Joruun's four coincided with completing its Storm sequence.
- Zhaivra uses the established `prepared_poison` policy and `boss_adds_first` targeting with guarded recovery. Recovery, an enabled potion, Defend, or an offered Super takes precedence over optional infusion preparation. The actual inventory selection, combination, confirmation, and use path is exercised. All six Lord attempts prepared Poison, used Infused Barb on an add, and recorded Poison application. Focused integration coverage also exercises both authored Fire and Poison infusion paths.
- A failed session encounter's post-submit Battle view can already reflect checkpoint restoration. The first B2.3E archive therefore captured restored entry HP/Mana for three Zhaivra failed-battle records. This is a confirmed measurement defect. The final adapter captures the completed `Battle.submit` result before session settlement/restoration and labels that capture boundary in each battle record. The invalidated archive is retained and must not be used for battle-end resource conclusions.
- Other reviewed paths cover affordability, enabled-action and legal-target checks, Zhaivra guarded healing/Defend, Azhvielle's unrestricted affordable Mournglass policy, actual full-Storm transformation and resource attribution, retries, and diagnostic cleanup. The transformed `Lightning Storm` log is attributed to the authored `Lightning Palm` Mana resource type; Super costs remain separately accounted.

The invalidated pre-capture-fix archive is `docs/current/milestones/b2-3e-localized-surface-evaluation-invalidated-pre-capture-fix.json.gz` (191,832 bytes; SHA-256 `1487C4FEFEC0B39AEAB51EFE493E851C877A5F5A6998205D06E89D7A99059A81`). Only the three failed Zhaivra battle-end resource snapshots were invalid for that purpose; its journey outcomes are preserved as historical diagnostic output, not substituted for the corrected cohort.

### Integration qualification and fixed method

The mandatory interface qualification uses real `Battle` instances, current `BattleView`s, submitted commands, authoritative resolution, and actual `OverworldSession` journeys. Focused tests exercise ordinary attacks, utility/self-targeted choices, four Drifter Supers, healing/cooldown, Defend, available potions, unaffordable Mana moves, legal/defeated targets, victory/defeat, logging/resource accounting, Brace/Ironwake, repeated Mournglass and Frost, Arcane mechanics, Fire/Poison preparation and status, partial/full Joruun Storm, Conductive-only stun, rest/retry/settlement and recruitment. Super is verified for every Drifter through offer, selection, resource consumption, and resolution.

The sole candidate was fixed before measuring: `surface_goblin_solo`, `surface_goblin_pair`, `surface_warrior_solo`, `surface_warrior_pair`, `surface_shaman_solo`, `surface_shaman_pair`, and `surface_elite_patrol` at 65% enemy-attributed resolved damage; `surface_goblin_lord` at 50%; Surface Momentum disabled for both factions; non-Surface damage at 100%; authored enemy HP, composition, moves and rewards; canonical character data and no relics/AoE. Damage is adjusted once after resolution and before HP removal, with positive damage floored and clamped to at least one; zero remains zero. It applies only to enemy-attributed damage against the active Drifter at the registered Surface node. The instrumentation restores patched behavior after each run. No enemy-attributed status damage occurred in these twelve journeys.

Exactly twelve New Game journeys were run: Branoc, Azhvielle, Zhaivra, and Joruun across seeds `20261201`–`20261203`, with the existing skill-balanced advancement service and an eight-defeat per-encounter limit. Character strategies were fixed: historical Brace/Ironwake; B2.3C `freeze_resource_aware`; historical `prepared_poison` with guarded recovery; and historical full-Storm. No tuning or selective reruns occurred. The three Zhaivra seed-20261202 Lord defeats are retained as outcomes, not treated as a reason to change the policy.

### Journey results

All twelve completed all eight authored Surface encounters and reached the Hub. All received the authored 75g return, and the 65g first-recruitment offer was affordable. All 84 ordinary encounter battles were won on the first attempt. The Goblin Lord required 15 attempts total, including three genuine defeats in one Zhaivra journey; no encounter exceeded three defeats, no journey exceeded three total defeats, and the eight-defeat cap was never reached.

| Drifter | Seed | Defeats | Lord attempts / wins | Hub HP / Mana | Recruitment |
| --- | ---: | ---: | ---: | ---: | --- |
| Branoc | 20261201 | 0 | 1 / 1 | 111 / 4 | 75g available; 65g affordable |
| Branoc | 20261202 | 0 | 1 / 1 | 106 / 4 | 75g available; 65g affordable |
| Branoc | 20261203 | 0 | 1 / 1 | 99 / 4 | 75g available; 65g affordable |
| Azhvielle | 20261201 | 0 | 1 / 1 | 57 / 10 | 75g available; 65g affordable |
| Azhvielle | 20261202 | 0 | 1 / 1 | 67 / 7 | 75g available; 65g affordable |
| Azhvielle | 20261203 | 0 | 1 / 1 | 62 / 4 | 75g available; 65g affordable |
| Zhaivra | 20261201 | 0 | 1 / 1 | 74 / 2 | 75g available; 65g affordable |
| Zhaivra | 20261202 | 3 | 4 / 1 | 72 / 2 | 75g available; 65g affordable |
| Zhaivra | 20261203 | 0 | 1 / 1 | 73 / 2 | 75g available; 65g affordable |
| Joruun | 20261201 | 0 | 1 / 1 | 103 / 2 | 75g available; 65g affordable |
| Joruun | 20261202 | 0 | 1 / 1 | 91 / 2 | 75g available; 65g affordable |
| Joruun | 20261203 | 0 | 1 / 1 | 111 / 2 | 75g available; 65g affordable |

`Lord attempts / wins` records attempts and successful victories at the boss. Zhaivra's seed `20261202` consists of three defeats followed by one victory. Battle-end resources are recorded before settlement or checkpoint restoration.

### Character and pressure summary

| Drifter | Hub / recruitment | Defeats; Lord wins / attempts | Actual enemy HP removed | Incoming direct HP removed | Healing actions; HP restored | Defend | Key use and resource evidence | Super offers / activations / resolutions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Branoc | 3/3; 3/3 | 0; 3 / 3 | 3,555 | 2,013 | 40; 1,282 | 0 | Brace 114; Ironwake 222; Brace Mana 570; Third Gate Super 1,800 | 18 / 18 / 18 |
| Azhvielle | 3/3; 3/3 | 0; 3 / 3 | 3,555 | 1,647 | 39; 942 | 6 | Mournglass 200 casts / 600 Mana; 111 Frost applications; Causality Nullwake Super 1,800 | 25 / 18 / 18 |
| Zhaivra | 3/3; 3/3 | 3; 3 / 6 | 3,987 | 2,757 | 65; 1,695 | 75 | Prepare Poison 6; Infused Barb 6 / 30 Mana; Hollowstring Trine 158 / 632 Mana; Starless Meridian Super 1,600 | 16 / 16 / 16 |
| Joruun | 3/3; 3/3 | 0; 3 / 3 | 3,555 | 1,122 | 21; 549 | 0 | Full Storm completions 18; Lightning Palm 315 Mana; transformed Lightning Storm 112 Mana; Coagulated Torrent Super 1,200 | 16 / 12 / 12 |

Direct damage is actual enemy HP removed, not theoretical damage including overkill. Each ordinary encounter composition and boss attempt has per-action traces, enemy action/phase records, first-elimination timing, actual HP changes, resource use, status outcomes, and battle entry/end snapshots in the archive. The report's healing totals are resolved HP restored. Seven Azhvielle and four Joruun Super offers were not selected when their fixed policies prioritized completing an in-progress Frost/Storm sequence; every selected Super resolved. No resource spend was left unclassified.

Zhaivra's one difficult journey is a meaningful qualification signal, not hidden by the 12/12 arrival result: the Goblin Lord produced the cohort's only defeats and the highest incoming direct HP loss (2,757 across the three journeys, including repeated attempts). Her guarded policy did heal and Defend; the candidate is not uniformly forgiving. Branoc had zero defeats and retained 99–111 HP at the Hub, consistent with remaining the more forgiving introduction. Azhvielle also cleared all seeds without defeats but ended at 57–67 HP, with substantial healing and six Defend actions. Joruun's sequence remained affordable and resolved, with no defeats in this sample.

### Historical comparison and limits

For the same three seeds at 65% with Surface Momentum disabled, preserved B2.2G recorded Branoc at 3/3 Hub arrivals with 0 defeats, Zhaivra at 2/3 (seed outcomes 2 defeats, retry-cap stop at 8, and 5 defeats), and Joruun at 3/3 with 2, 4, and 3 defeats. B2.3E records 3/3 for all three, with Zhaivra's defeats reduced to 0, 3, and 0 and Joruun's to zero. Those comparisons are not isolated estimates of the 50% boss adjustment: B2.3E also corrects Super access and uses guarded Zhaivra recovery with Defend available; the changed action sequences alter later RNG alignment.

For Azhvielle, B2.3C's canonical single-target `freeze_resource_aware` reference at uniform 65% already reached the Hub 3/3, with six total defeats and nine Lord attempts. B2.3E's same named specialized policy reached the Hub 3/3 with zero defeats and three Lord attempts. B2.3E additionally uses the 50% Lord setting and qualified Super activation, and captures final battle resources at the corrected boundary; this is not a causal estimate of any one change. B2.3D remains unsuitable as a balance authority because its Super integration assumption was wrong.

The predeclared primary criteria were met: all starters arrived 3/3, no encounter had more than three defeats, no journey exceeded five defeats, all journeys retained 75g, and all 65g recruitment offers were affordable. The outcome supports **consideration for a production implementation decision**, not automatic implementation or full campaign qualification. The result is directional only: three seeds per starter, diagnostic damage overlay, and simultaneous correction of measurement/policy issues limit attribution and generalization. B2 remains OPEN; no B2.3 production implementation, closure, or M9 work is authorized.

### Evidence and qualification

- Corrected complete-trace archive: `docs/current/milestones/b2-3e-localized-surface-evaluation.json.gz`, 194,800 bytes; SHA-256 `CF06309696515FB1B9EE45EEE855F78300C0AC84CA33E9FDD4CE4F9AC4B1D310`. The archive was reopened and parsed; it contains exactly 12 scenarios and 10 source fingerprints matching the current diagnostic source/test files. The stored summary equals a fresh `summarize(scenarios)` result. A separate trace aggregation confirms 12 Hub arrivals, 12 affordable recruitment offers, 99 battles, three defeats, and 75/64/64 Super offers/activations/resolutions.
- Reproduce the fixed cohort with `PYTHONPATH=root/.venv/Lib/site-packages;root/src;root/tools;root/tests python root/tools/b2_3e_diagnostic_integration.py --output docs/current/milestones/b2-3e-localized-surface-evaluation.json.gz`. The committed output uses deterministic JSON ordering and gzip metadata.
- The invalidated pre-capture-fix archive is retained as described above. It is not overwritten or silently discarded.
- Historical B2.3D archive: 2,085,580 bytes; SHA-256 `E2F1CFEDF356C96BE577865984ADD40EF268C66ECDACFA94B58C966DF1D1B3D9`; 24 scenarios, 276/276 source fingerprints, stored aggregate reconciled. Its committed bytes were not regenerated or modified. Historical B2.3C and B2.2G archives remain unchanged at SHA-256 `D93CE782D5F207ECD2FF8F13C654965889C5D7203F04968CC0EB7BB7E40794E7` and `6BF257005858BD40AF40306E44053EA4DCB4765774D2DDBFF141CD5F4DEDCACA` respectively.
- Local qualification: **21** focused B2.3E tests passed; **68** tests passed across the B2.2E/B2.3C/B2.3E/starting-viability diagnostic regression set; **374** applicable battle, combat-state/resolver, status, character-route, session, checkpoint, and route-lifecycle tests passed. Python compilation passed and `git diff --check` was clean. The complete hosted Tests and rolling export outcomes are reported against the exact pushed SHA; no MicroPython matrix is applicable because only diagnostic tooling, tests, evidence, and this report changed.

**STOP:** B2.3E measurement and report only. Preserve B2 as OPEN. No production gameplay change, additional matrix, B2 closure, or M9 work is authorized.

## B2.3G | Localized Combat Configuration Implementation and Qualification

**Status:** Implementation and local and exact-SHA hosted qualification complete. B2 remains OPEN.

### Runtime configuration

The approved B2.3E candidate is now represented as sparse, authored per-node configuration on `RouteSpec`, not by changing canonical enemy definitions or wrapping the production resolver:

| Surface node group | Enemy-attributed damage retained | Momentum |
| --- | ---: | --- |
| Seven ordinary encounters | 65% | Disabled for both factions |
| `surface_goblin_lord` | 50% | Disabled for both factions |
| Every unconfigured encounter, including all later dungeon routes | 100% | Enabled |

`OverworldSession` resolves the active route/node configuration when it constructs a `Battle`. The configuration belongs to that battle's `CombatState`; it is not serialized, does not modify authored enemy data, and cannot leak into a later encounter. `Battle` defaults remain 100% damage and enabled Momentum. No save schema or global setting changed.

The reusable engine operation is `root/src/app/combat/damage_scaling.py`. `scale_resolved_damage` is called after canonical resolution and immediately before HP removal for both direct attacks and each start-of-turn Burn, Poison, or Frostbite tick. It uses the source and target combatant identities: only enemy-attributed damage to a non-enemy target is scaled. Healing, resource costs, player damage, enemy-on-enemy damage, self-backlash, and environmental damage are unchanged. Zero remains zero; positive damage uses floor rounding and a minimum of one. The same helper is used by both direct and status damage, so scaling is applied once at each authoritative damage boundary.

Momentum's existing shared state now accepts a battle-local enabled flag. Disabled Momentum stays neutral, does not shift, and grants neither faction critical, damage, nor mitigation bonuses. Terminal and browser battle views label it Disabled and show no bonuses; Python remains authoritative and no visual state is persisted. The runtime module is under `root/src/app/combat/`, not the development-only `root/tools/` package, and the static browser build packages it through the normal explicit runtime collection. No platform-specific resolver or general modifier framework was added.

The historical B2 measurement harness now explicitly resets the production route values to its own diagnostic configuration before applying its existing overlays. This prevents double application and preserves the interpretation of archived B2.2/B2.3 measurement outputs. The production qualification runner opts into the authored route settings and verifies the actual `Battle` configuration at every Surface encounter.

### Fixed production qualification cohort

The fixed cohort began from New Game and used the qualified B2.3E policies, seeds `20261201`–`20261212` for each of Branoc, Azhvielle, Zhaivra, and Joruun, balanced advancement through the authoritative service, authored enemy HP/composition/rewards, and the existing eight-defeat per-encounter cap. No consumables, equipment, levels, or rewards were injected. The first twelve journeys were gated against the preserved B2.3E archive before the remaining 36 were run; all twelve gameplay records and their effective route settings matched.

| Drifter | Hub arrivals | Total defeats | Defeats by seed (only nonzero seeds shown) | Maximum at one encounter |
| --- | ---: | ---: | --- | ---: |
| Branoc | 12/12 | 0 | None | 0 |
| Azhvielle | 12/12 | 0 | None | 0 |
| Zhaivra | 12/12 | 3 | `20261202`: 3 | 3 |
| Joruun | 12/12 | 5 | `20261204`: 1; `20261205`: 1; `20261211`: 2; `20261212`: 1 | 2 |

All 48 runs received the authored 75g Surface return and could afford the 65g first-recruitment offer. No run hit the eight-defeat cap, exceeded three defeats in one encounter, or exceeded five total defeats. The record does not claim every run was defeat-free: all three Zhaivra defeats occurred against the Goblin Lord on one seed; Joruun accumulated five Lord defeats across four seeds. These remain visible in the archive, not tuned away. All seven declared acceptance checks passed.

The deterministic, compressed archive contains all 48 journeys, detailed battle/event/resource snapshots, the twelve B2.3E comparisons, acceptance aggregates, 56 source fingerprints, and exact-SHA qualification metadata: `docs/current/milestones/b2-3g-production-qualification.json.gz` (640,150 bytes; SHA-256 `39B6F31849A8A351446B1F10258ACFA52301C5C21D030A8DE0E739ACCF8B9CA0`). Its reader reopens the gzip payload, recomputes all aggregates, verifies the exact journey count, and checks source fingerprints. The B2.3E historical archive remains unchanged.

### Local qualification and boundary

On CPython 3.14.6, local qualification passed **3,081 root tests** and **99 web tests**. Authored-content validation passed (30 enemies, 4 weapons, 4 Drifters, 75 encounters, 7 routes, 3 recruitment events); generated catalog check, Python compilation, and the **386-file** browser build passed. The full built-site Playwright smoke completed all emitted campaign, save/reload, accessibility/responsive, and browser qualification markers without page errors.

The exact pinned MicroPython executable was verified as v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. Native CPython, forced-overlay CPython, MicroPython, and semantic parity passed. The owner-approved 1488 KiB stable profile passed 3/3; the 1216 KiB expected memory-limit profile passed 3/3. No heap threshold was changed. Full probe identity and matrix results are appended in `docs/probe.md`.

Implementation SHA `0508a2edf886be96f3714a4cb8a30e16837914a5` passed exact-SHA hosted qualification in [Actions run 47349839713](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47349839713): 3,081 root tests, 99 web tests, 57 profile-service tests, authored-content validation, compilation, browser build and cumulative Playwright smoke, PostgreSQL integration, migration-from-zero, and Alembic parity. The [rolling export run 47349839714](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47349839714) also passed. The final cohort archive hash is recorded above. B2 remains open; this package does not approve any other balance change or begin M9.

## B2.4 | Final Integrated Campaign Qualification

**Status:** Fixed chronological cohort and local qualification complete. The original exact-SHA hosted Tests and rolling-export jobs passed; the Profile Service/PostgreSQL failure is preserved below and addressed by B2.4A. B2 remains OPEN pending B2.4A hosted qualification, B2.5 independent review, and owner disposition. No gameplay values or production runtime files changed.

### Baseline and evidence

The cohort uses the accepted B2.3G production implementation `0508a2edf886be96f3714a4cb8a30e16837914a5`, starting qualification head `ee2edba5ce82175ef312d8a6bd25cd706288ecbf`, and fixed seed `20261201`. The preflight verified the accepted B2.3G evidence archive, 48 production journeys, 12 diagnostic-equivalence comparisons, preserved Branoc trace, and byte identity of all **408 production-runtime files** against B2.3G. Surface references for all four starters matched their accepted B2.3G outcomes and resolved events. The production configuration remained 65% enemy-attributed damage with Momentum disabled for ordinary Surface encounters, 50%/disabled for the Goblin Lord, and 100%/enabled in the tutorial and every subsequent floor.

The deterministic archive [`b2-4-integrated-campaign-qualification.json.gz`](b2-4-integrated-campaign-qualification.json.gz) contains exactly four New Game journeys, full authoritative session/battle/resource evidence, source fingerprints, independently recomputed aggregates, and qualification metadata. It was reopened after its hosted-result update; its scenario count, summary, and source fingerprints were verified unchanged. Size: **557,451 bytes**; SHA-256: `a800d814d563b646c97946b55648eaa4cc4c80062c25fbc83b6d51889d12e262`.

### Fixed cohort outcomes

| Journey | Starter -> recruited partner | Surface return | First recruitment | Tutorial | Floor I clear/reload |
| --- | --- | ---: | ---: | --- | --- |
| A | Branoc -> Azhvielle | 75g; 0 defeats | 65g; 10g remains | Won | Clear; loaded |
| B | Azhvielle -> Zhaivra | 75g; 0 defeats | 65g; 10g remains | Won | Clear; loaded |
| C | Zhaivra -> Joruun | 75g; 0 defeats | 65g; 10g remains | Won | Clear; loaded |
| D | Joruun -> Branoc | 75g; 0 Surface defeats | 65g; 10g remains | Won | Clear after one boss defeat and bounded retry; loaded |

All pairs were legal and each starter completed an actual two-member Floor I outing. No resources, levels, equipment, or rewards were injected. Each journey's ledger reconciled to its final authoritative save. The accepted Surface encounters and tutorial were executed through production configuration, not diagnostic overlays.

### Branoc campaign continuation

Journey A continued from its legitimately saved New Game state through extraction and secured settlement, Floor I replay and clear, Floors II-IV, Floor V approach, and the four-Drifter reunion. The Floor I extraction returned to the authored beginning; the later complete Floor I run settled and reloaded. The campaign used **8 of 8** declared post-Surface outings: two Floor I outings (one partial extraction and one full clear) plus six subsequent outings.

The additional newcomer-pair Floor I replay ended in an enemy defeat at `floor_one_battle_09` and returned to Hub. It is explicitly recorded as a defeat, not a Floor I clear. The prior Floor I clear was preserved on save/reload, so the already-satisfied campaign prerequisite remained valid and the bounded journey continued; no retry bound was increased. This one loss does not replace or weaken the required successful Floor I clear.

| Stage | Verified deployment/result |
| --- | --- |
| Surface and tutorial | Branoc alone on Surface; Branoc/Azhvielle in tutorial and ordinary Floor I |
| Floor II | Branoc/Azhvielle pair; existing temporary Joruun helper joined the boss; three actual boss combatants |
| Floor III boss | All four permanent Drifters participated |
| Floor IV and Floor V approach | Legal Branoc/Azhvielle pair |
| Floor V reunion | All four permanent Drifters participated; Floor V clear and Region 2 unlock persisted after reload |

Encounter 08's authored Floor IV recovery and armor rewards were each recorded once. The armor began unsecured, was secured at the subsequent Rest, and retained its instance identity across reload. The first Floor IV clear awarded the authored Grade-IV Magic Crystal; the final shared inventory contains two Grade-IV Crystals, including the later Floor V first-clear award. Floor IV entry confirmed the Drowned Reliquary fact; its boss clear promoted the Ashen Vault fact to Rumored, and the Floor V approach confirmed it. This cohort does not claim to requalify optional permanent-discovery search paths, which retain their prior M8.4 qualification evidence.

The representative Floor IV Training expedition launched with inactive Zhaivra/Joruun assigned and Branoc/Azhvielle active. Energy changed from 100 to 90, the existing 20-minute timer elapsed, and claim/reload preserved the report. Its secured base XP was 3,480, with individual awards of 349 to Zhaivra and 347 to Joruun after Intuition adjustments. The campaign also exercised legitimate Alchemist supply purchase/packing/use, Blacksmith equipment purchase/equip and component crafting, material expenditure, Crafting XP, and equipment-instance save/reload.

Final reload records Floor V clear and Region 2 unlocked, all four recruited Drifters, Branoc at Level 23, and **921 shared gold**. The archive's authoritative session-input ledger reconciles all four journeys' gold, shared/carried items, crafting XP, expedition energy and final inventories without unexplained deltas. The aggregate acceptance check passes all four journeys and all **137/137** recorded battle configurations.

### Qualification and handoff

On CPython 3.14.6, the full root suite passed **3,104 tests** and the web suite passed **99 tests**. The focused B2.4 suite passed **23 tests**, including the route-clear, replay-loss, and archive-summary regressions. Authored content validation, generated catalog check, the 204-entry portable dataclass manifest, compilation, 386-file browser build, and full Playwright browser smoke passed.

Exact-SHA hosted run [47387857213](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47387857213) on candidate `729d9e5cd16900797c574a44e64eeae3269a1e97`: the Tests job passed (3,104 root tests, 99 web tests, content validation, compilation, browser build, and cumulative Playwright smoke). The Profile Service (PostgreSQL) job failed before service behavior could be qualified: 55 tests failed and 2 passed because FastAPI 0.165.1 calls OpenTelemetry `get_logger` with an incompatible signature. The service requirements currently allow `fastapi>=0.121,<1`; the trace is in FastAPI's telemetry adapter. Migration-from-zero and Alembic parity were skipped after that failure. This is a dependency-compatibility blocker outside the B2.4 campaign changes; no profile-service dependency or runtime changes were made. The [rolling export run 47387857218](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47387857218) passed on the same exact SHA.

No production runtime changed. The exact pinned MicroPython v1.29.0 identity remains 488,960 bytes with SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`; the accepted 1488 KiB stable profile remains 3/3, 1216 KiB expected-limit profile 3/3, and semantic parity PASS. B2.4 records this as retained by the verified 408-file runtime equivalence; it does not claim a fresh MicroPython matrix.

**Handoff:** B2.4 establishes a reproducible all-starter opening and one complete legitimate campaign path through the reunion. It does not establish universal success for all builds or party compositions. Preserve B2 as OPEN until B2.5 independent review and owner disposition. No additional balance investigation, numerical adjustment, automatic B2 closure, or M9 work is authorized.

The campaign evidence is ready for B2.5 independent review, but the separate B2.4A hosted qualification must pass before the hosted profile-service/PostgreSQL requirement is complete. Do not infer a B2 seal from campaign results alone.

## B2.4A | Profile Service Dependency Compatibility Correction

**Status:** Owner-authorized dependency correction implemented and exact-SHA hosted qualification passed. B2 remains OPEN pending B2.5 independent review and owner disposition.

### Confirmed cause and correction

The successful B2.3G service run [47351573281](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47351573281) installed FastAPI 0.165.1 with OpenTelemetry API 1.45.3 and passed 57 tests. The failed B2.4 run [47390891240](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47390891240) installed the same FastAPI, Starlette 1.10.0, and SQLAlchemy 2.1.9, but OpenTelemetry API 1.46.0; 55 tests failed and 2 passed before service behavior could be exercised. Its trace ended at FastAPI `telemetry/_asgi.py:332` with the `get_logger` positional-argument `TypeError`. Migration-from-zero and Alembic parity were skipped. This historical failure remains recorded as a failure; it is not rewritten as a pass.

The service's single repository installation boundary is `root/services/profile_api/requirements.txt`, consumed by the hosted workflow. It now pins the previously qualified pair, FastAPI 0.165.1 and OpenTelemetry API 1.45.3. The pins should be reviewed only when a newer FastAPI/OpenTelemetry pair passes the real service request regression and the complete profile-service qualification; no service code, telemetry behavior, migrations, or business logic changed.

### Local verification

In a clean CPython 3.14.6 environment installed through the service requirements, the failing pair reproduced the hosted exception on `GET /v1/health`. Keeping FastAPI 0.165.1 and changing only OpenTelemetry API to 1.45.3 made the same actual request return HTTP 200 with `{"status":"ok","api_version":"v1"}`. The edited requirements installed FastAPI 0.165.1/OpenTelemetry API 1.45.3; `python -m pip check` found no broken requirements. The service suite passed 38 tests; 19 PostgreSQL-dependent tests were skipped because the local Docker daemon was unavailable. Service and game-persistence compilation passed. The complete PostgreSQL/profile-service results are recorded after exact-SHA hosted qualification below.

No production game runtime, authored content, save schema, or B2.4 campaign evidence changed. The B2.4 archive remains unchanged at SHA-256 `a800d814d563b646c97946b55648eaa4cc4c80062c25fbc83b6d51889d12e262`. MicroPython remains covered by the existing 408-file production-runtime equivalence and approved 1488/1216 KiB results.

Implementation commit `19497f0131104d1e7c8338c6768a6c896cb662fe` passed exact-SHA hosted qualification in [Actions run 47405657632](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47405657632): 3,104 root tests, 99 web tests, and all 57 profile-service tests passed. Authored-content validation, compilation, browser build, cumulative Playwright smoke, PostgreSQL integration, migration-from-zero, and Alembic parity passed. The resolved environment installed FastAPI 0.165.1 and OpenTelemetry API 1.45.3. The [rolling export run 47405657365](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/47405657365) passed on the same exact SHA. This successful qualification supplements, and does not rewrite, the preserved B2.4 failure above. No fresh MicroPython run was needed because production runtime files are unchanged and the existing runtime-equivalence evidence applies.

## B2.5 | Final Acceptance and Closure

**Disposition:** The owner accepted the independent B2.5 review on 2026-12-12. B2 Integrated Campaign Balance is CLOSED, and the existing production balance configuration is accepted for V1.0.

The accepted review confirms:

- All production balance changes remained within the approved scope.
- All 48 starting-character qualification journeys reached the Hub and could afford first recruitment. All 392 recorded Surface battle attempts used the approved combat configuration.
- All four integrated campaign journeys completed Floor I and successfully reloaded. The Branoc journey demonstrated legitimate progression through Floor V and the persistent Region 2 unlock.
- All 137 integrated battle configurations matched their expected settings, and independent reconciliation of shared gold matched the recorded final state across all four journeys.
- B2.4A resolved the profile-service dependency failure and passed exact-SHA hosted qualification, including PostgreSQL integration, migration-from-zero, and Alembic parity.

The documented limitations on sampled strategies, party compositions, long-term economy, and profession progression are accepted. Universal success across every possible build or strategy was not an acceptance requirement. Preserve all measurement archives, historical failures, investigation findings, and limitations unchanged.

The accepted production configuration is:

- Azhvielle's approved global Mana costs: Gloamweight Sepulcher 4, Mournglass Bloom 3, and Gravemantle Rupture 6.
- Surface-local enemy-attributed damage retention of 65% for ordinary encounters and 50% for the Goblin Lord, with Momentum disabled on the Surface. The tutorial and all post-Surface combat retain the existing 100% damage configuration and enabled Momentum.
- Existing XP progression, three Growth Points per level, authored enemy profiles and encounter compositions, intended overleveling benefits, and Tier V rarity remain unchanged.

The separate [Crafting Progression Balance Review](../../future/crafting-progression-balance.md) remains outstanding as an independent balance campaign; it does not reopen or block B2 closure. M9 remains subject to separate authorization.
