# M9 Integrated Campaign And Release Qualification

> Implementation method: use `superpowers:executing-plans` for native gate-by-gate execution. No payment product, live-service system, or new distribution target is authorized by this planning document.

**Status:** CLOSED AND SEALED for the V1.0 source release. Gates 0-5 are complete; the sealed revision is identified by the v1.0 tag. M1-M8, R0-R12, B1, B2 and O0-O9 remain closed.

**Owner-set scope:** V1.0 uses the existing Pyodide browser distribution and includes the complete graphical Dungeon Approach through first arrival at the Hub. The Hub's graphical interface, services, and subsequent graphical campaign are outside this release; the existing Hub gameplay, Classic client, full finite campaign, and engine functionality remain available and must not be removed. Initial qualification covers desktop Chromium and landscape mobile browser emulation, windowed and fullscreen presentation, applicable keyboard, mouse and touch input, and save/reload/continuation. Emulated mobile evidence is not physical-device qualification. No native Android, desktop or console package is required. The Crafting Progression Balance Review is explicitly deferred. B2's accepted production balance is the V1.0 baseline. Optional gameplay/commercial extensions listed below are deferred; no paid offers or payment-provider integration are included.

**Goal:** Reconcile and qualify the accepted finite gameplay release, give every in-scope source requirement an explicit disposition, and preserve a defensible exact-revision closure record. M9 may measure and recommend within its scope; gameplay-value changes and new features require explicit owner approval.

**Architecture:** Preserve existing authored policies unless an owner-approved change is made. Add only separately approved missing release behavior. Qualify the integrated Python-authoritative game, clients, persistent source state, profile service and real pinned runtime. Do not redesign sealed architecture to satisfy a benchmark or payment integration.

**Tech stack:** The accepted M1-M8 runtime/content/client/service stack, existing Pyodide distribution, Chromium/Playwright and graphics qualification, content/migration tooling, real PostgreSQL and the pinned MicroPython qualification contract.

## Authority, Scope, And Entry

- [Roadmap](development-roadmap.md), M9, W1 and shared implementation/qualification contract.
- [Party design](../../future/party-and-expedition-core-loop.md), rotation/specialization/full-party pressure.
- [Economy](../../future/dungeon-progression-difficulty-and-economy.md), free access, soft walls, monetization, optional endgame/services and preparation risk.
- [Character growth](../../future/character-growth-and-stat-scaling.md), provisional curves and earned power fantasy.
- [Enemy design](../../future/enemy-archetypes-scaling-and-capability-progression.md), authored capabilities and selected content; [Armor](../../future/armor.md), early-piece viability.
- [Momentum](../../old/design/momentum.md), implemented and sealed under M7; [website report](../../old/design/website-profile-report.md), historical W1 measurement, not current performance proof.
- The accepted implementation/evidence records for [M1](../../old/milestones/m1-permanent-roster.md), [M2](../../old/milestones/m2-preparation-trading-escape.md), [M3](../../old/milestones/m3-character-advancement.md), [M4](../../old/milestones/m4-enemy-progression.md), [M5](../../old/milestones/m5-armor-accessories.md), [M6](../../old/milestones/m6-expeditions.md), [M7](../../old/milestones/m7-momentum.md) if selected, and [M8](../../old/milestones/m8-region-content-loop.md).

For M9, use accepted milestone evidence where it directly proves the gameplay contract; do not rerun closed packages without an identified gap. M8's finite manifest and reward consumers are closed. M4A/M4B and Floor III boss evidence remain distinct; M6 expedition-system unlock follows the existing Floor III clear/four-recruit gate, while each destination requires its own completed-floor state. M6 does not depend on or prove a Floor IV route.

The release runtime remains the existing browser/Pyodide path. The graphical release slice is the full Dungeon Approach through first arrival at the Hub. Hub gameplay remains functional, but graphical Hub presentation, Hub navigation/services, and later graphical campaign coverage are not V1.0 requirements. Classic and the existing full campaign remain supported. The integrated candidate, local Gate 4 correction and final seal are recorded below.

### Historical Graphical Source Pin — 2026-12-15

The graphical Approach source is pinned at `ccda6562f387fe4f04378486877c4ad8c9055487` on `graphics`. Exact-SHA hosted [CI run 49611914852](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49611914852) passed Tests (3,226 root and 114 web tests, authored-content validation, compilation, browser build and cumulative Playwright smoke), Graphics, and Profile Service (PostgreSQL integration, migration-from-zero and Alembic parity). The qualification covers four authentic campaigns and one uninterrupted Branoc run through Dungeon Entrance artwork at first Hub arrival. The later graphics branch head `e3d0aade9db4444b0b2a632ae95d8f95aed808da` is a documentation/closeout revision, not the pinned source SHA or qualification SHA.

