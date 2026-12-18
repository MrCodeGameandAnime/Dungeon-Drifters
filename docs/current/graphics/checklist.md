# Dungeon Drifters graphical production checklist

**G4 passed and accepted · Dungeon Approach · December 12, 2026**

Use this alongside the [roadmap](development-roadmap.md), [G0 procedure](../../old/graphics/g0-readiness-audit.md), [G0 acceptance](../../old/graphics/g0-acceptance.md), the [renderer decision](../../old/graphics/g1-1-renderer-decision.md), the [G1.2 disposition](../../old/graphics/g1-2-composition-disposition.md), and the [G1 qualification report](../../old/graphics/g1-qualification.md). Each row tracks an outcome and the evidence needed to close it. `Completed` means a stated documentation or intake task has been delivered. `Verified` means direct evidence supports the stated observation at its recorded revision. `Outstanding` means work or evidence remains. `Blocked` names a dependency currently preventing the condition. `Owner decision` awaits explicit direction or acceptance. `Deferred` records an accepted dependency outside the current package. A stage's authorization applies to every row under that stage. Record SHA, source or run, result and reviewer when closing a row. Artwork delivered, offline playback, implementation and in-game qualification are distinct.

## Intake and workspace · R1, R6 / G0.1

| ID | Status | Condition and evidence |
| --- | --- | --- |
| ON-01 | Completed | Consolidate original onboarding, technical handoff, clarifications, supplied Woodland Road image, programmatic HUD decision and G0.0 directive. Record the independent review and required refinements in the three files placed under `docs/current/graphics/`. The approved planning documents were committed at `695609f45e09b1a741606581330a05186f5601c0`. |
| ON-02 | Verified | Supplied PNG shows staggered four-on-four spacing, three upper HUD areas and optional lower command clearance. Final component styling remains open. |
| ON-03 | Deferred | Recover original HTML prototypes, preview GIFs and remaining Sprite Pop/review artifacts when available. G0 acceptance permits the scoped G1.1 comparison. |
| ON-04 | Outstanding | Record accepted versus proposed timings with source provenance and identify absent owner revisions. |
| WS-01 | Verified | The independent G0.0 review's qualified SHA and evidence are recorded in R1. Pre-commit verification confirmed the subsequent B2.4A `dungeon` baseline at `13a183fd8c465ad3af3fc24de18ff6db7e30a3eb`, Tests `47407638079` PASS and rolling export `47407637736` PASS. |
| WS-02 | Completed | Owner accepted G0.0, confirmed `C:/Users/User/Documents/Dev/Python/DD-Graphics/`, and authorized the coordinated documentation commit, workspace setup and G0 execution after isolation. |
| WS-03 | Verified | Engine X published the documentation-only commit. G0 verified live refs, exact-SHA Tests and export, path and branch availability, and worktree state before setup. |
| WS-04 | Verified | The isolated `graphics` worktree was verified at qualified `695609f45e09b1a741606581330a05186f5601c0`. Local engine files were preserved. For future ordinary merges, record and merge the exact verified qualified SHA, then run applicable checks before push. |

## Source and contracts · R1, R5 / G0.2–G0.4

