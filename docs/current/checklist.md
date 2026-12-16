# Dungeon Drifters v1.0 Release Checklist

This checklist tracks final v1.0 release readiness. Completed milestone
qualification is recorded below where applicable; it does not by itself close
the separate final release-candidate qualification.

## 1. Architecture & milestone closure

- [x] M1-M8 implementation and qualification, including the finite M8 campaign; [M8 closure record](milestones/m8-region-content-loop.md), final SHA `745ea4fd91f1affeb5ee2d7c6b11afc1ebfca747`
- [x] R0–R12 architectural refinement
- [x] Independent architectural review
- [x] Exact-SHA CI qualification
- [x] Pinned MicroPython qualification
- [x] Isolate qualified refactor at 0ca551a
- [x] Merge architectural refinement into master independently
- [x] O0–O9 operations architecture; [qualified reference](operations-architecture-roadmap.md) `2b0e7d4ae1030ad02db3fd904afd1cd1bc21f2e0`

## 2. B1 enemy content

- [x] Establish six factions and 30 enemy identities
- [x] Complete B1 implementation specification
- [x] Implement 19 additional enemy definitions
- [x] Complete all 120 Tier 0–3 profiles
- [x] Author the approved enemy moves, XP, gold and material drops
- [x] Deliver 47 approved encounter packages and preserve the eight Surface packages
- [x] Establish the approved faction and campaign bosses
- [x] Verify progression and historical save compatibility
- [x] Qualify and seal B1 at `0ec9ac9dd971a8c8d9905073c544ecb7cdfb5ebf`; exact-SHA hosted CI and pinned runtime results are in the [B1 record](milestones/b1-enemy-roster-and-encounters.md)

## 3. Enemy artwork

This section tracks the wider graphics workstream. It is not a requirement to
integrate every campaign enemy or animation into the V1.0 graphical client;
M9's graphical boundary is the Dungeon Approach through first Hub arrival.

- [x] Create all 30 enemy character designs
- [x] Package all factions
- [ ] Complete required combat animation sequences and VFX
- [ ] Validate transparency, orientation and animation timings
- [ ] Match every asset to its canonical enemy and move identity
- [ ] Integrate enemy assets into the graphical client

## 4. Drifter artwork

The same M9 boundary applies: only the Drifter presentation needed for the
graphical Approach is part of the V1.0 client scope. Existing Classic and
full-campaign functionality remain supported.

- [x] Complete all four Drifter base sprite packages
- [x] Complete baseline combat animations and VFX
- [ ] Verify all existing attacks against animation mappings
- [ ] Integrate all four Drifters into graphical combat
- [ ] Verify combat positioning, targeting and visual feedback

## 5. Environment artwork

Later campaign environments may remain outside the V1.0 graphical client.
Their gameplay and existing Classic presentation are not removed.

- [x] Complete 20 canonical environment masters
- [x] Complete environment coverage across campaign routes
- [x] Complete environmental animation library
- [x] Qualify environmental animation assets
- [ ] Integrate backgrounds, layers and ambient effects
- [ ] Verify environment transitions and HUD visibility

## 6. V1.0 graphical Approach

The release uses the existing Pyodide browser distribution. The full graphical
Dungeon Approach through first arrival at the Hub is included. Hub graphics,
Hub services and later graphical campaign coverage are excluded; Hub gameplay,
Classic and the existing finite campaign remain available.

- [x] Accept G4 Approach journey through first Hub arrival at `a6d02bd5d8afa2a74ce5f123bd70e65e065145ed`
- [ ] Complete and pin the graphical Approach with Graphics X
- [ ] Verify desktop Chromium, windowed and fullscreen
- [ ] Verify landscape mobile browser emulation, touch and responsive layout
- [ ] Verify applicable keyboard/mouse input and save/reload/continuation
- [ ] Verify required Approach assets, accessible descriptions and fallback behavior
- [ ] Record physical-device coverage accurately; emulation is not device qualification

The wider graphical workstream backlog is tracked separately. Its unfinished
Hub, later-campaign, service-screen and broader combat-animation tasks are not
V1.0 blockers unless needed to make the approved Approach slice playable.


## 7. B2 balance evidence and M9 handoff

B2.1–B2.4A measurement and integrated qualification are complete. B2.5 was
accepted by the owner on 2026-12-12; B2 is **CLOSED**, and the existing
production balance configuration is accepted for V1.0. See the [B2
record](milestones/b2-integrated-campaign-balance.md). The independent
[Crafting Progression Balance Review](../future/crafting-progression-balance.md)
remains explicitly deferred from M9 and separate from B2. M9 is OPEN for V1.0
release qualification after Gate 0 scope reconciliation. The owner-approved
graphical Approach boundary and Pyodide delivery are recorded in the [M9
plan](milestones/m9-release-qualification.md) and [evidence
ledger](milestones/m9-release-evidence-ledger.md). B2's accepted production
balance remains the V1.0 baseline. Crafting pace is outside M9; any other
value changes require explicit owner approval.

- [x] Preserve B0 preliminary balance reference
- [x] Capture the qualified B1 numerical baseline
- [x] Measure all four starting Drifters, including the 48-journey B2.3G cohort
- [x] Measure all six legal Drifter pairings
- [x] Measure encounter difficulty and resource attrition
- [x] Evaluate all six boss encounters
- [x] Measure XP progression and recruitment affordability
- [x] Measure gold economy and material acquisition
- [x] Exercise and measure crafting, armor and consumable costs
- [x] Measure representative expedition and replay behavior
- [x] Capture integrated B2.4 campaign evidence in the [qualification archive](milestones/b2-4-integrated-campaign-qualification.json.gz)
- [x] Complete B2.5 independent review and record owner acceptance; B2 closed

## 8. Release candidate qualification

The following checks apply to the final v1.0 candidate. Earlier M8 and O0–O9
qualification is reusable evidence where applicable, but does not certify a
final release candidate.

- [ ] Freeze release content and feature scope
- [ ] Reuse accepted finite-campaign evidence and complete any identified end-to-end gap; gameplay can use Classic beyond the graphical Approach boundary
- [ ] Verify first clears, replays, defeat and extraction
- [ ] Verify Floor II helper and Floor III full-party boss
- [ ] Verify Floor V reunion and Region 2 unlock
- [ ] Verify save, reload and historical save reconstruction
- [ ] Pass full root test suite
- [ ] Pass web and PostgreSQL test suites
- [ ] Pass content validator and generated catalog checks
- [ ] Pass compilation and dataclass manifest checks
- [ ] Pass browser build and Playwright smoke
- [ ] Pass fresh pinned MicroPython qualification
- [ ] Pass exact-SHA hosted CI
- [ ] Resolve all release-blocking defects
- [ ] Accept final release candidate

## 9. v1.0 publication

- [ ] Update version identifiers to v1.0
- [ ] Update README and player documentation
- [ ] Finalize release notes and changelog
- [ ] Verify asset licensing and required attribution
- [ ] Check release package size and exclude development-only assets
- [ ] Open final release PR into master
- [ ] Merge qualified release candidate
- [ ] Create and publish v1.0 tag and GitHub release
- [ ] Verify production website deployment
- [ ] Test clean installation and new-game launch from published build
- [ ] Verify published save/load functionality
- [ ] Prepare rollback reference
- [ ] Publish 404 Builds release announcement
