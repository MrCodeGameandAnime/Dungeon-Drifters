# G4 Dungeon Approach qualification

**Disposition** Passed and accepted on December 12, 2026 at `a6d02bd5d8afa2a74ce5f123bd70e65e065145ed` on `graphics`. [Qualification CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48973800058)

**Original runtime candidate** `f98ae5e48e8035095c670a1abe2eb1a835abc934` on `graphics`

**Engine baseline** `4bb3a4c924990ff54bd55935b00392981d82081a`

**Scope** Browser startup through first Hub arrival.

## Owner scope amendment · December 15, 2026

This earlier accepted report remains the source for its recorded G4 measurements and deterministic qualification evidence. For the staged V1.0 journey, the four authentic profiles continued through genuine player-generated saves count as end-to-end campaign-continuity evidence. After all four arrived at the first Hub, one representative uninterrupted graphical journey was completed to establish live-session behavior; four additional continuous journeys were not required. Its result is recorded below.

Physical mobile/controller hardware, comprehensive browser/GPU memory investigation ([#40](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/40)), expanded browser compatibility and per-gate engine requalification are outside frozen V1.0 scope and are not release blockers. The source report's measurement gaps below are retained as historical limits, not open release requirements.

## Integrated journeys

All four starting Drifters completed all eight canonical battles, all three Rest interactions and first Hub arrival. The browser played the B2.3G seed `20261201` through ordinary controls, including skill purchases, equipped moves, growth, contextual targets, healing, Super where offered, and Zhaivra’s Poison Infusion. The test set the standard random streams to the recorded seed. The replay used authored enemy health, costs, initiative, rosters, legal actions and rewards. At each player turn, the test compared browser eligibility and resource projections to the corresponding reference values.

| Starting Drifter | Battles won | Player decisions | Rest stops | First Hub |
| --- | ---: | ---: | ---: | --- |
| Ser Branoc | 8 | 131 | 3 | Passed |
| Azhvielle | 8 | 91 | 3 | Passed |
| Zhaivra Kelyth | 8 | 109 | 3 | Passed |
| Joruun Veyr | 8 | 74 | 3 | Passed |

The journey sampled normal motion at the opening and closing actions of each battle and used the browser’s reduced-motion preference for intervening turns. It verified rendered clips, unique presentation event IDs within each encounter, scene teardown, and Dungeon Entrance composition on the live Hub transition. The checkpoint test saved at Woodland Rest, opened the profile in a fresh browser context, and recovered to the next encounter. Final Rest saves also completed. Issue #38, which tracked canonical location identity for standalone Approach presentation, has since closed.

## Input and performance with Python active

The desktop sample used Windows Edge at 1440×900. The mobile checks used touch emulation at 844×390 and 667×375 on the same host. Mouse and keyboard input passed. A simulated standard controller passed D-pad, A and B, including backward focus recovery. The 667×375 boss sample reached the abilities panel and executed a move by touch. At that size the lower controls can require scrolling, initiative text truncates, and the enemy silhouettes remain dense.

Each opening profile ran in a fresh context with a cold HTTP cache. Cold startup includes the runtime CDN, game archive, boot and browser shell. Encounter readiness includes scene loading and any automatic opening playback. The input sample measures the next animation-frame callback and resolved feedback from click or tap. The narrow boss sample used the earned Anvil-Line Thrust, which used generic result feedback because its dedicated animation mapping is deferred.

| Sample | Startup to ready | Enter to commands | Input to next frame | Action frame interval p95 | Opening art transferred | Total process private bytes at commands / first action |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Desktop Woodland Road, median of 3 | 9.85 s | 4.24 s | 7.3 ms | 17.2 ms | 16.97 MiB | 669 / 800 MiB |
| Emulated 844×390 Woodland Road, median of 3 | 10.11 s | 4.63 s | 12.1 ms | 16.8 ms | 17.31 MiB | 606 / 774 MiB |
| Emulated 667×375 Goblin Lord, one run | 7.21 s | 11.75 s | 7.4 ms | 16.8 ms | 40.25 MiB | 951 / 1,073 MiB |

Approximately 9.9 MiB transferred during cold startup in each profile. Median input-to-impact feedback for Crestgrave Reaping was 1.80 s on desktop and 1.76 s at 844×390, including authored motion. The longest sampled action-frame interval was 116.7 ms. Intervals above 33 ms accounted for 9/1,155 desktop opening-action frames, 9/1,120 emulated opening-action frames and 6/501 narrow boss-action frames.

The asset manifest gives an RGBA decode estimate of 49.60 MiB for the seven Woodland Road opening images and 51.34 MiB for the seven Goblin Lord opening images using Joruun. Those figures describe one decoded copy of each base image. The measured Windows process data includes the runtime, renderer and browser services. GPU-process private bytes are host allocations. The immediate switch to Classic detached the battlefield DOM, while the process samples still showed retained allocations. Sustained reuse, hardware VRAM residency, physical mobile and physical controller behavior were not qualified. Under the owner's scope amendment above, physical hardware and comprehensive memory investigations are outside V1.0; issue #40 remains nonblocking follow-up. Treat measurements as development evidence at the stated cache, viewport and host conditions.

## Regressions and follow-up

- The owner accepted the combat movement correction at 3668f95 and the animation-sheet transition correction at a6d02bd5d8afa2a74ce5f123bd70e65e065145ed. Combat movement clipping ([#37](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/37)) and animation-sheet blinking ([#41](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/41)) are closed. Graphics, Tests and Profile Service (PostgreSQL) passed on the accepted revision. Hosted Graphics captured 190 frames with zero missing actor samples. [Qualification CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48973800058)

- The original runtime candidate passed Graphics, Tests and Profile Service (PostgreSQL), including the Classic browser smoke. A fresh targeted terminal, route, persistence and bridge run passed 249 tests. [Candidate Actions run](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48735477464)
- [#35](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/35) tracks opening results when the battle settles automatically.
- [#39](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/39) records the browser shell staying on Loading after a required renderer download fails. [#40](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/40) records cold boss entry transfer and browser allocations for target-device follow-up.
- Full campaign expansion, physical platform release qualification and commercial release require separate scope.

## Final V1.0 journey closeout · December 15, 2026

**Disposition:** The in-scope graphical Dungeon Approach qualification is complete and is presented for supervisory review. The owner’s final acceptance remains pending. No production code was changed for this closeout.

**Production candidate:** `ccda6562f387fe4f04378486877c4ad8c9055487` on `graphics`. The current branch candidate when this report was prepared is `dc54977196065a7f678410971980e1813c181ec9`; its changes after `ccda6562` are documentation only. The three graphical source files in the built browser site exactly match the candidate source SHA-256 values. The code diff from the accepted G4 baseline `2586a33d3fce43ead7523dcc33a3128bb959da47` is limited to `root/web/play/js/pyd4.js`, `root/web/play/js/pyd4_overworld_renderer.js` and `root/web/play/woodland/projection.mjs`. Hosted workflow [49611914852](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49611914852) completed successfully on the exact `ccda6562` SHA: Tests, Graphics and Profile Service (PostgreSQL) all passed, including existing Classic browser coverage.

### Campaign continuity

The four staged authentic profiles completed all eight Dungeon Approach battles, three Rest stops and first Hub arrival using genuine gameplay and real saves. Their individual checkpoint reports preserve the encounter evidence and tested source `2586a33d3fce43ead7523dcc33a3128bb959da47`. The owner’s amendment accepts these staged profile journeys as campaign-continuity evidence.

One additional representative journey used fresh unseeded gameplay with Ser Branoc in Chrome for Testing headless shell at 1440×900. It began with New Game and Drifter selection and reached first Hub through the normal route with all eight battles and all three Rest stops, in the same browser document (`mainDocumentNavigations: 1`, no import or reload). No fixture stats or injected campaign state were used. At Final Approach Rest, the 18-GP Goblin Lord loadout was established through the ordinary Character, Advancement, Skills and Loadout interfaces: Constitution +7, Strength +6, `branoc_a01` and `branoc_p01` unlocked, and the available authored moves equipped. The game then resolved the Goblin Lord battle through ordinary controls and displayed its defeat, rewards, level-up and Dungeon Entrance route message.

The desktop run verified the Rest, Continue Without Rest and Save controls at Woodland Rest, Ritual Clearing Rest and Final Approach Rest as visible, enabled and center-hit-testable at 1440×900 without page scrolling. A separate focused run on the same production candidate verified all three controls at 844×390 landscape touch emulation. The checks are recorded in the [#47 closure comment](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47#issuecomment-7748721176); the issue is closed. These are emulated-device checks, not physical handset testing.

The journey reached the first Hub with screen badge `HUB` and location `Floor 1 Hub`. The visible scene was the stone Dungeon Entrance, as shown in `first-hub.png` (SHA-256 `60c3433baad439c7f44a2de6e804bd725530be727d964ee1d94b9ca1abbd2398`). The canonical route catalog maps both the Goblin Lord result and `surface_dungeon_entrance` to scene `dungeon-entrance` ([catalog](../../../root/web/play/woodland/catalog.json)); the live route renderer uses that mapping ([projection](../../../root/web/play/woodland/projection.mjs), [browser entry](../../../root/web/play/js/pyd4.js)).

The preserved closeout JSON still contains `endScene: "hub-portal"`. That value is a probe error, not the visible route scene: its unqualified first-match `[data-scene]` lookup selected the hidden `#selection-portal` viewport, which is earlier in the document than `#route-panel` and retains its `hub-portal` dataset after being hidden. Selection backdrop creation and the persistent dataset are visible in [`index.html`](../../../root/web/play/index.html), [`pyd4.js`](../../../root/web/play/js/pyd4.js) and [`scene.mjs`](../../../root/web/play/woodland/scene.mjs). The screenshot and canonical route mapping establish the visible Dungeon Entrance. The hashed JSON and its original SHA-256 are preserved unchanged; the correction is recorded here.

The normal Options → Save action displayed “Game saved.” and advanced the local save sequence from 4 to 5. The saved profile recorded route node `surface_dungeon_entrance`, `dungeon_entrance_reached: true`, `route_complete: true`, and party phase `hub`; its payload fingerprint was `e8a6723afcd9d02701b0bef98877e6706cc4d57e0c42e77b03f322fdb46f9ffe`. No subsequent Hub activity was entered.

The representative run’s seven first encounter logs recorded 10/15/11/26/9/15/30 player turns and 20/37/22/65/18/37/82 resolved presentation events, respectively. The Goblin Lord produced 46 ordered result batches and 161 resolved presentation events with unique event IDs. The captured Goblin Lord presentation includes the authored Lord, Goblin and Goblin Warrior, Battle Standard, Branoc attack/reaction, Super and victory playback. Screenshots cover startup, overworld readiness, every encounter opening, each Rest, Lord loadout, Super use, Hub map and the saved endpoint.

### Qualification evidence and limits

The evidence directory is `C:\Users\User\Documents\Dev\Python\.Dungeon Drifters\G4 Approach\final-uninterrupted-20261215\evidence\uninterrupted-journey-desktop-final-02\`. Its closeout record is `final-journey-closeout.json`, SHA-256 `76415d17829c59d04a7d7ececa07cfa6b61ae791845b116d53451c2761be3a60`. It indexes 19 captured screenshots by file name, length and SHA-256, and records the exact candidate, CI run, battle events, Rest observations, save state and remaining limits. Its `endScene` identifier is the probe error described above. The earlier `failure.json` preserves the test-harness stop before the final encounter: its helper incorrectly treated an HTML `<summary>` as a button with a `disabled` property. The normal progression UI was then used inside the same open browser context. After the final battle, a separate runner assertion expected the location label “Dungeon Entrance”; the game showed “Floor 1 Hub” over the visible Dungeon Entrance artwork. The map, save and exit from Options were verified in that same context. These are harness selector/assertion mismatches, not observed game failures; the BrowserRuntime session was not restarted.

The completed scope has no demonstrated release blocker. Issue [#49](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/49) remains open and nonblocking: ordinary touch scrolling within the combat panel exposes the enabled Super and permits its successful resolution without scrolling the page or moving the scene. Existing issues #35, #36, #39 and #40 remain in the graphical backlog; #40’s comprehensive browser/GPU memory work is outside frozen V1.0. Physical mobile and controller hardware, extensive browser compatibility, a comprehensive GPU/process-memory investigation, later campaign floors and commercial release are outside this qualification. Preserve the original measured frame cadence and resource observations above as development evidence, not final physical-device budgets.

**Review boundary:** This records supervisory qualification evidence for owner review. It does not authorize G2 or later campaign implementation, merge to `dungeon`, release sealing or commercial deployment.
