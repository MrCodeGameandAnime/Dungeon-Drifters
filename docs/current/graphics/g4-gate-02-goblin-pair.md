# G4 final qualification · Gate 2: Goblin Pair

**Disposition:** Supervisor review accepted under the owner's gate protocol on December 15, 2026. Owner closeout remains pending the authorized Approach checkpoints and review.

**Supervisor protocol:** Gate 1 was supervisor-accepted under the owner's gate-by-gate review protocol before this separately authorized run. Supervisor acceptance is not the final owner release decision.

**Exact tested graphical source:** `2586a33d3fce43ead7523dcc33a3128bb959da47`. The current documentation head at test time was `5c84634fe025abf833e2becd9aeaca7489a1c96c`; the only changes since the tested source were Gate 1 documentation. The tested browser build therefore represents the gameplay source at the exact qualified baseline.

**Hosted baseline qualification:** [Workflow 49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact tested source SHA.

**Local browser:** Chrome for Testing headless shell `153.0.8010.12`, Windows host. The built site contains 394 runtime files and Pyodide `314.0.7`. Three profiles used 1440×900; Joruun used 844×390 landscape touch emulation. Physical mobile is not qualified by emulation.

## Authentic campaign continuation

Each browser context imported the exact local `continue-storage.json` created by Gate 1. Before Continue, the saved profile envelope SHA-256 matched the Gate 1 record, and its authoritative route node was `surface_goblin_pair`. Each ordinary Continue resumed at Goblin Pair. No profile data, battle stats, enemy health, randomness, or gameplay results were injected or altered.

## Goblin Pair qualification

Every profile entered route `surface`, node and encounter `surface_goblin_pair`. The live combat eligibility exposed the correct Drifter and two distinct Goblin combatant instance IDs. The graphical scene remained `woodland-road`, and each combatant had its own rendered actor layer. Momentum was disabled in the authoritative state and no Momentum widget appeared.

The browser left Python randomness unseeded. Combat used normal commands and live engine offers. The automated strategy selected an enabled Super offer when one was available, otherwise the first enabled non-Super enemy-targeted move offer; it used Heal only when authoritatively enabled at or below half HP, and otherwise Defended. Targets and actions came from current authoritative offers, and the engine resolved all actions and rewards.

| Starting Drifter | Viewport | Outcome | Player turns | Result events observed |
| --- | --- | --- | ---: | ---: |
| Ser Branoc | Desktop 1440×900 | Won Goblin Pair | 11 | 28 |
| Azhvielle | Desktop 1440×900 | Won Goblin Pair | 18 | 47 |
| Zhaivra Kelyth | Desktop 1440×900 | Won Goblin Pair | 10 | 26 |
| Joruun Veyr | Landscape touch emulation 844×390 | Won Goblin Pair | 10 | 29 |

All four battles emitted distinct presentation event IDs and captured authored approaches/returns, Goblin attacks, reactions, ability/effect playback, Goblin defeat and Drifter victory. No page errors or non-aborted request failures were recorded. Azhvielle's live battle took 18 player turns; she won without any state adjustment.

After each victory, the route advanced to Goblin Warrior. The parchment map showed Goblin Ambush, Goblin Pair and Goblin Warrior, with Goblin Warrior current. The normal `Enter Battle` control was present but was not activated.

## Checkpoint saves for later gates

Each profile was saved through Options → Save at Goblin Warrior. Local profile sequence advanced from 1 to 2, and the resulting real browser storage states and envelopes are retained for the next separately authorized checkpoint.

| Profile | Gate 1 source save SHA-256 | Gate 2 checkpoint save SHA-256 |
| --- | --- | --- |
| Ser Branoc | `aae27521ab6bed8fd1ff1cced47190cdffb1d2609968790f0012d7aa2d72422a` | `220723e262e64cb7815c62bfa4c45dbe83a5f99673c208386d98ab143f2f79de` |
| Azhvielle | `143ba38b410dc6f2d9ff3884d9eb4a7198eff763e2a49631b23899568d0b4ae6` | `ef8ebd8a2434ed79ea2f90178268df70d11e0f77318014dec5e54e0d5e135ae0` |
| Zhaivra Kelyth | `342051f1bc047570494f479977a4393fa3c2db64a70a63c4713bb5283566e6f3` | `2e5384a9b7604b2fc59be50c5df78888083edf1215dee97474ef4ea6080f914c` |
| Joruun Veyr | `74e0a4cd8f2064cb63ef9681d9c14c3c097480e96296a92c082087bd6a348292` | `b18b2b3a61fdf29fe2b681f4a9b59a000265eddcd6297f5673eac07d094f9cff` |

## Evidence and limits

The screenshots, battle event/clip records, actions and new checkpoint saves are stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-02-goblin-pair-20261215\evidence\`

The machine-readable aggregate is `gate2-summary.json` (SHA-256 `e15762442e86f808f13646debf3eeeb599b5bf69fb4d60c786a271ecd7420590`). Each profile directory contains restored-overworld, battle-opening, first-turn, victory/next-location, map and Goblin Warrior save captures, plus `qualification.json`, `save-envelope.json` and `continue-storage.json`.

This checkpoint resumed from Gate 1's genuine player-generated saves in fresh browser contexts rather than one live process spanning both gates. Under the owner's December 15 scope amendment, the four staged authentic campaigns count as end-to-end campaign-continuity evidence. These profiles later reached first Hub, followed by one representative uninterrupted graphical journey on the final candidate; see the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Startup, Options, Classic, browser compatibility, controller input, fullscreen and integrated performance evidence is reused from accepted earlier qualification where applicable; it was not repeated here. Physical mobile/controller hardware, comprehensive browser/GPU memory investigation (#40), expanded browser compatibility, and per-gate engine requalification are outside frozen V1.0 scope.

No graphical defect or missing artwork was demonstrated in Goblin Pair, so no issue was filed. Goblin Warrior was not started during this checkpoint; it was entered only after Gate 2 supervisor acceptance and separate authorization. Final owner closeout follows completion and review of the authorized Approach sequence.

**Stop point:** Goblin Warrior is the next location. Do not enter it until supervisor review and explicit authorization.
