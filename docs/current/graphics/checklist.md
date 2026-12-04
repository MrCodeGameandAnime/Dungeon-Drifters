# Dungeon Drifters graphical production checklist

**G0.0 accepted · December 4, 2026**

Use this alongside the [roadmap](development-roadmap.md) and [G0 procedure](g0-readiness-audit.md). Each row tracks an outcome and the evidence needed to close it. `Completed` means a stated documentation or intake task has been delivered. `Verified` means direct evidence supports the stated observation at its recorded revision. `Outstanding` means work or evidence remains. `Blocked` names a dependency currently preventing the condition. `Owner decision` awaits explicit direction or acceptance. A stage's authorization applies to every row under that stage. Record SHA, source or run, result and reviewer when closing a row. Artwork delivered, offline playback, implementation and in-game qualification are distinct.

## Intake and workspace · R1, R6 / G0.1

| ID | Status | Condition and evidence |
| --- | --- | --- |
| ON-01 | Completed | Consolidate original onboarding, technical handoff, clarifications, supplied Woodland Road image, programmatic HUD decision and G0.0 directive. Record the independent review and required refinements in the three files placed under `docs/current/graphics/`. The coordinated commit remains pending. |
| ON-02 | Verified | Supplied PNG shows staggered four-on-four spacing, three upper HUD areas and optional lower command clearance. Final component styling remains open. |
| ON-03 | Blocked | Recover original HTML prototypes and remaining Sprite Pop/review artifacts or get owner disposition. Check reported local sources during G0.3. |
| ON-04 | Outstanding | Record accepted versus proposed timings with source provenance and identify absent owner revisions. |
| WS-01 | Verified | The independent G0.0 review's qualified SHA and evidence are recorded in R1. Pre-commit verification confirmed the subsequent B2.4A `dungeon` baseline at `13a183fd8c465ad3af3fc24de18ff6db7e30a3eb`, Tests `47407638079` PASS and rolling export `47407637736` PASS. |
| WS-02 | Completed | Owner accepted G0.0, confirmed `C:/Users/User/Documents/Dev/Python/DD-Graphics/`, and authorized the coordinated documentation commit, workspace setup and G0 execution after isolation. |
| WS-03 | Outstanding | Coordinate one documentation-only commit with the engine workspace and confirm inclusion in the exact qualified starting SHA. Recheck live refs, exact-SHA evidence, worktree assignments, branch and path availability, permissions and checkout status before setup. |
| WS-04 | Outstanding | Establish the authorized `graphics` worktree from the pinned qualified `dungeon` SHA and preserve local engine files. For future ordinary merges, record and merge the exact verified qualified SHA, then run applicable checks before push. |

## Source and contracts · R1, R5 / G0.2–G0.4

| ID | Status | Condition and evidence |
| --- | --- | --- |
| SRC-01 | Verified | Locate browser shell, decomposed renderer, boot/bridge, Python decoder, projection, profile adapter, presentation models and build/test entry points at the inspected revision. |
| SRC-02 | Outstanding | Trace startup, rendering, focus/input, submission, refresh, completion, transitions, persistence and packaging with a path/symbol map. Inspect portable runtime and existing consumer boundaries. |
| CT-01 | Verified | Source shows separate `super_meter.activation_offered`, `MomentumView.enabled`, browser Momentum handling, stable target options and no full initiative field on `BattleView`. Runtime samples remain outstanding. |
| CT-02 | Outstanding | Capture authoritative commands/views covering all battle phases, denial, targeting and status sequences. Confirm accepted/denied behavior and disabled versus enabled-neutral Momentum. |
| CT-03 | Outstanding | Test repeated names/reordering, event identity, bounded log retention, grouped outcomes, ordering, refresh and victory/defeat lifecycle. Trace durable writes independently of playback. |
| CT-04 | Outstanding | Examine current asset-ID registry and state data for actor, move, scene and persistent effects. Document smallest neutral additions where evidence requires them. |
| CT-05 | Owner decision | Coordinate evidenced shared contract changes with owner and engine chat. Record engine disposition, compatibility and authority before shared changes. |

## Environments, actors, animation and VFX · R2, R4 / G0.3, G1–G3

