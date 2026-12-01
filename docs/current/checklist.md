# Dungeon Drifters v1.0 Release Checklist
Release deadline: 2026-12-01

## 1. Architecture & repository
Owner: X

- [x] R0–R12 architectural refinement
- [x] Independent architectural review
- [x] Exact-SHA CI qualification
- [x] Pinned MicroPython qualification
- [ ] Isolate qualified refactor at 0ca551a
- [ ] Merge architectural refinement into master independently

## 2. B1 enemy content
Owner: X

- [x] Establish six factions and 30 enemy identities
- [x] Complete B1 implementation specification
- [ ] Implement 19 additional enemy definitions
- [ ] Complete all 120 Tier 0–3 profiles
- [ ] Implement attacks, XP, gold and material drops
- [ ] Implement all 55 redesigned campaign encounters
- [ ] Establish six unique faction bosses
- [ ] Verify progression and historical save compatibility
- [ ] Qualify and commit B1

## 3. Enemy artwork
Owner: Enemy Sprite Chat / X

- [x] Create all 30 enemy character designs
- [x] Package all factions
- [ ] Complete required combat animation sequences and VFX
- [ ] Validate transparency, orientation and animation timings
- [ ] Match every asset to its canonical enemy and move identity
- [ ] Integrate enemy assets into the graphical client

## 4. Drifter artwork
Owner: Sprite Chat / X

- [x] Complete all four Drifter base sprite packages
- [x] Complete baseline combat animations and VFX
- [ ] Verify all existing attacks against animation mappings
- [ ] Integrate all four Drifters into graphical combat
- [ ] Verify combat positioning, targeting and visual feedback

## 5. Environment artwork
Owner: Environment Chat / X

- [x] Complete 20 canonical environment masters
- [x] Complete environment coverage across campaign routes
- [x] Complete environmental animation library
- [x] Qualify environmental animation assets
- [ ] Integrate backgrounds, layers and ambient effects
- [ ] Verify environment transitions and HUD visibility

## 6. Hub & graphical client
Owner: Hub Chat / X

- [ ] Complete required Hub artwork
- [ ] Integrate Hub artwork and navigation
- [ ] Complete graphical overworld presentation
- [ ] Complete graphical battle presentation
- [ ] Integrate rest, victory, defeat and extraction screens
- [ ] Verify vendor, inventory and equipment interactions
- [ ] Verify crafting, Alchemy, Enchanting and expeditions
- [ ] Verify responsive desktop and mobile browser layouts
- [ ] Verify keyboard, mouse and touch interactions
- [ ] Verify missing-asset fallbacks


## 7. M9 integrated balance (B2)
Owner: X / Gameplay Chat

- [x] Preserve B0 preliminary balance reference
- [ ] Capture implemented B1 numerical baseline
- [ ] Test all four starting Drifters
- [ ] Test all six Drifter pairings
- [ ] Evaluate encounter difficulty and resource attrition
- [ ] Evaluate all six boss encounters
- [ ] Validate XP progression and recruitment affordability
- [ ] Validate gold economy and material acquisition
- [ ] Validate crafting, armor and consumable costs
- [ ] Validate expedition and replay incentives
- [ ] Resolve release-blocking balance defects
- [ ] Capture final B2 balance evidence

## 8. Release candidate qualification
Owner: X

- [ ] Freeze release content and feature scope
- [ ] Complete end-to-end campaign playthrough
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
Owner: 404 Builds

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