| ID | Status | Condition and evidence |
| --- | --- | --- |
| SRC-01 | Verified | Locate browser shell, decomposed renderer, boot/bridge, Python decoder, projection, profile adapter, presentation models and build/test entry points at the inspected revision. |
| SRC-02 | Verified | G0 findings trace startup, rendering, input, submission, refresh, completion, transitions, persistence and packaging. Runtime and consumer boundaries remain in place. |
| CT-01 | Verified | G0 verified legacy Super and Momentum. O2/O3 now expose complete intents, battle and actor IDs, initiative, typed resource/status state, separate Super activation and independent Momentum availability. Real graphical payload and display checks remain G2 work. |
| CT-02 | Verified | G0 captured 11 of 12 phases, denial, targeting, status sequences and disabled versus enabled-neutral Momentum. `healing_moves` coverage is deferred to integration. |
| CT-03 | Deferred | O3 publishes ordered result batches independent of the bounded display log. Qualify repeated archetypes, automatic results, refreshed state and terminal playback when bound to the graphical client. |
| CT-04 | Verified | The Woodland Road preview consumes the canonical identities from [#30](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/30), the authoritative Super channel from [#33](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/33), and the opening result batch from [#34](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/34). Coverage lives in `root/tests_graphics/`. |
| CT-05 | Owner decision | Coordinate evidenced shared contract changes with owner and engine chat. Record engine disposition, compatibility and authority before shared changes. |

## Environments, actors, animation and VFX · R2, R4 / G0.3, G1–G3

| ID | Status | Condition and evidence |
| --- | --- | --- |
| ENV-01 | Verified | Locate six Approach directories, placement records, environment inventory and handoff. Read-only source check confirms Woodland Road stack/Falling Leaves values and the current route. |
| ENV-02 | Verified | G0 registered the committed environments, placements, shared ambient sheets and route variants. Review evidence gaps remain deferred. Verified source availability and registration metadata precede rendered qualification in ENV-03. |
| ENV-03 | Verified | The [G3 Approach smoke](../../old/graphics/g3-approach-integration.md) covers canonical scene registration for all eight battles, three Rest backdrops and the live Dungeon Entrance/Hub transition. Owner artwork and physical-device review remain separate. |
| DR-01 | Verified | Locate committed timing documents for Ser Branoc, Azhvielle, Zhaivra Kelyth and Joruun Veyr. |
| DR-02 | Deferred | G0 registered starter source sheets and documented Branoc filename aliases. Advancement clip mappings and final timing remain deferred. Reviewed artwork and qualified playback remain distinct. |
| EN-01 | Verified | Locate timing documents for Goblin, Warrior, Shaman, Elite and Lord, and the independent Battle Standard. Source confirms Lord/Goblin/Warrior final roster. |
| EN-02 | Outstanding | The five Cavern Beasts source packages and recorded 13 attacks are available. Reconcile authored moves and props with asset mappings, anchors and playback at the appropriate scope. Exercise repeated archetypes and Lord prop-origin attacks. |
| FX-01 | Outstanding | Qualify idle, approach/return, attacks, VFX/audio impact, reactions, persistent effects, status removal, defeat holds, victory and interruption. Measure correct return anchors and refresh behavior. |
| FX-02 | Verified | G1.2 mock evidence covers one-on-one, one-on-two, two-on-two and staggered four-on-four with all actual Drifter identities, shared scale, grounded pivots, dynamic overlap and combat corridor clearance. The owner accepted G1.2. Dense enemy silhouette separation remains a refinement. |
| FX-03 | Owner decision | Approve playback revisions and any essential new static HUD asset before generation. Refer genuine art gaps to appropriate workspace. |

## HUD, packaging and platform delivery · R3, R5 / G0.5, G1–G4

| ID | Status | Condition and evidence |
| --- | --- | --- |
| UI-01 | Outstanding | Programmatic HUD and contextual controls support readable compact turn/party displays, current actor, authoritative upcoming order when available, HP/Mana/Super, shared Momentum and four-member capacity. |
| UI-02 | Verified · frozen V1.0 scope | The owner tested and accepted the target-first interaction in G1.3. G1.4 verified isolated states, scoped mock offers, input and focus. The [Woodland Road preview](../../old/graphics/g2-woodland-integration.md) consumes authoritative eligibility and submits complete target-first intents. G4 qualification passed on the candidate recorded in the [final G4 report](../../old/graphics/g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026). Physical-device qualification is outside frozen V1.0 scope. |
| UI-03 | Outstanding | Provide distinguishable statuses, resource changes, damage/healing, miss/critical and character-specific outcomes. Verify authored semantics and safe focus after state changes. |
| UI-04 | Owner decision | Positioned DOM scene layers and a programmatic semantic HTML/CSS HUD were selected at G1.1. Typography, sizing, visual treatment, responsive rules and any essential static artwork exception remain owner decisions. |
| PKG-01 | Outstanding | Define asset manifest/dependencies, stable IDs and URLs, derivative policy, scene-scoped loading, early missing-file detection and runtime fallback. Verify built artifacts preserve canonical sources and omit production-unneeded review media. |
| PKG-02 | Verified · host sample; comprehensive follow-up deferred | G4 measured cold startup, scene transfer, animation cadence and browser/GPU process allocations with Python active. Comprehensive memory and target-device investigation remains a nonblocking follow-up in [#40](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/40); it is outside frozen V1.0 release qualification. |
| PLAT-01 | Verified · emulation scope | G4 exercised desktop mouse and keyboard, emulated landscape touch at 844×390 and 667×375, and simulated standard gamepad D-pad, A and B. The Rest visibility correction on production source `ccda6562f387fe4f04378486877c4ad8c9055487` passed focused 844×390 touch checks at all three Rest stops; the verification and closure are recorded in [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47). Physical mobile and controller hardware are outside frozen V1.0. |
| PLAT-02 | Owner decision | Approve device/browser matrix and measured acceptance budgets. Native PC, mobile packaging and eventual PS5 qualification require explicit scope and platform criteria. |

## Integrated gameplay, persistence and release · R2, R5, R6 / G2–G4

| ID | Status | Condition and evidence |
| --- | --- | --- |
| INT-01 | Outstanding | Prove real commands resolve in Python once, resolved outcomes drive playback once, ambiguous actor identities are handled by contract, and refresh or animation interruption does not resend gameplay commands. |
| INT-02 | Verified · frozen V1.0 scope | [G4](../../old/graphics/g4-approach-qualification.md) completed all eight battles, three Rest stops and first Hub arrival for each of four starting Drifters using genuine gameplay and saved profiles. One additional unseeded Branoc journey ran continuously from new game to first Hub in one browser document. Earlier seeded measurements remain labeled as such in the original report; the final continuity journey used unmodified RNG. The Woodland Road smoke retains defeat and retry coverage. |
| SAVE-01 | Verified | Gates 3–9 saved the four genuine profiles at the authored Rest and encounter checkpoints. Gate 10–12 completed Final Approach Rest, Goblin Lord, and saved through Options at first Hub arrival (`surface_dungeon_entrance`) for all four. The genuine profile sequence advances at each save; no fixture state was injected. #38 and the mistaken-reproduction issue #48 are closed. |
| REG-01 | Verified | Candidate `f98ae5e48e8035095c670a1abe2eb1a835abc934` passed Graphics, Tests, Classic browser smoke and a fresh 249-test terminal/route/persistence/web check. [Candidate Actions run](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48735477464). |
| REG-02 | Verified for staged source baseline | Hosted workflow [49561333458](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49561333458) passed Tests, Graphics and Profile Service (PostgreSQL) on the exact gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. Per-gate engine requalification is outside frozen V1.0; qualify any changed release candidate at its own exact SHA. |
| REL-01 | Completed | The owner accepted G4 at a6d02bd5d8afa2a74ce5f123bd70e65e065145ed. Combat movement clipping ([#37](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/37)) and animation-sheet blinking ([#41](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/41)) are closed. The [G4 qualification record](../../old/graphics/g4-approach-qualification.md) retains the startup-to-first-Hub results and deferred requirements. [Qualification CI](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48973800058) |
| REL-02 | Owner decision | G0, G1 and G4 are accepted. O0–O9 reconciliation and the Woodland Road G2 preview were authorized. Authorize subsequent milestones and any integration to `dungeon` as applicable. Full campaign graphical expansion and commercial release require separate authorization. |

## G1 closeout and retained qualification

| ID | Status | Condition and evidence |
| --- | --- | --- |
| G1Q-01 | Completed | Owner tested and accepted G1.3. Retain the accepted layout and target-first flow. |
| G1Q-02 | Verified | Woodland Road mock consistency, contextual states, input recovery, ordered animation and repeated cleanup passed the qualification runners. |
| G1Q-03 | Verified | Desktop and emulated landscape baseline recorded. Preserve the 33.4 ms mobile action p95 and desktop idle 6/181 (3.31%) long-frame sample. The accepted guardrails apply to this fixture. Decoded artwork is an estimate. |
| G1Q-04 | Deferred · outside V1.0 | Physical mobile and controller hardware qualification is excluded from the frozen V1.0 scope and is not a release blocker. Preserve emulation evidence for later platform work. |
| G1Q-05 | Verified | Applicable browser, terminal, persistence and build regressions are recorded in the qualification report. |
| G1Q-06 | Completed | G2 dependency register and proposed acceptance plan prepared and handed to Engine X for review. |
| G1Q-07 | Deferred | Authoritative integration, shared-contract implementation and integrated causal/save qualification await G2 authorization. |
| G1Q-08 | Completed | Owner accepted the G1 foundation and fixture guardrails. All six source fingerprints match the actual worktree. A byte-for-byte copy of the omitted index.html is retained with the closeout evidence. |
| G1Q-09 | Deferred · nonblocking | G4 records integrated performance with Python active. Comprehensive browser/GPU memory investigation is a nonblocking follow-up in [#40](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/40). Preserve the accepted narrow-landscape formation readability observation for future polish. |
| G1Q-10 | Owner decision | Review the [O0–O9 reconciliation](../../old/graphics/operations-reconciliation.md) and approve the first authoritative Woodland Road integration before implementation. |

## M9 staged final Approach qualification · current gated run

The earlier owner-accepted G4 foundation remains recorded above. The M9 player-journey qualification continued four authentic profiles one checkpoint at a time using genuine player-generated saves. Under the owner's December 15 scope amendment, these staged profiles count as end-to-end campaign-continuity evidence. All four reached first Hub arrival, and one representative uninterrupted graphical journey subsequently established live-session behavior; four uninterrupted runs were not required.

| Gate | Status | Evidence and boundary |
| --- | --- | --- |
| GATE-01 | Verified · supervisor accepted | [Goblin Ambush checkpoint](../../old/graphics/g4-gate-01-goblin-ambush.md), exact baseline `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four unseeded wins and genuine save/Continue checks were accepted by the parent supervisor. |
| GATE-02 | Verified · supervisor accepted | [Goblin Pair checkpoint](../../old/graphics/g4-gate-02-goblin-pair.md), exact tested source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four authentic profiles won, saved at Goblin Warrior and stopped before entering it. |
| GATE-03 | Verified · supervisor accepted | [Goblin Warrior checkpoint](../../old/graphics/g4-gate-03-goblin-warrior.md), exact tested source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four authentic profiles won and saved at the Woodland Rest boundary; Rest and Warrior Patrol were not activated. The mobile Rest visibility issue was tracked in [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47) and later closed after focused checks of the correction. |
| GATE-04 | Verified · supervisor accepted | [Woodland Rest → Warrior Patrol checkpoint](../../old/graphics/g4-gates-04-05-woodland-rest-warrior-patrol.md), exact tested gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four authentic profiles completed full Rest recovery and continued to Warrior Patrol. |
| GATE-05 | Verified · supervisor accepted | All four won Warrior Patrol and saved at the Goblin Shaman arrival boundary without entering the encounter. See the [Gate 4–5 report](../../old/graphics/g4-gates-04-05-woodland-rest-warrior-patrol.md). |
| GATE-06 | Verified · supervisor accepted | [Goblin Shaman checkpoint](../../old/graphics/g4-gate-06-goblin-shaman.md), exact tested gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four authentic profiles won and saved at the Shaman Pair arrival without entering it. |
| GATE-07 | Verified · supervisor accepted | [Shaman Pair checkpoint](../../old/graphics/g4-gate-07-shaman-pair.md), exact tested gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four authentic profiles won and saved at Ritual Clearing Rest; Rest and Elite Patrol were not activated. |
| GATE-08 | Verified · supervisor accepted | [Ritual Clearing Rest checkpoint](../../old/graphics/g4-gates-08-09-ritual-rest-elite-patrol.md), exact tested gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four profiles completed full Rest recovery and advanced to Elite Patrol. |
| GATE-09 | Verified · supervisor accepted | [Elite Patrol checkpoint](../../old/graphics/g4-gates-08-09-ritual-rest-elite-patrol.md), exact tested gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four profiles won and saved at Final Approach Rest. |
| GATE-10 | Verified · supervisor accepted | [Final Approach Rest, Goblin Lord and first Hub checkpoint](../../old/graphics/g4-gates-10-12-final-rest-goblin-lord-hub.md), exact tested gameplay source `2586a33d3fce43ead7523dcc33a3128bb959da47`. All four profiles completed the Rest and won Goblin Lord. |
| GATE-11 | Verified · supervisor accepted | Same [Gate 10–12 report](../../old/graphics/g4-gates-10-12-final-rest-goblin-lord-hub.md) and exact tested gameplay source. The three enemies, Battle Standard, result batches, authored reactions and victory presentation were observed for all four Drifters. |
| GATE-12 | Verified · supervisor accepted | Same [Gate 10–12 report](../../old/graphics/g4-gates-10-12-final-rest-goblin-lord-hub.md) and exact tested gameplay source. All four reached Dungeon Entrance/first Hub, verified the map and saved at the endpoint without entering later activities. |
| GATE-13 | Verified · supervisor review pending | [Final G4 journey closeout](../../old/graphics/g4-approach-qualification.md#final-v10-journey-closeout--december-15-2026), tested against production source `ccda6562f387fe4f04378486877c4ad8c9055487` (branch candidate `dc54977196065a7f678410971980e1813c181ec9`). One unseeded Branoc run traversed New Game, all eight battles, all three Rest stops and first Hub in one browser document. The test runner required two manual selector/assertion recoveries inside the same live page; see the report. Mobile Rest visibility was separately checked at 844×390. |

All four staged profiles reached the first Hub endpoint with genuine saves. The additional representative uninterrupted journey completed on the candidate; the report preserves runner recovery details and evidence. Issue #47 was closed after direct 844×390 visibility and hit-test checks at all three Rest scenes. Issue #49 remains nonblocking. Physical-device/controller hardware, comprehensive browser/GPU memory investigation (#40), expanded browser compatibility and per-gate engine requalification are outside frozen V1.0 scope and are not release blockers. Full campaign graphical expansion and commercial release remain separately authorized work.
