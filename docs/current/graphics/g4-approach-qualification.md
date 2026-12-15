# G4 Dungeon Approach qualification

**Disposition** Passed and accepted on December 12, 2026 at `a6d02bd5d8afa2a74ce5f123bd70e65e065145ed` on `graphics`. [Qualification CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48973800058)

**Original runtime candidate** `f98ae5e48e8035095c670a1abe2eb1a835abc934` on `graphics`

**Engine baseline** `4bb3a4c924990ff54bd55935b00392981d82081a`

**Scope** Browser startup through first Hub arrival.

## Owner scope amendment · December 15, 2026

This earlier accepted report remains the source for its recorded G4 measurements and deterministic qualification evidence. For the current staged V1.0 journey, the four authentic profiles continued through genuine player-generated saves count as end-to-end campaign-continuity evidence. After all four arrive at the first Hub, one representative uninterrupted graphical journey is required to establish live-session behavior; four additional continuous journeys are not required.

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
