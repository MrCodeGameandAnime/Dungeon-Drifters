# G4 final qualification · Gate 1: Goblin Ambush

**Disposition:** Supervisor review accepted under the owner's gate protocol on December 15, 2026. Owner closeout remains pending the authorized Approach checkpoints and review.

**Exact tested graphics revision:** `2586a33d3fce43ead7523dcc33a3128bb959da47` (`graphics`, clean and equal to `origin/graphics` before the documentation change).

**Qualified baseline:** Hosted workflow [49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed on that exact SHA. Its Tests, Graphics and Profile Service (PostgreSQL) jobs all succeeded.

**Local browser build:** `root/tools/build_browser_site.py` completed from the exact worktree revision, producing 394 browser runtime files with Pyodide `314.0.7`. The build output was isolated under the system temporary directory.

## Gate evidence

The primary run used Chrome for Testing headless shell `153.0.8010.12` on a Windows host. Branoc, Azhvielle and Zhaivra used 1440×900 desktop viewports. Joruun used 844×390 landscape touch emulation. These emulated results do not qualify physical mobile hardware.

Each Drifter started in an independent clean browser context with no saved profile. Startup, the animated Hub Portal selection screen, all four loaded Drifter choices, the Options popup and its focus restoration passed. Drifter selection proceeded into the prepared graphical overworld. A rendered-frame probe observed only `graphics` while the overworld was visible; it did not observe a Classic frame.

Each profile entered the authoritative `surface` route node and encounter `surface_goblin_solo`, displayed the Woodland Road scene and the correct Drifter/Goblin pair, and won Goblin Ambush through ordinary HTML controls using the live engine offers. Python randomness was left unseeded. No browser route patch, mocked battle state, injected stats, health reduction or balance alteration was used. The automated player chose the first enabled non-Super enemy-targeted move and allowed the engine to resolve each action.

| Starting Drifter | Viewport and selection input | Result | Player turns | Result events observed |
| --- | --- | --- | ---: | ---: |
| Ser Branoc | Desktop 1440×900; keyboard selection | Won Goblin Ambush | 6 | 15 |
| Azhvielle | Desktop 1440×900; mouse selection | Won Goblin Ambush | 10 | 22 |
| Zhaivra Kelyth | Desktop 1440×900; mouse selection | Won Goblin Ambush | 5 | 12 |
| Joruun Veyr | Touch emulation 844×390; touch selection | Won Goblin Ambush | 5 | 13 |

Every battle emitted unique presentation event IDs and displayed authored movement, attack, reaction, defeat and victory clips. No page errors or non-aborted failed requests were recorded. The current Approach configuration reported Momentum disabled and the HUD did not display a Momentum widget.

## Progression and persistence

All four profiles reached the authoritative next location, Goblin Pair. The parchment map showed Goblin Ambush and Goblin Pair, with Goblin Pair current. The `Enter Battle` control was visible after the map closed; it was not activated.

Each profile was saved through Options → Save after the victory, then loaded through the normal Continue flow in a fresh browser context. The restored map again showed Goblin Pair as current and the next battle ready. These are real game saves, not synthetic checkpoint fixtures. The complete local envelopes and Playwright storage states are retained with the evidence.

| Profile | Saved envelope SHA-256 |
| --- | --- |
| Ser Branoc | `aae27521ab6bed8fd1ff1cced47190cdffb1d2609968790f0012d7aa2d72422a` |
| Azhvielle | `143ba38b410dc6f2d9ff3884d9eb4a7198eff763e2a49631b23899568d0b4ae6` |
| Zhaivra Kelyth | `342051f1bc047570494f479977a4393fa3c2db64a70a63c4713bb5283566e6f3` |
| Joruun Veyr | `74e0a4cd8f2064cb63ef9681d9c14c3c097480e96296a92c082087bd6a348292` |

The focused existing `root/tests_graphics/presentation_startup.mjs` also passed against this build: desktop and 667×375 mobile selection/restart for all four Drifters, Continue, Load, Classic handoff checks and intentional Classic access.

## Evidence location

Screenshots, per-profile decision logs, saved envelopes, fresh-context Continue captures and Playwright diagnostics are stored outside Git at:

`C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\gate-01-goblin-ambush-20261215\qualified-evidence\`

The machine-readable summary is `gate1-summary.json` (SHA-256 `225d48f1fbbb7bb8aafca5fe3c8346168e8e7791abe983de989e86abbb5243fc`). Each Drifter subdirectory contains `startup.png`, `drifter-selection.png`, `graphical-overworld-ready.png`, `goblin-ambush-opening.png`, `goblin-ambush-victory-next-location.png`, `map-after-goblin-ambush.png`, `goblin-pair-savepoint.png`, `fresh-context-continue.png`, `qualification.json`, `save-envelope.json` and `continue-storage.json`. The focused startup regression evidence is in the sibling `startup-regression\` directory.

Two earlier runner calibration attempts are retained in the sibling `final-evidence\` folder but are not qualification evidence: their selectors assumed the old `Enter Encounter` label and the wrong command key for Attack. The observed product UI is `Enter Battle`; after correcting the runner, all four campaigns passed. No game defect was demonstrated and no issue was filed.

## Gate boundary and remaining work

This checkpoint ended at Goblin Pair; Goblin Pair was not started within Gate 1. Later authorized checkpoints cover the remaining Approach locations. The earlier accepted G4 report records desktop and emulated landscape input, windowed/fullscreen, controller emulation and integrated performance evidence; it is not repeated per gate.

The four campaigns continued through genuine player-generated saves in fresh browser contexts, rather than remaining in one live browser process across owner review. Their authentic continuation states are retained above. Under the owner's December 15 scope amendment, the four staged authentic campaigns count as valid end-to-end campaign-continuity evidence. After all four reached first Hub arrival, one representative uninterrupted graphical journey was completed on the final candidate to establish live-session behavior; a separate uninterrupted run for each Drifter was not required. See the [final G4 report](g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026).

Issue #38 has since closed; Gate 1 did not separately test a standalone Rest reload. Physical devices and controller hardware were not evaluated, and comprehensive memory investigation remains in #40. Per the owner's scope amendment, these are outside frozen V1.0 release qualification. Gate 1 itself did not establish end-to-end completion or owner closeout.

**Review note:** Gate 1 was closed under supervisor review before the separately authorized Gate 2 run. Later gates remain independently gated. Physical-device and controller hardware qualification, comprehensive browser/GPU memory investigation, expanded browser compatibility, and per-gate engine requalification are outside frozen V1.0 scope; they are not release blockers.
