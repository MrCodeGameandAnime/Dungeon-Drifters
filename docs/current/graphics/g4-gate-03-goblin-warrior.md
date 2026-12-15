# G4 final qualification · Gate 3: Goblin Warrior

**Disposition:** Gate 3 passed and was accepted by the supervisor on December 15, 2026. The run stops at Woodland Rest before any Rest action or Warrior Patrol entry. Owner closeout remains pending the authorized Approach checkpoints and review.

**Exact tested gameplay source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The synchronized `graphics` documentation head at test start was `1239253ad9f57ba56cd61e8205d664abcf9c072a`; it contains only earlier qualification documentation after the tested source. No production source changed for this gate.

**Hosted baseline qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact gameplay source SHA.

**Local browser:** Chrome for Testing headless shell `153.0.8010.12`, Windows host. The browser build contained 394 runtime files and Pyodide `314.0.7`. Three profiles used 1440×900 desktop; Joruun used 844×390 landscape touch emulation. This does not qualify physical hardware.

## Authentic Goblin Warrior continuation

Each browser context imported its own Gate 2 `continue-storage.json`. The saved profile envelope fingerprint matched its Gate 2 record, the saved route node was `surface_warrior_solo`, and ordinary Continue returned to Goblin Warrior. No battle stats, health, item state, randomness, or outcome was injected or altered.

Each battle entered authoritative route `surface`, node and encounter `surface_warrior_solo`. The live eligibility exposed the matching starting Drifter and one `goblin_warrior` instance. The renderer displayed the Woodland Road scene with one layer per combatant. Python randomness remained unseeded. Combat used normal commands and enabled live engine offers; Super was selected when offered, Heal was used only when offered and the Drifter was at or below half health, and otherwise the first enabled enemy-targeted move or Defend was used. Python resolved every action and the encounter outcome.

| Starting Drifter | Viewport | Outcome | Player turns | Result events observed |
| --- | --- | --- | ---: | ---: |
| Ser Branoc | Desktop 1440×900 | Won Goblin Warrior | 8 | 19 |
| Azhvielle | Desktop 1440×900 | Won Goblin Warrior | 14 | 31 |
| Zhaivra Kelyth | Desktop 1440×900 | Won Goblin Warrior | 11 | 25 |
| Joruun Veyr | Landscape touch emulation 844×390 | Won Goblin Warrior | 10 | 22 |

Every battle produced unique presentation event IDs and displayed Drifter and Goblin Warrior action, reaction, defeat and victory clips. No page errors or non-aborted request failures were recorded.

## Woodland Rest boundary

After each victory, the route advanced to `surface_rest_after_warrior_solo`. The visible scene ID was `woodland-rest`, the location heading was “Woodland Rest”, and the normal `Rest` action was present and enabled. “Continue Without Rest” and Save were also shown. No `Enter Battle` action was visible. The Rest action was deliberately not activated, so the route did not advance to Warrior Patrol.

Each profile was saved through the shared Options → Save flow at the Rest boundary. Its local sequence advanced from 2 to 3, and the saved envelope records `surface_rest_after_warrior_solo`. The real storage states are retained for the next checkpoint.

| Profile | Gate 2 source save SHA-256 | Woodland Rest save SHA-256 |
| --- | --- | --- |
| Ser Branoc | `220723e262e64cb7815c62bfa4c45dbe83a5f99673c208386d98ab143f2f79de` | `2cf1d2aeb675d48dab80b05fea6c099adac81d9cfdac84f56bbf6ce7ea730c0c` |
| Azhvielle | `ef8ebd8a2434ed79ea2f90178268df70d11e0f77318014dec5e54e0d5e135ae0` | `b0e35d57f60fcf9be5960d769c98069bae0bb9f7f9e2af50ffbfe25280ce8bfe` |
| Zhaivra Kelyth | `2e5384a9b7604b2fc59be50c5df78888083edf1215dee97474ef4ea6080f914c` | `5464e5f51b49a9f9d6df36bd84368e4997a3ed1207aa0a9da0d1ef71b0116362` |
| Joruun Veyr | `b18b2b3a61fdf29fe2b681f4a9b59a000265eddcd6297f5673eac07d094f9cff` | `f9e36f103e30c0aab3ebc839375adaf0be2ebd116f8c95e69997dcbd0a57ca94` |

## Evidence and limits

Screenshots, per-turn actions, resolved presentation events/clips, profile envelopes and Playwright storage states are stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-03-goblin-warrior-20261215\evidence\`

The aggregate is `gate3-summary.json` (SHA-256 `401a6a7b77e8c063b39d6761b69a3dcce936047c46f8fa9a872b532f2652bc32`). Each profile directory includes restored overworld, battle opening, first-turn, Woodland Rest arrival and savepoint captures plus `qualification.json`, `save-envelope.json` and `continue-storage.json`. Preliminary harness attempts are kept separately under `attempt-01-selector-correction\` and `attempt-02-save-trigger\`; they are not qualification evidence. The final run passed after correcting the harness selectors, with no game defect inferred from those attempts.

At the time of this historical Gate 3 run, the 844×390 landscape emulation showed the Rest scene but its next-action row required scrolling. This was tracked as nonblocking in [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47). After the owner correction at `ccda6562f387fe4f04378486877c4ad8c9055487`, focused checks at all three Rest scenes passed on 844×390; #47 is closed. The desktop Rest actions fit in the captured viewport.

Under the owner's December 15 scope amendment, the four authentic staged campaigns count as valid end-to-end campaign-continuity evidence. These same profiles later completed the Approach and first Hub arrival, followed by one representative uninterrupted graphical journey on the final candidate; see the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Physical mobile/controller hardware, comprehensive browser/GPU memory investigation (#40), expanded browser compatibility, and per-gate engine requalification are outside frozen V1.0 scope and are not release blockers.

**Stop point:** Woodland Rest is current. Do not activate Rest or proceed to Warrior Patrol until the next separately authorized checkpoint.