At that pin, issue [#47](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/47) was closed and [#49](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/49) remained a nonblocking follow-up. The integrated responsive qualification above subsequently resolved #49. The original pin does not seal M9, qualify the full integrated candidate, authorize a master merge, or publish a release. See the [M9 evidence ledger](m9-release-evidence-ledger.md) for current status.

### Production Entry Correction

The integrated browser entry now selects the qualified graphical Approach at `/play/` without preview parameters. `?graphics=approach` and `?graphics=woodland` retain their existing behavior; `?graphics=classic` explicitly selects Classic. The title screen links to the other presentation. `?overworld=classic` continues to select the Classic overworld without disabling graphical combat. Unsupported locations still use the established Classic fallback, including at the Hub; this change does not extend graphical coverage.

The targeted built-site browser check covers desktop new game, combat, save/reload/continue, the Classic selector, landscape touch/fullscreen, preview compatibility and an unsupported-route fallback. The existing Classic smoke now selects Classic explicitly. The implementation passed exact-SHA hosted qualification; candidate and deployed-endpoint evidence are tracked in the [release ledger](m9-release-evidence-ledger.md). Production integration uses the protected pull request and does not seal M9. No engine, save or content changes are part of this correction.

### Final Integrated Qualification — 2026-12-16

The integrated base was `a71ca717d015c4d174dacf265592a3cdcb54c53c` on `dungeon`; `graphics` matches it. `master` remains `9b81eb50170195542836c43dcf9f27ed84ba1480`. This base was not the final seal.

- Exact-SHA [Tests, Graphics and Profile Service](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111149) passed: 3,226 root tests, 114 web tests, 57 service tests, content validation, compilation, browser build, cumulative Playwright smoke, PostgreSQL integration, migration from zero and Alembic parity. [Rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49839111357) passed.
- Reuse the accepted [G4 campaign evidence](../../old/graphics/g4-approach-qualification.md): four staged authentic campaigns and one uninterrupted Branoc run, 40 Approach battles, three Rests, save/continue and first Hub arrival. The integrated Graphics run also passed the default/Classic, standalone Rest, fallback and responsive checks. The responsive source `6b9a57aba94a038f9ddde22d4d127b8206cec6ea` passed [CI 49818536294](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49818536294); integrated results apply to the candidate above. Desktop and landscape mobile emulation are not physical-device certification.
- The [environment consolidation](../../old/graphics/m9-environment-consolidation.md) preserves 22 definitions and 10 shared animation sheets; the active library went from 120 to 71 files, saving 54.54 MiB (39.9%). The browser builder resolves the authoritative manifest and packages the referenced Surface assets. All three Rest scenes passed integrated qualification.
- Issues #38 and #47 remain closed. [#49](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/49) was closed after the integrated Graphics log confirmed full visible bounds and touch activation without page scrolling at 844x390, 667x375 and 960x432. The focused test uses a controlled full-Super fixture through the Python runtime. Issues #35, #36, #39 and #40 remain nonblocking or deferred as recorded in the ledger.
- On the base, native and forced-overlay CPython 3.14.6, pinned MicroPython 1.29.0 and semantic parity passed, but the prescribed 1488 KiB stable gate failed at 2/3. A separate fixed batch recorded 1488 KiB 1/3 and 1216 KiB expected MemoryError 3/3. The probe-only working-tree correction passed the full matrix at 1488 KiB 3/3 and 1216 KiB expected limit 3/3, plus fixed 6/6 batches at both points. See the [ledger](m9-release-evidence-ledger.md) for allocation evidence, raw logs and limitations. No threshold or production runtime changed.

The probe correction was subsequently committed at dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6 and passed [exact-SHA hosted qualification](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209666) and [rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209320). Gate 5 accepted the source release; the v1.0 tag identifies the sealed dungeon commit. No master merge or Pages deployment is implied.

`docs/future/longterm.md` and all `docs/future/exe/` work are excluded. This milestone does not promise console certification, mobile app packaging, an executable, an unbounded campaign, multiplayer/PvP, or every illustrative seasonal/cosmetic/payment system. Exclusion from this release is not a claim that those features were implemented.

## Historical Baseline Versus New Evidence

The Hub reference at `8099b895` recorded 1,809 root Python tests, 60 web tests, 31 PostgreSQL tests, full browser smoke, migrations and pinned runtime evidence in [probe record](../../probe.md). These are historical facts to preserve, not counts to copy into M9. Future test totals, binary identity, heap frontier, startup timing and current SHA must be actually observed again.

The September [website report](../../old/design/website-profile-report.md) measured a different revision and is not current qualification. W1 remains independent. M9 may address a specific website defect only if it prevents delivery or access to V1.0; it does not absorb unrelated W1 optimization, SEO, telemetry or accessibility work.

## Canonical Balance And Release Contract

Use existing accepted evidence where it proves the release contract. M9 may perform bounded, reproducible measurement of integrated non-Crafting economy behavior against the accepted B2 baseline; record seeds, starting builds/party, carried supplies, progression/equipment state, actions, outcomes, rewards, costs and duration. `root/tools/balance_probe.py` may be reused only where its actual scope matches the question. Such measurement is not a blanket release gate: only a demonstrated release defect blocks. B2.5 accepted the current production balance for V1.0. M9 qualification does not authorize gameplay-value changes; any correction requires separate owner approval.

Existing qualification covers the approved party, progression, campaign, defeat/extraction/replay, economy and expedition contracts. Additional non-Crafting measurements may verify the integrated release baseline, but do not need to repeat accepted studies without a specific evidence gap. Crafting progression speed is excluded from M9: the separate Crafting Progression Balance Review is deferred, and M9 must not change Crafting XP awards, level thresholds, roll bands or dismantling benefits.

Preserve dungeon entry without energy/payment, viable free story progression, meaningful soft power walls, and earned extreme late-game returns. Do not add a hard level gate to fix overtuned content or flatten late-game power just to equalize all matchups. Recommended levels remain advice unless a separate authored story/unlock gate applies.

Source prototype curves and sealed authored values are not silently replaceable. Any proposed changed curve/reward/cap requires a separate reviewed numerical diff, scenario evidence and regression expectation. M9 may close release qualification with the accepted values and evidence; it must not force code churn.

## Requirement And Optional-Work Ledger

The [M9 release evidence ledger](m9-release-evidence-ledger.md) records the V1.0 requirement, implementation owner, acceptance criteria, evidence revision, remaining gap and blocker disposition. Keep evidence revisions explicit: prior milestone evidence is reusable only for the contract and source tree it actually covers. "Helper exists," "category enum exists," and "CI green" do not by themselves prove a gameplay requirement.

The following map establishes minimum ownership; it is not a substitute for the final row-by-row audit:

| Source requirement group | Delivery owner and required proof |
| --- | --- |
| Permanent four-person roster, Hub selection/inspection and six pairs | M1 identity/migration; M4B actual D4/full-party proof; M6 all-six live split |
| Dungeon knowledge, free/required/locked pair restrictions | M8 selection/reveal/content journeys |
| Timed expeditions, reports, reunion, and floor-eligible categories | M6 engine/Training/Material and source-gated Equipment/Recovery; M8 adds missing sources, Scouting/Story/Elite and actual consumers |
| Collective 20% expedition XP target, rotation and specialization pressure | M3/M6 accounting and accepted B2 evidence; add an M9 run only if a specific release requirement remains unproven |
| Major boss convergence and post-boss story/region changes | First Floor III boss in M4B; later approved reunion/region loop in M8 |
| Secured/unsecured rewards, death, normal/Rest/smoke/talisman outcomes | Existing Floor I baseline plus M2/M8 exit policy and no-rewind proofs |
| Trader, gold, carrying, potions, Alchemy and preparation | M2 real purchase/use/return loop; M9 verifies the accepted B2 release configuration. Crafting pace is deferred to its separate balance review |
| Soft walls, numerical/behavioral/enemy/environmental pressure | M4 selected mechanics and M8 content; reuse accepted qualification, investigate only a demonstrated release concern |
| Stats, levels, GP, resource/output curves and hard permanent caps | Preserve the B2-accepted baseline; M3 remaining consumers/purchases/respec; M9 may measure and recommend, with changes requiring separate approval |
| Independent damage components and Intuition potency/XP/discovery/Super | M3 real combat/security consumers, M4/M8 real search/reward use, M7 limited interaction if selected |
| Permanent resource discoveries and optional awards | M3 claim contract; M8 actual locations; M9 no repeat grants or required optional altar for survival |
| Weapons and Grade I-IV progression | Sealed generic system; M4/M6/M8 floor sources/components/recipes; M9 verifies release behavior without reopening M8.2 values or changing Crafting progression |
| Armor/accessories, early-piece viability, swap/upgrade/sell/dismantle | M5 ownership/ceiling/provenance and M8 actual release rewards; no repeated investment study absent a release evidence gap |
| Momentum | Preserve the implemented and sealed M7 shared-meter contract and its approved interactions |
| Enemy/media assets and selected formations/phases | M4 mechanics/M8 manifest and real presentation proof; no automatic graphical-engine scope |
| Website speed/size/SEO/appearance | W1 remains independent; M9 addresses only a demonstrated defect that prevents V1.0 delivery or access |
| Optional commercial/live-service/equipment extensions below | Explicitly deferred from V1.0 by owner decision; not implementation or qualification prerequisites |

### Commercial And Optional Decisions

The following source-document examples are explicitly deferred from V1.0. They are not implementation requirements, release blockers, or authorization for later M9 work:

- Energy refills/capacity upgrades, extra expedition options, reward bonuses, convenience bundles and passes.
- Cosmetics, skins, visual effects, Hub/camp decorations and account cosmetics.
- Daily/login rewards, achievements, story/dungeon/boss/level milestone refills, limited free refills and earned capacity upgrades.
- Rotating/seasonal challenges, prestige, score-based runs, restricted-party challenges, endless modes and optional endgame dungeons.
- Equipment degradation/durability, persistent injuries/treatment, set bonuses, special accessory progression and cosmetic/transmog systems.

V1.0 includes no paid offers and no payment-provider integration. The deferred systems above require separate product authorization before any future implementation. No purchase, account entitlement, provider credential, or paid-only progression is part of this release.

## State, Persistence, Content, And Client Implications

Tuning normally changes authored definitions rather than adding player state. Revalidate how changed definitions affect existing derived stats, prerequisites and item values; a tuned starting distribution must not silently rewrite a developed Drifter. If an approved feature adds persistent state, specify migration and owner at that feature gate and obtain scope approval; do not sneak it into qualification.

Use disposable profiles/databases for destructive fixtures. Retain immutable historical revisions/digests, atomic local saves, explicit conflicts, local-first/offline operation, and no credentials/provider data in progression. Run updated legacy-to-current migrations and real current-profile advancement, not only schema shape tests.

Terminal, Classic browser and graphical Approach must preserve authoritative gameplay outcomes and legal operations. Test a full browser reload/new runtime for save continuation, not only a view refresh. Record desktop Chromium and landscape mobile-emulation viewports, windowed/fullscreen behavior, and keyboard/mouse/touch results. Do not claim physical-device support from emulation. Preserve existing Home/Play entry, fullscreen fallback, audio gesture and save/load behavior; do not replace the website homepage with the game.

## Review Focus

- A helper/category placeholder must not be counted as delivered gameplay; Gates 0/5 require source-to-consumer evidence.
- A prior/near-final SHA's green run must not certify later runtime changes; Gates 3/4/5 pin exact tree and workflow evidence.
- Mocked storage/runtime/parser tests must not stand in for real reload, PostgreSQL or pinned-interpreter execution; Gates 3/4 run the real boundaries.
- Tuning must not silently change free entry, grade locks or extraction/ownership policy; Gate 1 reviews actual numerical and behavioral diffs.
- Deferred payment/injury systems must not become implicit V1.0 prerequisites or client-authoritative behavior.

## Gates And Tests

### Gate 0 - Freeze Release Scope And Evidence Matrix (COMPLETE)

- [x] Reconcile the finite M1-M8 campaign and owner-approved V1.0 manifest; record source ownership and reusable evidence in the [release evidence ledger](m9-release-evidence-ledger.md).
- [x] Freeze the Pyodide release path, graphical Approach-through-first-Hub-arrival boundary, Hub-graphics exclusion, supported initial qualification matrix, Crafting deferral, B2 baseline, optional-feature deferrals, no-payment disposition and W1 boundary.
- [x] Record exact current evidence revisions, known qualification gaps and blocker status. Pin the final release candidate only after Graphics X completes the graphical Approach; this is a later qualification action, not a scope decision.

Proof: complete traceability, explicit owner dispositions and no excluded `longterm.md`/`exe/` work leaking into the release manifest. The subsequent gates and final seal are recorded below.

### Gate 1 - Integrated Playthrough And Balance Evidence (Crafting Deferred)

- [x] Reconcile accepted new-game and legacy-save evidence through the finite campaign, including Floor V reunion/Region 2, legal failure/return and replay; add a journey only for a specific unproven release requirement.
- [x] Where a genuine non-Crafting economy evidence gap remains, record reproducible progression, consumption, rewards, costs and outcomes against B2's accepted configuration. Additional balance studies do not block absent a demonstrated defect; submit any proposed change for separate owner approval.
- [x] Confirm the release candidate preserves grade locks, free gameplay, loot/weapon ownership, participant rewards and early-armor ceilings.

Proof: reproducible integrated scenario evidence and a disposition of no change or proposed adjustment. Measurements must not be represented as universal success, and no gameplay-value changes occur without explicit approval.

### Gate 2 - Optional Extension Dispositions (COMPLETE)

- [x] Record the owner disposition: unapproved gameplay/commercial extensions are deferred from V1.0; no paid offers or payment-provider integration.
- [x] Preserve the existing free-play, recovery, save and service contracts; no optional feature has been selected for implementation.

Proof: optional extensions are not included in the V1.0 manifest. No payment/security implementation or qualification is required for this release.

### Gate 3 - Final Client, Service, Migration, And Content Qualification

- [x] Run all shared root/web/content/compile/build checks and real built-browser smoke on the release candidate. Verify all manifest references/required assets, exact-target state, illegal-action atomicity and bounded terminal/browser journeys.
- [x] Run real PostgreSQL client/service/concurrency tests plus migration-from-zero and Alembic drift checks. Exercise historical save migrations, immutable profile history, save/sync recovery, and current schema advancement with actual service validation.
- [x] Check desktop Chromium windowed/fullscreen and landscape mobile-emulation screenshots/flows, console errors, offline/local save behavior, full reload persistence and W1 changes only if a release-access defect requires them. Do not quote September timings as current measurements or claim physical-device coverage.

Proof: exact observed totals and environment/log references, no still-running required checks, no reused result disguised as a rerun. Fix failures before proceeding.

### Gate 4 - Real Pinned Runtime And Pressure Frontier

- [x] Verify the actual executable size/hash against `docs/probe.md`; run native/overlay CPython, default MicroPython, semantic parity and the final real probe including new release state/loop transitions and teardown.
- [x] Requalify the owner-approved 1488 KiB stable / 1216 KiB expected-limit profiles locally on the corrected working tree, three times each and in a fixed additional six-run batch. Record any lower frontier only as probe evidence, not a product-device ceiling.
- [x] Capture the heap map first in the handler before formatted logging/GC where supported; retain failure stage and raw evidence. The corrected probe preserves the full snapshot equality and fallback assertions; the pinned executable and thresholds are unchanged.

Proof: actual pinned-interpreter outputs for the final gameplay/probe tree and honest historical-versus-current memory evidence. Unit tests of the output parser are not runtime qualification.

### Gate 5 - Final Review And Exact-SHA Seal (COMPLETE)

- [x] Review cumulative changes and preserved contracts. `git diff --check`, `python -m tools.generate_content_catalog --check` and `python -m tools.generate_dataclass_manifest --check` passed.
- [x] Record the implementation SHA, hosted runs, test totals, migrations, browser and emulation evidence, runtime identity and heap results, and deferred risks in the [release ledger](m9-release-evidence-ledger.md).
- [x] Owner authorized closure and a `v1.0` tag on the sealed `dungeon` commit. The tag is created only after its exact-SHA hosted qualification passes. No `master` merge is included.

Closure: the accepted finite game scope is genuinely playable and qualified, every included source requirement has an evidenced/approved disposition, free gameplay remains viable, and no known required check is open. A green ordinary CI run alone is not the seal.

## M9 Entry Decisions And Remaining Scope

| ID | Decision and blocking gate |
| --- | --- |
| M9-D1 | RESOLVED: existing Pyodide distribution; complete graphical Approach through first Hub arrival is included; graphical Hub/workflows and later graphical campaign are excluded. Desktop Chromium and landscape mobile emulation, windowed/fullscreen, applicable keyboard/mouse/touch, and save/reload/continue form the initial matrix. Physical-device and native-app support are not claimed. |
| M9-D2 | RESOLVED: paid offers, daily rewards, cosmetics systems, seasonal/challenge modes, equipment durability and injury mechanics are deferred; no other optional extension is implied. |
| M9-D3 | RESOLVED: no paid offers and no payment-provider integration in V1.0. |
| M9-D4 | RESOLVED: W1 is independent unless a specific website change is necessary to deliver/access V1.0. Historical website metrics are not current qualification. |

The Crafting Progression Balance Review is explicitly deferred from M9 and remains a separate future initiative; it is not a release blocker and is not authorized for implementation by this plan. M9 must preserve the B2-accepted V1.0 balance unless a separately approved correction is made. The qualified implementation and sealed source are identified in the qualification record above.

Later low-level APIs and exact budgets are revalidated at entry; fixed free-play, security, recruitment and ownership boundaries are not negotiable defaults for the implementer.
