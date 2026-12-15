# G4 final qualification · Gates 4–5: Woodland Rest and Warrior Patrol

**Disposition:** Gates 4–5 passed and were accepted by the supervisor on December 15, 2026. All four authentic campaigns stopped at the Goblin Shaman arrival boundary; no Shaman battle was entered during those gates.

**Tested gameplay source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The graphics documentation head before this evidence-only update was `e41a99ca47bdc8f014e2d28d65100d8977320d31`. No production source changed for these gates.

**Hosted exact-source qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact tested gameplay source SHA. Per-gate engine requalification is outside the frozen V1.0 scope.

**Local browser:** Chrome for Testing headless shell `153.0.8010.12` on Windows. The build contained 394 runtime files and Pyodide `314.0.7`. Three profiles used 1440×900 desktop; Joruun used 844×390 landscape touch emulation.

## Woodland Rest recovery

Each browser context resumed its own genuine Gate 3 save at `surface_rest_after_warrior_solo`. The imported profile bytes matched the Gate 3 save fingerprint. No stats, inventory, outcome, or random state was injected.

The normal graphical sequence has two steps: selecting `Rest` on the Woodland Rest route opens the Rest choice screen; selecting `Rest` again performs recovery. The final run used the second `Rest` action for all four profiles and verified the authoritative feedback, “You rest at Woodland Rest. HP and Mana are fully restored. The route continues toward Warrior Patrol.” The route then displayed the Woodland Road scene and the Warrior Patrol `Enter Battle` action. None of the profiles selected `Continue Without Rest`.

The earlier harness attempts are retained outside Git under `attempt-01`, `attempt-02` and `attempt-03`. Those attempts treated the first `Rest` click as recovery, then selected `Continue Without Rest` from the choice screen; that skipped recovery. Azhvielle's defeat in that skipped-recovery attempt is not a release finding. The corrected full-rest run below completed without an engine or presentation error. Issue [#48](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/48) was closed as a mistaken reproduction after the correct interaction was verified. Issue [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47) was the separate nonblocking mobile visibility item and was later closed after focused checks on the owner correction.

## Warrior Patrol

Each profile entered authoritative route `surface`, encounter/node `surface_warrior_pair`, with its matching Drifter identity and two distinct `goblin_warrior` combatants. The woodland-road scene showed a layer for each live combatant. Combat used ordinary mouse commands and currently enabled engine offers; Python resolved turns and outcomes. Randomness was unseeded, and the browser used no fixture state or balance hooks. For Azhvielle, the normal action selector chose an enabled mana-cost move when available rather than repeatedly using the low-damage basic strike; this was ordinary player choice among authoritative offers.

All four battles ended with player victory. Each produced unique ordered-result event IDs, Drifter and enemy action playback, a Goblin Warrior defeat clip, and the Drifter victory clip. No browser page errors or failed network requests were recorded.

| Starting Drifter | Viewport | Player turns | Result events | Recovery feedback | Shaman save SHA-256 |
| --- | --- | ---: | ---: | --- | --- |
| Ser Branoc | Desktop 1440×900 | 20 | 53 | Engine confirms full HP/Mana | `5023107bbb548ca616954c7d0f8589719ecee06983004fab4299174f1ea9dcdd` |
| Azhvielle | Desktop 1440×900 | 13 | 34 | Engine confirms full HP/Mana | `0f5c359b8e6406b2232b2d2023756fafc433e75b5687bd8ac1e8af428e39b3df` |
| Zhaivra Kelyth | Desktop 1440×900 | 19 | 53 | Engine confirms full HP/Mana | `ffdd6fd047e0ee28ea93cf706d2581fb0cf1babd9ee0c1c69922c2219047eab6` |
| Joruun Veyr | Landscape touch emulation 844×390 | 19 | 50 | Engine confirms full HP/Mana | `a8389686c6c80994e32a2fec92b4fa0186c4ae1a6ebb1f2487b8ec1b24009480` |

The real profile saves advance to `surface_shaman_solo`. After saving, the screen showed the Goblin Shaman / Ritual Clearing arrival and `Enter Battle`; the test did not activate it. The saved profile envelope local sequence advanced once from the corresponding Gate 3 boundary, and each fingerprint is recorded with its save envelope.

## Evidence and limits

Qualification evidence is stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-04-woodland-rest-warrior-patrol-20261215\attempt-04-actual-rest\evidence\`

The aggregate `gate4-summary.json` SHA-256 is `3d06b88e828f3ba464e244734b3e41a65ddc66b52433efe731292fb149e35e41`. Each profile directory contains `qualification.json`, `save-envelope.json`, `continue-storage.json`, action/result/clip data, and captures for the Rest before/choice states, Warrior Patrol overworld/opening/first turn, victory at Shaman arrival, and Shaman savepoint. Earlier harness attempts remain preserved in separate subdirectories and are not qualification evidence.

The owner’s December 15 scope amendment counts the four genuine staged campaign saves as campaign-continuity evidence. These profiles later reached first Hub, and the representative uninterrupted graphical journey completed on the final candidate; see the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). The narrow mobile Rest visibility item in #47 was later resolved and closed after all three Rest stops passed focused 844×390 checks. Physical mobile/controller hardware, comprehensive browser/GPU memory investigation (#40), expanded browser compatibility and per-gate engine requalification remain outside frozen V1.0 and are not release blockers.

**Stop point:** Goblin Shaman arrival at `surface_shaman_solo`. Do not enter the Shaman encounter until the next separately authorized gate.