| ID | Status | Condition and evidence |
| --- | --- | --- |
| ENV-01 | Verified | Locate six Approach directories, placement records, environment inventory and handoff. Read-only source check confirms Woodland Road stack/Falling Leaves values and the current route. |
| ENV-02 | Outstanding | Register each required master, clean plate, layer, sheet, mask and placement. Reconcile route variants including the two suppression states and Woodland Rest campfire. Locate local review/gallery/checklist materials or record missing metadata. |
| ENV-03 | Outstanding | Qualify unchanged registration, layer order, one-based frames, opacity, tint, mask, single instances and independent ambient playback. |
| DR-01 | Verified | Locate committed timing documents for Ser Branoc, Azhvielle, Zhaivra Kelyth and Joruun Veyr. |
| DR-02 | Outstanding | Reconcile all four starter move/idle/reaction/defeat/victory needs with actual sheets, pivots, orientation, timing and separate VFX. Record missing artwork and missing integration metadata independently. |
| EN-01 | Verified | Locate timing documents for Goblin, Warrior, Shaman, Elite and Lord, and the independent Battle Standard. Source confirms Lord/Goblin/Warrior final roster. |
| EN-02 | Outstanding | Reconcile each authored enemy move and shareable prop with assets, formation anchors, relative sizes and playback. Exercise repeated archetypes and Lord prop-origin attacks. |
| FX-01 | Outstanding | Qualify idle, approach/return, attacks, VFX/audio impact, reactions, persistent effects, status removal, defeat holds, victory and interruption. Measure correct return anchors and refresh behavior. |
| FX-02 | Outstanding | Demonstrate one-on-one, multi-enemy and staggered four-on-four capacity with readable silhouettes, ground contact, overlap handling and combat corridor clearance. |
| FX-03 | Owner decision | Approve playback revisions and any essential new static HUD asset before generation. Refer genuine art gaps to appropriate workspace. |

## HUD, packaging and platform delivery · R3, R5 / G0.5, G1–G4

| ID | Status | Condition and evidence |
| --- | --- | --- |
| UI-01 | Outstanding | Programmatic HUD and contextual controls support readable compact turn/party displays, current actor, authoritative upcoming order when available, HP/Mana/Super, shared Momentum and four-member capacity. |
| UI-02 | Outstanding | Commands expose actual availability, affordability, stable selectable targets and clear rejection. Cover back/cancel, all inventory stages, item/healing targets, Super and contextual navigation. |
| UI-03 | Outstanding | Provide distinguishable statuses, resource changes, damage/healing, miss/critical and character-specific outcomes. Verify authored semantics and safe focus after state changes. |
| UI-04 | Owner decision | Approve typography, sizing, visual treatment, responsive rules, renderer choice and any essential static artwork exception. |
| PKG-01 | Outstanding | Define asset manifest/dependencies, stable IDs and URLs, derivative policy, scene-scoped loading, early missing-file detection and runtime fallback. Verify built artifacts preserve canonical sources and omit production-unneeded review media. |
| PKG-02 | Outstanding | Measure startup, transfer, texture/decoded memory, responsiveness, cadence, scene transition and repeated-scene cleanup under representative conditions. |
| PLAT-01 | Outstanding | Qualify desktop and mobile layouts, aspect ratio and safe areas, keyboard/mouse/touch, navigation without hover, readable focus and controller-compatible directional foundations. |
| PLAT-02 | Owner decision | Approve device/browser matrix and measured acceptance budgets. Native PC, mobile packaging and eventual PS5 qualification require explicit scope and platform criteria. |

## Integrated gameplay, persistence and release · R2, R5, R6 / G2–G4

| ID | Status | Condition and evidence |
| --- | --- | --- |
| INT-01 | Outstanding | Prove real commands resolve in Python once, resolved outcomes drive playback once, ambiguous actor identities are handled by contract, and refresh or animation interruption does not resend gameplay commands. |
| INT-02 | Outstanding | Exercise actual opening path with all four Drifters, varied encounters, Rest, boss, victory/defeat, checkpoint, Entrance and first Hub arrival. Use scenario shortcuts only as supplemental evidence. |
| SAVE-01 | Outstanding | Qualify New Game, existing profile, checkpoint and durable progression across save/reload. Exercise failure/retry paths as applicable and preserve existing schema, migration and profile semantics. |
| REG-01 | Outstanding | Qualify content, generated manifests, Python and web tests, compilation, built-site Playwright smoke, existing browser campaign and terminal parity. Track graphical regressions and missing/degraded asset behavior. |
| REG-02 | Outstanding | Determine applicable profile-service/PostgreSQL, migration and pinned runtime/semantic parity gates. Record exact candidate SHA and compare to accepted evidence. |
| REL-01 | Outstanding | Merge the exact verified qualified engine SHA into `graphics`, review conflicts and qualify the exact integrated startup-to-first-Hub candidate. Record results and remaining issue dispositions. |
| REL-02 | Owner decision | Accept G0 results and explicitly authorize G1. Authorize subsequent milestones, G4 slice acceptance and any integration to `dungeon` as applicable. Full campaign graphical expansion and commercial release require separate authorization. |
