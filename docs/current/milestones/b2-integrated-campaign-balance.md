# B2 Integrated Campaign Balance

**Status:** B2.1 measurement complete; B2.2 findings submitted for owner review. B2.3 is NOT AUTHORIZED.
**Baseline:** B1 implementation `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`
**Baseline hosted CI:** [46560722663](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46560722663)
**Report date:** 2026-11-30

## Decision Boundary

B1 is closed and sealed. This report records measurement and candidate adjustments only. No gameplay, authored-content, progression, reward, economy, or runtime value has been changed. Explicit owner approval is required before B2.3.

The qualified MicroPython identity is v1.29.0, 488,960 bytes, SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`. The accepted profile remains 1488 KiB stable 3/3, 1216 KiB expected memory limit 3/3, and semantic parity PASS. Earlier B0, R0-R12, M8 and B1 measurements remain historical evidence and were not replaced.

## Evidence

- [Compressed deterministic B1 measurement data](b2-b1-baseline-measurements.json.gz), including individual fight results, route sequences, source values, and policy metadata. SHA-256: `2bab4d7f0da22613fdddc936cdfc49507a90f306adcbed9f8db0eda35dc05cc6`.
- The uncompressed JSON representation was byte-verified against the archive before cleanup. SHA-256: `50908717d19052fa780c4db03a68b595b0a94806cb2367339214c7c9fc70f0d2`.
- [Measurement harness](../../../root/tools/b2_campaign_audit.py), SHA-256 `8164ef5183cfeb4efc2d0126a11aa9f4e49e675ad95dc9a8b4b091ca48ab6947`; focused tests: `root/tests/test_b2_campaign_audit.py`.
- Measurement code used the exact B1 runtime/content tree: the diff from qualified B1 `0ec9ac9` to pre-audit HEAD `7c4151fe778a7a64c807bed8bc65b72804d1c3cf` contained no changes under `root/src` or `root/content`.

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

### Limits

- Three paired seeds show reproducible scenarios, not a statistical proof of every random outcome.
- The sequential model does not use carried potions, Smoke Bombs, Return Talismans, vendor purchases, sale proceeds, or expedition reports. It restores HP/Mana only at authored Rests.
- XP is not awarded inside an outing in the route model, so level and stats do not rise between nodes. The isolated level profiles do not model a chronological campaign save or character recruitment schedule.
- Battle matrices do not execute `OverworldSession` settlement, extraction/death banking, persistence, inventory transactions, first-clear rewards, or expedition timers/claims.
- Static reward/drop expectations assume every encounter is won and use authored probabilities; they are not observed acquisition rates.
- High-level builds are transparent role-priority comparison builds, not optimized player builds. They use minimum-stat common field armor and no upgraded armor, accessories, or non-starting components.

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

All 21 Level 25 losses were isolated single-Drifter trials against the Surface Goblin Lord (9 burst, 5 cautious, 11 Mana-saver losses). No pair-route campaign failed in the one-seed Level 25 route sample because of that boss. All Level 75+ isolated fights won in this sample. The Floor III, Floor IV and Floor V content is authored at Tier II/III; these results show that repeat-grinded, developed parties can overpower its current tiers, but do not by themselves establish a defect.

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

The first two dungeon clears yield 263 raw gold in this full-victory projection. Recruiting D3 and D4 costs 130 combined; one 100g Return Talisman would leave 33g before other purchases. This is a tight early budget, but the audit found no buy/sell arbitrage in the authored half-price resale rule and does not classify the intended purchase tradeoff as a defect.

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

Current carry capacity is six items. Healing Potion restores 40% maximum HP; Mana Potion restores 30% maximum Mana. Smoke Bomb and Return Talisman are existing extraction tools. The combat policies do not consume any of these items, so the sequential attrition results are conservative for supply use but cannot quantify their sustainability or purchase affordability.

Expedition contracts remain 100 maximum energy, 10 per assignment, one energy per 540 seconds, 20-minute duration, and Training rewards 20% of secured base XP collectively. This measurement audits those values and eligibility statically; it does not wait through timers or claim expedition reports. No energy/reward change is proposed.

## Findings

| ID | Severity | Finding | Disposition |
| --- | --- | --- | --- |
| B2-F1 | P2, conditional | Level 75-250 builds overpower the tested B1 campaign: every isolated fight won, and route sequences completed all sampled combinations. This may conflict with “Levels 75-100 remain deliberately demanding,” but only if that intent applies to the current Tier III content after extensive replay/grinding. | Requires owner definition of “demanding”; not a proven progression defect. |
| B2-F2 | P2, evidence gap | Level 1 attrition is severe, and the Level 25 Floor III sequence missed completion in 1/6, 2/6, and 3/6 runs by policy. The model carries no items, never uses supplies, and uses one seed without mid-outing XP. | Do not tune from this sample. A supply-aware, extraction/replay progression journey is needed if the owner wants a stronger scarcity conclusion. |
| B2-F3 | P3, watch | Some legal pairs are weaker in the Floor III ordinary-fight sample; all six still won at least 12/27 trials there under the tested policy. | Differentiation is present; no pair-lock or numerical correction is justified by three seeds. |
| B2-F4 | Informational | Early gold leaves little surplus after recruitment and one Return Talisman; Grade-family drop expectations vary substantially by route; Tier V has a geometric long tail. | No exploit or confirmed economy defect found. The purchase priorities and rarity may be intended. |

No P0 or P1 finding was identified. In particular, the audit found no pair that is empirically impossible in required pair content under all tested conditions, no dominant infinite vendor arbitrage, and no failure of the authored Tier V rarity contract. This is bounded evidence, not proof for untested player strategies or random outcomes.

## Candidate Adjustment Table (Not Approved)

The options below are sensitivity evidence for review, not recommendations to change sealed values automatically.

| Topic | Current value | Candidate | Measured consequence / tradeoff | Recommendation |
| --- | --- | --- | --- | --- |
| Preserve current B1 | Authored Tier III enemy HP unchanged; 3 GP per level | No change | L75+ wins 100% of 2,655 isolated encounters per level across the three policies, and 105/105 route-policy samples per level clear. Preserves B1/M3 contracts and overleveling as a reward. | Preferred unless the owner confirms that current Tier III content must challenge heavily replayed Level 75-100 parties. |
| Tier III durability sensitivity A | Each authored Tier III HP value unchanged (observed range 70-528) | Multiply Tier III enemy HP by 1.5, rounding up (range 105-792) | Shadow-only, one-seed route test: Level 25 Floor IV completion was 5/6 burst, 1/6 cautious, 2/6 Mana-saver; Level 75 remained 6/6 for all policies. It worsens moderate-level attrition without making high-level routes demanding. | Not recommended as a global fix. |
| Tier III durability sensitivity B | Same baseline | Multiply Tier III enemy HP by 2, rounding up (range 140-1,056) | Shadow-only, one-seed route test: Level 25 Floor IV completion was 3/6 burst and 0/6 for the other policies; Level 75 still 6/6. Level 25 Floor V approach was 6/6 burst, 4/6 cautious and 4/6 Mana-saver. | Reject as a blanket correction; severe low-level impact and still fails the high-level objective. |
| Growth-point sensitivity | 3 Growth Points per level | 2 per level (calculation only; not battle-tested) | GP totals would change from 72/222/297/747 to 48/148/198/498 at Levels 25/75/100/250. This changes sealed M3 character advancement and would affect every campaign tier. | Not recommended without a separate owner decision and full progression remeasurement. |
| Supply/outing attrition | Six-item carry capacity and current supply effects/prices | No value proposed | Current route model doesn't use the six-item supply pack or simulate extraction, sales, purchases, and retries. | Measure before proposing a supply or economy change. |

The HP sensitivities changed only in-memory enemy instances inside the measurement run; no catalog, source value, or test fixture was modified. The Growth Point row is arithmetic against the current per-level rule, not a gameplay simulation.

## Owner Approval Gate

B2.1 and B2.2 are complete. Please decide:

1. Is “Levels 75-100 remain deliberately demanding” intended to apply against the current authored Tier III campaign after substantial replay and level grinding, or is it an aspirational principle for future higher-tier content?
2. Should the B1 baseline remain unchanged while the supply-aware repeat/extraction campaign journey is measured, or should a particular sensitivity be developed into a bounded B2.3 proposal? The tested global Tier III HP multipliers are not recommended.
3. Do you want any follow-up economy measurement before B2.3, especially a chronological run that spends, replenishes and claims actual supplies/rewards?

**STOP:** No B2.3 change is authorized by this report. Do not edit gameplay or authored values until explicit owner approval identifies the accepted adjustment(s). M9 remains separate and has not started.
