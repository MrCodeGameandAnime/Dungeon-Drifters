# G4 final qualification · Gates 8–9: Ritual Clearing Rest and Elite Patrol

**Disposition:** Gates 8 and 9 passed the graphical checkpoint runner and were accepted by the supervisor on December 15, 2026. All four authentic campaigns completed the Ritual Clearing Rest, won Elite Patrol, and saved at Final Approach Rest. They did not activate the Final Approach Rest or enter Goblin Lord.

**Tested gameplay source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The graphics branch and documentation head before this evidence-only update were `053494bc8d89d7efeea309e6e0db07c7a05b963b`. No production source changed for these checkpoints.

**Hosted exact-source qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact tested gameplay source. Per-gate engine requalification remains outside frozen V1.0.

## Ritual Clearing Rest

Each fresh browser context resumed the corresponding genuine Gate 7 save at `surface_rest_after_shaman_pair`; the imported profile bytes matched the saved fingerprint. The Ritual Clearing Rest scene (`ritual-rest`) rendered with an enabled `Rest` action. Selecting it opened the normal Rest choice, including `Continue Without Rest`; selecting `Rest` again produced the authoritative message, “You rest at Ritual Clearing Rest. HP and Mana are fully restored. The route continues toward Elite Patrol.” The route advanced to Elite Patrol without selecting the alternate action.

## Elite Patrol

The overworld rendered the Final Approach scene and its normal `Enter Battle` action. Each encounter exposed route `surface`, node/encounter `surface_elite_patrol`, the matching Drifter and two distinct enemies, `goblin_elite` and `goblin`. Each combatant had its own rendered scene layer. All four unseeded battles were resolved through normal graphical commands and enabled authoritative offers; Python remained responsible for eligibility and outcomes. No fixture state, seed, balance hook or gameplay contract change was used.

Each battle produced unique resolved-result event IDs and observed non-idle Drifter and Goblin Elite animation clips, the Elite defeat clip and the Drifter victory clip. No JavaScript page errors or failed network requests were recorded.

| Starting Drifter | Viewport | Player turns | Result events | Final Rest save SHA-256 |
| --- | --- | ---: | ---: | --- |
| Ser Branoc | Desktop 1440×900 | 26 | 71 | `432b3e05c4d6c2e5e3278dcda82b19731cb3e21378c0a7cd12852481ff2773b6` |
| Azhvielle | Desktop 1440×900 | 15 | 39 | `5beda9fbf9514bf372c85e995b3f1e0bf7c19291579a62d4507fad1e06c45258` |
| Zhaivra Kelyth | Desktop 1440×900 | 13 | 38 | `03fbc17454669b84b790c728666df398e9cef6b201554d587266363d33497a18` |
| Joruun Veyr | Landscape mobile emulation 844×390 | 12 | 35 | `b31260a0ea31256a3b27d978a79cf15544e809ac5b8da5ee3fb4cbf5527fed10` |

## Final Approach Rest boundary

After each victory, the route reached `surface_rest_before_goblin_lord` and rendered the `final-rest` scene. The `Rest` action was enabled and no `Enter Battle` action was present. Each profile was saved through the shared Options → Save flow; the local save sequence advanced once from Gate 7. No Final Approach Rest recovery was activated and no Goblin Lord encounter was entered.

In Joruun's 844×390 touch-enabled mobile emulation, the Ritual Rest action fell below the initial viewport. Playwright's button click scrolled it into view. This reproduced the mobile Rest visibility issue [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47) on tested source `2586a33d3fce43ead7523dcc33a3128bb959da47`; physical touch qualification was not performed in this staged run. The owner subsequently published the correction at `ccda6562f387fe4f04378486877c4ad8c9055487`. Focused checks later verified all three Rest stops at 844×390 and the owner closed #47; see the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Combat controls were operated with Playwright mouse input.

## Evidence and limits

Chrome for Testing headless shell `153.0.8010.12` ran against the existing browser build containing 394 runtime files and Pyodide `314.0.7`. Three profiles used 1440×900 desktop; Joruun used 844×390 landscape mobile emulation. RNG was unmodified and unseeded.

Evidence is stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-08-09-ritual-rest-elite-patrol-20261215\evidence\`

The aggregate `gate8-9-summary.json` SHA-256 is `578dcc151fa48b914e01e212beaa36a4a2896abc572882b3b5e390ee3ea0b1e3`. It records all four pass results. Each profile directory contains the source-save fingerprints, qualification record and action/result/clip logs, saved profile envelope, browser storage state, and captures of the Rest arrival and choice, Elite Patrol overworld/opening/first turn, and Final Approach Rest save boundary. The evidence directory contains 28 screenshots (about 32.6 MiB); the images and detailed per-action logs remain outside the repository.

The owner's December 15 scope amendment counts the four genuine staged profiles as campaign-continuity evidence. These profiles later reached first Hub, followed by the representative uninterrupted graphical journey on the final candidate. See the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Physical mobile/controller hardware, comprehensive browser/GPU memory work (#40), expanded browser compatibility and per-gate engine requalification remain outside frozen V1.0 and are not release blockers.

**Stop point:** All four profiles are saved at `surface_rest_before_goblin_lord`. Do not activate Final Approach Rest or enter Goblin Lord until the next separately authorized checkpoint.
