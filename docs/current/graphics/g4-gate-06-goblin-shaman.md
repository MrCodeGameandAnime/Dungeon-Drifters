# G4 final qualification · Gate 6: Goblin Shaman

**Disposition:** Gate 6 passed and was accepted by the supervisor on December 15, 2026. All four authentic campaigns stopped at the Shaman Pair arrival boundary; no Shaman Pair battle was entered during that gate.

**Tested gameplay source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The graphics documentation head before this evidence-only update was `127c2966f269a47cb41fa084bed76bdd93f655f0`. No production source changed for this gate.

**Hosted exact-source qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact tested gameplay source. Per-gate engine requalification remains outside frozen V1.0.

## Goblin Shaman battle

Each browser context resumed its own genuine Gate 5 save at `surface_shaman_solo`. The imported profile bytes matched the saved Gate 5 fingerprint. The Woodland Road/Ritual Clearing view showed the Goblin Shaman scene and the normal `Enter Battle` action. Each battle exposed route `surface`, encounter/node `surface_shaman_solo`, the matching Drifter and one uniquely identified `goblin_shaman`. The ritual-clearing scene included a visible layer for each combatant.

Combat used ordinary graphical commands and currently enabled authoritative offers; Python resolved all actions and outcomes. No battle state, resource value, inventory, result, or RNG state was injected. Randomness was unseeded. The normal selector used Super when available, Heal only when offered and at/below half HP, otherwise an enabled enemy-targeted move or Defend. For Azhvielle, an enabled mana-cost move was preferred when available. These were ordinary action selections, not new rules.

All four profiles won. Each produced unique resolved-result event IDs, observed Drifter and Shaman action playback, the Shaman defeat clip and the Drifter victory clip. No browser page errors or failed network requests were recorded.

| Starting Drifter | Viewport | Player turns | Result events | Shaman Pair save SHA-256 |
| --- | --- | ---: | ---: | --- |
| Ser Branoc | Desktop 1440×900 | 6 | 15 | `4b600c8da67801348bd103e62e48bfbf831baf449f8dba075c1918374f1ea9dcdd` |
| Azhvielle | Desktop 1440×900 | 4 | 11 | `aa32332b430822b8cb4039535d49397bec32aeb9bb4f3574fcb21bce55b8ef1b` |
| Zhaivra Kelyth | Desktop 1440×900 | 7 | 16 | `daf6a19f2dc03ae3cb92595fa68cb666fcedfbde79e1ad6d20374a11496c6bec` |
| Joruun Veyr | Landscape mobile emulation 844×390 | 5 | 12 | `14a6e50394ac47292e8c4ceb4775d7a1c6dbf34af4476a3455d15bec5f31d80f` |

## Shaman Pair boundary

After each victory, the route advanced to `surface_shaman_pair`. The visible location was Shaman Pair with the Ritual Clearing scene and an enabled `Enter Battle` control. The test deliberately did not activate it. Each profile was saved through the shared Options → Save flow; the local sequence advanced from the Gate 5 save, and the resulting envelope records `surface_shaman_pair`.

## Evidence and limits

The local browser was Chrome for Testing headless shell `153.0.8010.12` on Windows. The built site contained 394 runtime files and Pyodide `314.0.7`. Three profiles used 1440×900 desktop; Joruun used an 844×390 landscape mobile emulation with touch enabled. Combat actions were issued through Playwright mouse clicks.

Evidence is stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-06-goblin-shaman-20261215\evidence\`

The aggregate `gate6-summary.json` SHA-256 is `cbeb91d368033c9a193ac8dee8b4b8242603afa5a074f7bc66b49e4685b5dff3`. Each profile directory contains `qualification.json`, `save-envelope.json`, `continue-storage.json`, action/result/clip records and captures of Shaman arrival, opening, first turn, victory at Shaman Pair, and the saved boundary.

Under the owner's December 15 scope amendment, the four staged campaigns count as continuity evidence. They later reached first Hub, followed by one representative uninterrupted graphical journey on the final candidate; see the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). The mobile Rest visibility issue #47 was later resolved and closed after focused 844×390 checks at all three Rest stops. Physical mobile/controller hardware, comprehensive browser/GPU memory investigation (#40), expanded browser compatibility and per-gate engine requalification remain outside frozen V1.0 and are not release blockers.

**Stop point:** Saved at `surface_shaman_pair`. Do not enter Shaman Pair until the next separately authorized checkpoint.
