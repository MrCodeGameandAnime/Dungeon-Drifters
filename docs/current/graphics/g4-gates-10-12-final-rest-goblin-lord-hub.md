# G4 final qualification · Gates 10–12: Final Approach Rest, Goblin Lord and first Hub

**Disposition:** Gates 10–12 were accepted by the supervisor on December 15, 2026. All four authentic profiles completed the Final Approach Rest, defeated Goblin Lord, reached Dungeon Entrance/first Hub, verified the map location, and saved at that endpoint. No later Hub or campaign activity was entered.

**Exact tested gameplay source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The documentation and remote branch advanced during the run to owner revision `ccda6562f387fe4f04378486877c4ad8c9055487`. This staged checkpoint did not use the new owner revision; its specific visual correction was separately checked during final closeout, as recorded in the [G4 qualification report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Issue [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47) is closed following that focused verification.

**Hosted exact-source qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) for the exact tested source `2586a33d3fce43ead7523dcc33a3128bb959da47`. This checkpoint did not rerun those workflows. Do not interpret that result as qualification of `ccda6562`.

## Final Approach Rest

Each profile resumed its genuine Gate 9 save at `surface_rest_before_goblin_lord`. The Final Approach Rest scene rendered with its normal Rest action and no battle action. Each profile selected Rest through the graphical interaction, received the authored full HP and Mana recovery, and advanced to Goblin Lord.

## Goblin Lord

Before the encounter, each Drifter had 18 unspent Growth Points. An initial authentic play attempt with those points unspent ended in three losses (Azhvielle, Zhaivra Kelyth and Joruun Veyr); Ser Branoc won. That run is retained as failed evidence and was not counted as qualification. The approved G4 build plan was then applied through the normal Character and Skills interface for all four profiles: spend the 18 points, unlock an active and passive advancement skill, and equip the available active skill in the ordinary loadout. No fixture stats or save edits were used. A separate exploratory attempt that failed to enter the Advancement tab is also preserved and not counted.

The final unseeded runs used normal graphical commands and authoritative offers. The existing test policy healed when offered below 65% HP, otherwise selected an enabled legal Super or mana action when available, prioritized the boss then Warrior and Goblin targets, and defended if no qualifying action was available. Python remained authoritative for eligibility and combat results.

All encounters used route/node/encounter `surface_goblin_lord` and scene `lord-battlefield`. Each rendered Goblin Lord, Goblin and Goblin Warrior as separate combatants with the Battle Standard. The runner observed unique resolved result-event IDs, all Drifter action/reaction and victory playback, and the three enemy defeat clips. No page errors or failed network requests occurred.

| Starting Drifter | Viewport | Player turns | Result events | First Hub save SHA-256 |
| --- | --- | ---: | ---: | --- |
| Ser Branoc | Desktop 1440×900 | 42 | 154 | `7e964863c3c29c6b90cdc5d7222dccc1b0b4d546146e51edbac0ac4b438d2579` |
| Azhvielle | Desktop 1440×900 | 26 | 91 | `cc91454b8264c3f81c210522b78d38243c613a147f6d0cdad34be05323680a2c` |
| Zhaivra Kelyth | Desktop 1440×900 | 27 | 96 | `127d70efa36ff370fd77081bf44e2fb37e123322a00af7aa70b967eecbf5b233` |
| Joruun Veyr | Landscape mobile emulation 844×390 | 25 | 83 | `677453fad2d68bee3c43153ec9d2396afe33bdaa5a3b03e433d093924dd7a5ce` |

The saves were created through normal Options → Save after first Hub arrival. The profile state records route completion, Dungeon Entrance reached, Hub phase, Goblin Lord in defeated encounters, and sequence increment from 7 to 8. No later Hub services or activities were used.

## Dungeon Entrance and first Hub

After each victory, the graphical route transitioned to scene `dungeon-entrance`; the interface showed the Hub badge, Floor 1 Hub and available Vendors. The map opened and closed normally and identified the current location as Dungeon Entrance. Each player saved at `surface_dungeon_entrance`, establishing a recoverable endpoint. The four staged genuine profiles provide campaign-continuity evidence through first Hub arrival. Under the owner's scope amendment, one representative uninterrupted graphical journey was subsequently completed to establish live-session behavior; four additional uninterrupted journeys were not required.

## Evidence, environment and limitations

The browser build was generated from the exact tested gameplay source and contained 394 runtime files with Pyodide `314.0.7`. Runs used Chrome for Testing headless shell `153.0.8010.12`. RNG was unmodified and unseeded. Three runs used desktop Chromium and one used landscape mobile emulation. No gameplay fixtures, seeds, engine changes or injected profile state were used.

Evidence is stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-10-12-final-rest-goblin-lord-hub-20261215\evidence\`

The aggregate `gate10-12-summary.json` SHA-256 is `356d17e10add5638c0f2e6503057596ac85fc963b6fd7feb8981e186fafcb488`. It records the four final passes. The evidence contains 36 screenshots (about 40.2 MiB), per-profile action/result/clip logs, browser state and imported/saved profile fingerprints. Failed exploratory attempts are preserved in sibling `attempt-01-unspent-evidence` and `attempt-02-hidden-advancement-evidence` directories and are not presented as successful qualification.

On the tested source, Joruun's Rest action was below the initial 844×390 viewport and Playwright scrolled to it to activate it. The owner subsequently published the viewport correction at `ccda6562f387fe4f04378486877c4ad8c9055487`; focused mobile checks later verified the Rest actions at all three stops and closed #47. Physical mobile and controller hardware, comprehensive browser/GPU memory measurement (#40), expanded browser compatibility and per-gate engine requalification remain outside frozen V1.0 scope and are not release blockers.

**Stop point:** All four profiles are saved at first Hub arrival. Do not enter subsequent Hub activities or campaign content under this checkpoint.
