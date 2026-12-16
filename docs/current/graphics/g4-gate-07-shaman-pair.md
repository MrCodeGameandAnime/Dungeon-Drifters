# G4 final qualification · Gate 7: Shaman Pair

**Disposition:** Gate 7 accepted by the supervisor on December 15, 2026. All four authentic campaigns stopped at Ritual Clearing Rest; the Rest action was not activated and Elite Patrol was not entered.

**Tested gameplay source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The graphics documentation head before this evidence-only update was `1f9fbf2f20e16056a26bd00ce36b9414ed2322d7`. No production source changed for this gate.

**Hosted exact-source qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact tested gameplay source. Per-gate engine requalification remains outside frozen V1.0.

## Shaman Pair battle

Each browser context resumed its own genuine Gate 6 save at `surface_shaman_pair`. Imported profile bytes matched their saved fingerprints. The overworld showed the Ritual Clearing scene and the normal `Enter Battle` action. Each battle exposed route `surface`, encounter/node `surface_shaman_pair`, the matching Drifter and two distinct `goblin_shaman` combatants. The renderer showed separate actor layers for the Drifter and both Shaman.

Combat used ordinary graphical commands and enabled authoritative offers; Python resolved actions and outcomes. RNG remained unseeded, with no fixture state or balance hooks. The action selector used Heal when authoritatively available at or below half HP; otherwise it chose Super when offered, then an enabled mana move when available, then the first enabled enemy-targeted move or Defend. No gameplay rules or contracts changed.

All four profiles won. Each produced unique resolved-result event IDs, Shaman and Drifter action playback, a Shaman defeat clip and the Drifter victory clip. No browser page errors or failed network requests were recorded.

| Starting Drifter | Viewport | Player turns | Result events | Ritual Rest save SHA-256 |
| --- | --- | ---: | ---: | --- |
| Ser Branoc | Desktop 1440×900 | 21 | 58 | `0f376969bbb4920cb8dcbf59fb67a7db1da883046db2d106b8ef1db8ac922d36` |
| Azhvielle | Desktop 1440×900 | 16 | 42 | `808297429870d215c4b4a835a5f1528df1e3c2f9ab1653864b8b8f3aed027e6b` |
| Zhaivra Kelyth | Desktop 1440×900 | 13 | 34 | `89398c52f79cd833e8793169ae41f3667f8b422105ee340645a12aa489f212b7` |
| Joruun Veyr | Landscape mobile emulation 844×390 | 7 | 21 | `624059d60057075792321385bfc8b5f2fe156d5c89fa349ac5065b05a73210ad` |

## Ritual Clearing Rest boundary

After each victory, the route advanced to `surface_rest_after_shaman_pair`. The Ritual Clearing Rest scene (`ritual-rest`) was visible, and an enabled `Rest` action was present. The test did not activate it. No Elite Patrol encounter was entered. Each profile was saved through the shared Options → Save flow; its local sequence advanced from Gate 6 and its envelope records `surface_rest_after_shaman_pair`.

On Joruun's 844×390 touch-enabled mobile emulation, the Rest action existed and was enabled but fell below the initial viewport, requiring scrolling. This was the previously recorded nonblocking [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47); its historical screenshot is preserved. Issue #47 was later closed after the correction passed focused 844×390 checks at all three Rest stops. All combat inputs in this staged run were issued through Playwright mouse clicks, not physical touch hardware.

## Evidence and limits

Chrome for Testing headless shell `153.0.8010.12` ran on Windows. The built site contained 394 runtime files and Pyodide `314.0.7`. Three profiles used 1440×900 desktop; Joruun used the 844×390 landscape mobile emulation.

Evidence is stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-07-shaman-pair-20261215\evidence\`

The aggregate `gate7-summary.json` SHA-256 is `b09c97a1e93ab834ca407896f6f1612caf8d28cf5ab5e920f97241cdb6bb706c`. Each profile directory contains `qualification.json`, `save-envelope.json`, `continue-storage.json`, action/result/clip records and captures of Shaman Pair arrival/opening/first turn, Ritual Clearing Rest arrival and the saved boundary.

The owner's December 15 scope amendment counts the four genuine staged saves as campaign-continuity evidence. These profiles later reached first Hub; the required representative uninterrupted graphical journey also completed on the final candidate. See the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Physical mobile/controller hardware, comprehensive browser/GPU memory work (#40), expanded browser compatibility and per-gate engine requalification remain outside frozen V1.0 and are not release blockers.

**Stop point:** Saved at `surface_rest_after_shaman_pair`. Do not activate Rest or enter Elite Patrol until the next separately authorized checkpoint.
