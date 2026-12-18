# From Dungeon Drifters to 404 Engine: Independent Technical Assessment

**Assessment date:** 2026-12-16 (America/New_York)  
**Primary material:** supplied `DD-Onboarding.zip`, a lightweight rolling export of Dungeon Drifters V1.0.  
**Method:** read-only source, documentation, test, configuration, workflow, portability, browser, and service audit, plus current external research against primary/official documentation.  
**Evidence labels used throughout:** **Verified implementation** means directly observed in the supplied repository or reproduced by local qualification; **Reasonable inference** means strongly supported by architecture and tests but not itself an implemented product feature; **Unverified assumption** means a point that cannot be established from the supplied export; **Proposed future work** means a recommendation, not a statement of current capability.

The supplied export is explicitly asset-light. Its GitHub export workflow removes non-Markdown files under `root/res/`, so missing multimedia in this archive is not evidence that those assets are absent from the full Dungeon Drifters project. The report therefore assesses code and contracts, not the completeness of the production asset pack.

## Executive summary

Dungeon Drifters is already much closer to a reusable engine than a typical game-specific codebase at V1.0. The strongest evidence is not naming or folder structure, but authority separation that already exists in the runtime. Authoritative gameplay lives in Python; browser code consumes projected state and submits commands; `Battle` and the operations modules own combat progression; `GameState` aggregates persistent campaign state; persistence is behind explicit ports; content is authored through typed Python specs and a generated catalog; presentation models and presenters are distinct from terminal and browser renderers; and CI separately qualifies Python gameplay, browser integration, graphics, and the profile service. **Verified implementation.** Repository evidence includes `root/src/app/combat/battle.py`, `root/src/app/combat/battle_operations.py`, `root/src/app/game/game_state.py`, `root/src/app/game/overworld_session.py`, `root/src/app/presentation/`, `root/src/app/persistence/ports.py`, `root/web/python/dd_bridge.py`, `root/web/play/js/`, `root/tools/validate_content.py`, and `.github/workflows/tests.yml`.

The codebase nevertheless contains a large amount of Dungeon Drifters policy in what would become engine packages. Examples include `GameState` properties that name specific floors and settlement states (`floor_two_boss_settlement_pending`, `floor_three_boss_settlement_pending`, `floor_four_boss_settlement_pending`, `floor_five_approach_settlement_pending`, `floor_five_reunion_settlement_pending`), `Drifter` identity terminology throughout player/party/persistence/presentation contracts, route-specific settlement code, authored Hub workflows, signature-weapon progression, and hardwired DD campaign content. **Verified implementation.** This means the correct extraction target is not “everything under `src/app`.” The reusable engine is the subset of ownership rules, operation protocols, immutable result models, state/persistence primitives, content registration machinery, and renderer contracts that can be parameterized without erasing Dungeon Drifters’ domain model.

The best product direction is a **specialized, Python-authoritative, data-driven turn-based RPG engine with headless simulation as its core and pluggable presentation backends**, not a general-purpose 2D engine. **Reasonable inference.** The repository already demonstrates its comparative advantage in rule execution, campaign state, transactional persistence, complex turn-based combat, authored content validation, cross-runtime portability work, and renderer-independent operations. By contrast, it does not yet contain a platform-neutral graphics API, physics, spatial scene editor, general 2D entity system, shader/material pipeline, tilemap system, asset importer graph, or general-purpose animation editor. Pursuing those as parity features with Godot would multiply scope while discarding the most mature differentiators already present. Godot already supplies a broad MIT-licensed 2D/3D engine and export pipeline across desktop, mobile, and web, while SDL provides lower-level cross-platform graphics/input/audio infrastructure. citeturn829508search1turn885253search5

The recommended architecture is therefore modular but deliberately narrow: `404-core` for portable primitives and operation/result contracts; `404-turnbased` for battle orchestration, targeting, effects, initiative, and result streams; `404-rpg` for reusable party/inventory/equipment/progression abstractions that survive the independent-game test; `404-content` for registry/spec validation and build-time catalog generation; `404-persistence` for save-port contracts, envelopes, migrations, and deterministic reconstruction; `404-present` for renderer-neutral view/scene/event models; and backend packages such as `404-render-web` and a future `404-render-sdl`. Dungeon Drifters becomes a consumer package, for example `dd-game`, that supplies DD rules, route policies, authored content, story, terminology, assets, and compatibility migrations. **Proposed future work.** The extraction must remain incremental and compatibility-first, with import shims or re-export layers where needed.

The graphics priority should be to **extract a platform-neutral scene/animation description before extracting a “desktop graphics engine.”** **Proposed future work.** The current graphical client is reusable in behavior and layout logic, but it is not platform-independent: production renderers construct DOM nodes directly, use `window`, `document`, CSS, HTML media, `requestAnimationFrame`, fullscreen APIs, `navigator.getGamepads`, and Pyodide loaded from JavaScript. `web/play/woodland/projection.mjs` is notably more portable because it performs scene projection, layout, route planning, move/target derivation, and ordered-batch transformation without owning DOM rendering. That module is a strong seed for a renderer-neutral visual domain. `web/play/woodland/scene.mjs`, by contrast, is a DOM renderer that creates layers and drives animation with `requestAnimationFrame`. A native backend should consume the same scene/event data, not reproduce gameplay rules.

For desktop, the lowest-risk genuine-native path is **CPython plus an SDL-family backend**, initially evaluated through pygame-ce or direct SDL bindings, packaged per operating system. SDL3 officially supports Windows, macOS, Linux, iOS, and Android and exposes low-level graphics, audio, keyboard, mouse, and controller access under the zlib license. pygame-ce sits on SDL and provides a Python-facing 2D API, while PyInstaller can produce self-contained bundles but must build separately for each target OS. citeturn885253search5turn358430search13turn358430search1 This route preserves one authoritative Python gameplay implementation. The alternative of Electron or Tauri can ship the existing web renderer faster, but it remains a webview/Chromium architecture, not a native graphics engine: Electron embeds Chromium and Node, and Tauri renders HTML/CSS/JS in a system WebView. citeturn358430search21turn358430search32turn358430search42 That can be a valid transitional desktop packaging experiment, but it should not be mislabeled as renderer independence.

Python should remain authoritative. **Recommended, based on verified implementation plus external evidence.** The project has already invested in CPython, Pyodide, and a MicroPython compatibility layer. Pyodide is CPython compiled to WebAssembly/Emscripten with a JavaScript↔Python FFI, matching the current browser architecture well. citeturn885253search1 CPython officially supports embedding in a C/C++ host if a later native shell needs tighter integration. citeturn885253search0 MicroPython remains valuable as a portability pressure test, but its documented standard-library subsets and behavioral differences make it a compatibility target rather than the primary desktop/mobile runtime. citeturn885253search3turn885253search4 No evidence in the supplied code justifies a gameplay rewrite in Rust, C++, C#, or GDScript. Selective native acceleration should be triggered only by measured hot spots.

The single most important acceptance test for 404 Engine is an original small game, not a renamed Dungeon Drifters demo. **Proposed future work.** It should live outside the DD package, depend only on published 404 Engine packages, define its own characters, enemy taxonomy, route/encounter data, content IDs, save namespace, and presentation skin, and run the same gameplay core under at least headless CPython and one graphical backend. If this cannot be done without importing `dd_game`, referring to `Drifter`, `Hub`, or DD route identities, or modifying engine internals, extraction is incomplete.

## Current architecture map, reusability, and DD coupling

The supplied repository contains 394 Python files under `root/src/app`, 262 Python test modules under `root/tests`, seven pytest modules under `root/web_tests`, and 15 production JavaScript/ES module files under `root/web/play/js` and `root/web/play/woodland`. `pytest --collect-only` discovered 3,226 tests in the root suite. A focused qualification set covering runtime compatibility, runtime qualification, battle operations, overworld presentation, save contracts, and content tooling passed locally at **132/132**. A full root run was attempted twice but exceeded the execution window after reaching approximately 8 percent, so this report does **not** claim a fresh complete 3,226-test pass. **Verified implementation / verified local observation.** The repository’s own CI workflow is broader: Python 3.14, authored-content validation, root pytest, web pytest, compileall, browser build and Playwright smoke, a separate Graphics job, and a PostgreSQL profile-service job with Alembic migration checks.

The authored-content validator ran successfully on the supplied export and reported **30 enemies, 4 weapons, 4 Drifters, 75 encounters, 7 routes, and 3 recruitment events**. **Verified implementation.** `docs/CONTENT_AUTHORING.md` defines scaffoldable package types for enemies, weapons, Drifters, encounters, routes, and recruitment events. The generated `src/app/content/_generated_catalog.py` is explicitly treated as build output; runtime lookup is centralized in `src/app/content/catalog.py`. Stable content IDs and persistence keys are treated as save compatibility contracts. The current runtime schema is `STATE_SCHEMA_VERSION = 29`, the disk schema is `DISK_SCHEMA_VERSION = 31`, and the save envelope version is `1` (`root/src/app/snapshot.py:6`, `root/src/app/persistence/save_document_schema.py:7-32`, `root/src/app/persistence/envelope.py:41`).

```mermaid
flowchart TD
    A[Authored DD content<br/>Python specs/packages] --> B[Generated catalog<br/>and typed registries]
    B --> C[Game/domain services<br/>party, progression, inventory, route, hub]
    C --> D[Authoritative aggregates<br/>GameState / PartyState / PlayerState]
    D --> E[Operations orchestration<br/>OverworldSession / Battle / operation modules]
    E --> F[Renderer-neutral presenters<br/>and projections]
    F --> G[Terminal adapters]
    F --> H[Browser bridge]
    H --> I[Pyodide CPython/WASM]
    H --> J[DOM/CSS/JS graphical client]
    D --> K[SaveCoordinator / SavePort]
    K --> L[Browser local profile store]
    K --> M[Remote profile client/service]
```

**Gameplay and subsystem ownership.** `GameState` is the persistent root aggregate and owns references to `PlayerState`, `StoryState`, `WorldState`, `OverworldState`, `PartyState`, and `ExpeditionState` (`root/src/app/game/game_state.py:13-28`). It can clone and reconstruct persistent parts (`game_state.py:144-204`). `Battle` owns turn/battle lifecycle, party and enemy membership, RNG dependency, `CombatState`, `CombatResolver`, presentation session, and inventory-action resolver (`root/src/app/combat/battle.py:64-189`). It already accepts injected `rng`, resolver, presenter, and presentation session. This is a real engine-oriented seam, not a hypothetical abstraction. **Verified implementation.** The battle still constrains encounters to one-to-four enemies (`battle.py:191-213`) and relies on `PlayerState` and DD-oriented party terminology, so it is reusable for a similar turn-based RPG before it is reusable for arbitrary turn-based games.

**Renderer-independent operations.** The operations architecture is one of the strongest extraction assets. `battle_operations.py` defines immutable value models such as `CombatantInstance`, `BattleIntentOffer`, `BattleEligibility`, and `BattleIntentResult`, plus `get_battle_eligibility`, stable instance mapping, `action_offers`, and `submit_battle_intent`/`execute_battle_intent` (`root/src/app/combat/battle_operations.py:11-223, 271-735`). `docs/current/operations-architecture-roadmap.md` states that O0-O9 are accepted/closed and that the engine operation surface is ready for graphical integration, while explicitly preserving existing authorities and rejecting a universal operation registry or second state store. **Verified implementation.** The same roadmap records the intended contract categories: query, preview, execute, advance, settlement, persistence, and structured result. This should be treated as the nucleus of 404 Engine’s public API rather than replaced with a new generic service layer.

**Presentation boundary.** `BattlePresenter` and `OverworldPresenter` build renderer-neutral view models. The browser bridge projects Python objects into plain browser values via `app.browser.projection.project`; commands are translated separately in `app.browser.commands.command_to_input`. `web/python/dd_bridge.py` owns a `BrowserRuntime`, creates/loads games, exposes `current_view`, `combat_eligibility`, `combat_result_batch`, and turns JSON-like commands into authoritative Python operations (`dd_bridge.py:41-224`). **Verified implementation.** This is already a client-adapter architecture. It is the main reason extraction can be incremental rather than a rewrite.

**Persistence.** `root/src/app/persistence/ports.py` defines `ProfileStore` and `SavePort` protocols, while `SaveCoordinator` composes profile storage, envelope validation, save document reconstruction, conflict handling, and load/save behavior. The browser bridge supplies a `BrowserLocalProfileStore` and wraps it in `SaveCoordinator`; a separate `services/profile_api` contains FastAPI, SQLAlchemy, PostgreSQL, Alembic migrations, profile revisions, identity, and entitlement models. **Verified implementation.** Persistence is therefore already separable at the infrastructure boundary. What remains DD-specific is the save-document schema and reconstruction model, which knows DD state types and historical content identities. The engine should own the protocol, envelope/version framework, migration mechanism, and transaction semantics; DD should own DD schema fields and DD migrations.

**Portable runtime boundary.** The repository contains `root/portability/micropython/` compatibility modules for dataclasses, `StrEnum`, typing, UUID, regex behavior, keyword handling, and collections ABC behavior, plus dedicated portability tests and a long-running qualification record in `docs/probe.md`. **Verified implementation.** This is unusually strong evidence that core gameplay has been kept free of many CPython-only conveniences. It also shows a cost: some portable behavior is maintained through custom standard-library overlays. 404 Engine should preserve this portability discipline in core packages but avoid promising MicroPython as a fully supported consumer runtime until an independent game and the extracted packages pass the same matrix.

**DD-specific coupling inventory.** The largest extraction issue is not code quality but domain saturation.

| Area | Reusable asset already present | DD-specific coupling that must stay outside the engine or become a narrow extension point | Evidence/status |
|---|---|---|---|
| Combat orchestration | Battle lifecycle, resolver injection, eligibility, intent/result models, targeting helpers, status/effect modules | `PlayerState` assumptions, max-four-enemy limit, DD move/status semantics, Momentum/Super concepts | **Verified implementation**: `combat/` and `battle_operations.py` |
| Campaign aggregate | Aggregate ownership, cloning, snapshots | floor-specific settlement properties, Drifter identity, route progression semantics | **Verified implementation**: `game_state.py:13-28, 83-127` |
| Party/inventory | shared inventory, equipment instances, active party, run rewards | fixed Drifter identity and DD roster/recruitment rules, Hub/outing phases | **Verified implementation**: `party_state.py`, `party_operations.py` |
| Progression | advancement state, stats, resource models, scaling modules | DD advancement content, signature weapons, crafting professions, authored costs | **Verified implementation**: `player/`, `game/weapon_progression.py`, content specs |
| Content | typed specs, validation, generated catalog, factories, stable IDs | current schemas use DD nouns and specific domains; Python package authoring is not yet engine-neutral | **Verified implementation**: `content/`, `tools/validate_content.py` |
| Route/overworld | route specs, cursor/state, launch/settlement operations | Floor I-V policies, Hub transactions, settlement fallback differences | **Verified implementation**: `route_run_policy.py`, `overworld_route_settlement.py`, `overworld_session.py` |
| Persistence | ports, coordinator, envelope, migrations | save document is DD state schema; historical DD IDs are compatibility requirements | **Verified implementation**: `persistence/` |
| Presentation | presenter/view split, plain projection, browser/terminal clients | many view models and labels assume Drifters, Hub, routes, DD inventory/progression screens | **Verified implementation**: `presentation/`, `ui/`, browser renderers |
| Browser graphics | scene projection, battle playback mapping, controller polling, graphical qualification | DOM construction, CSS layout, HTML audio/fullscreen, browser event model, DD sprites/scenes | **Verified implementation**: `web/play/` |
| Profile service | independent API/service process, migrations, revisioned profile storage | schema/semantics are currently DD product service, not required for engine MVP | **Verified implementation**: `services/profile_api/` |

The key conclusion is that there is no justification for a wholesale “domain neutralization” pass. **Recommended, reasonable inference.** Renaming `Drifter` to `Actor` everywhere, replacing every enum with generic dictionaries, or creating a universal plugin/event bus would generate churn without proving reuse. The engine boundary should be established by the independent-game acceptance test. If a DD concept is useful to both DD and the second game, move or generalize it. If not, keep it in `dd-game`.

## Defining 404 Engine and the extraction architecture

Five plausible engine identities were evaluated against the supplied implementation.

| Candidate identity | Fit with current code | Differentiation | Missing pieces | Assessment |
|---|---:|---|---|---|
| Headless RPG simulation engine | Very high | Python-authoritative simulation, deterministic testability, portable runtime, strong persistence/content validation | public package/API surface, generic game definition, independent sample | **Recommended core identity** |
| Specialized turn-based game engine | High | complete-intent combat operations, ordered results, target/phase ownership, renderer independence | generalize DD-only combat vocabulary only where second game requires it | **Recommended engine layer** |
| Data-driven RPG development framework | High | typed content, scaffolding, generated catalog, validators, save compatibility | project templates, asset manifest, docs, external package boundaries | **Recommended developer-facing identity** |
| Multiplatform 2D engine | Medium-low today | existing browser graphics and runtime portability | platform-neutral rendering API, scene graph, native backend, asset/audio pipeline, packaging | **Future capability, not primary identity** |
| General-purpose game engine | Low | little advantage over mature engines | physics, general scene/entity system, editor, shaders/materials, 3D, broad platform toolchain | **Not recommended** |

The strongest market and technical proposition is: **404 Engine is a Python-authoritative framework for content-heavy, turn-based 2D RPGs that can run headlessly and drive multiple presentation backends.** **Reasonable inference.** Target developers are Python-comfortable indie developers, simulation-heavy RPG designers, educators/prototypers who value inspectable rules, and teams that want one gameplay implementation shared by terminal/test, browser, and desktop clients. Suitable non-DD use cases include tactical party battlers, roguelite expedition games, menu-driven JRPG-style combat, narrative RPGs with persistent progression, card/ability battlers with deterministic operation logs, and server-side simulation/testing of turn-based game rules.

The architectural goal should be **dependency inversion at the product boundary**, not maximal abstraction. A proposed package layout is:

```text
404-engine/
  packages/
    engine-core/          # immutable IDs/results, RNG protocol, revisions, snapshots
    engine-turnbased/     # battle orchestration, intents, targeting, ordered result stream
    engine-rpg/           # optional reusable party/inventory/equipment/progression concepts
    engine-content/       # spec protocols, registry, validation, generated/static catalog tools
    engine-persistence/   # SavePort, envelope, migration interfaces, reconstruction hooks
    engine-presentation/  # renderer-neutral view/scene/animation/input action models
    render-web/           # current browser adapter, Pyodide bridge, DOM implementation
    render-sdl/           # future native desktop backend
    tools-cli/            # create/validate/package/test commands
  examples/
    minimal-arena/        # original non-DD acceptance game

dungeon-drifters/
  dd_game/
    rules/                # DD campaign rules and route policies
    content/              # Drifters, enemies, encounters, routes, story, vendors
    persistence/          # DD save schema and migrations
    presentation/         # DD-specific view composition and labels
    assets/               # production asset manifest/assets
  clients/
    classic/
    web/
    desktop/
```

**Proposed future work.** This may be a multi-package monorepo at first. Independent repositories are not necessary until release cadence or ownership actually diverges. Keeping engine and DD in one repository during early extraction makes atomic refactors and regression qualification easier. Publishable packages can still have strict dependency directions without separate Git repositories.

```mermaid
flowchart LR
    DD[dd_game] --> RPG[engine-rpg]
    DD --> TB[engine-turnbased]
    DD --> CNT[engine-content]
    DD --> PER[engine-persistence]
    DD --> PRE[engine-presentation]
    RPG --> CORE[engine-core]
    TB --> CORE
    CNT --> CORE
    PER --> CORE
    PRE --> CORE
    WEB[render-web] --> PRE
    WEB --> CORE
    SDL[render-sdl] --> PRE
    SDL --> CORE
    SAMPLE[minimal-arena] --> TB
    SAMPLE --> CNT
    SAMPLE --> PER
    SAMPLE --> PRE
```

**Public interfaces.** The current operations roadmap already points to the right shape. Preserve explicit command/query operations rather than exposing mutable state. A public `EngineSession` or similarly small composition root may expose `query()`, `preview()`, `execute()`, `advance()`, `settle()`, and snapshot/save hooks, but it should delegate to existing authoritative owners. **Proposed future work.** Battle clients should submit complete intents containing stable actor/action/target identifiers and an expected revision. Queries should return immutable eligibility/offers and renderer-neutral state projections. The operation result should carry acceptance/rejection, ordered gameplay events, state revision, and optional settlement/persistence outcome. The existing `BattleIntentResult`, `BattleEligibility`, and result-batch concepts should be reused instead of introducing a second parallel command model.

**Extension mechanisms.** Start with Python protocols/callables and registries. **Proposed future work.** Suitable extension seams are: RNG provider; content registry; encounter factory; effect/status handlers; route lifecycle policy; save codec/migration registry; presentation projection; asset resolver; and platform services such as storage, logging, controller mapping, and Steam achievements. Avoid a universal plugin manager until third-party packages actually need discovery/versioning. Avoid reflection-heavy event buses for authoritative gameplay because they make ordering, determinism, and portability harder to reason about.

**Minimal abstractions only.** The following abstractions are justified now: stable IDs, operation inputs/results, state revision, RNG injection, persistence port, content registry, renderer-neutral scene/event description, and platform input actions. **Reasonable inference.** The following are premature: generic ECS, dependency injection container, cross-process microservice gameplay API, universal scripting language, general asset database, visual node editor, hot-reload framework, and generalized physics. None solves an observed DD-to-engine extraction dependency.

**Incremental migration rule.** Dungeon Drifters remains the behavior oracle. **Proposed future work.** For each extraction, move one authority behind a package boundary, keep old import paths as compatibility re-exports when practical, run characterization and regression tests, then migrate browser/terminal callers. Do not change save IDs, RNG consumption order, target legality, reward settlement, or route durability in the same change as package extraction.

## Graphics, desktop distribution, and runtime/language strategy

The graphical frontend contains two different kinds of reusable code that should not be conflated. **Verified implementation.** `web/play/woodland/projection.mjs` is mostly a pure visual projection module: it defines scene dimensions, maps eligibility/view data to scene state, computes actor layouts, plans melee routes, resolves positions on routes, derives move/target choices, orders result batches, and formats event text. This is close to portable presentation logic. In contrast, `web/play/woodland/scene.mjs` constructs DOM elements, manages image layers, and drives frames with `requestAnimationFrame`; `battle.mjs` creates buttons and DOM nodes, reads `window.matchMedia`, listens to keyboard/focus events, polls `navigator.getGamepads`, and schedules gamepad loops with `requestAnimationFrame`. The broader `pyd4_*_renderer.js` modules directly call `document.createElement`, attach listeners, create `<img>` nodes, and manipulate page containers. `pyd4_audio.js` controls an HTML audio element; `pyd4_viewport.js` uses DOM fullscreen and orientation APIs.

The Python/browser coupling is similarly explicit. `web/play/index.html` loads Pyodide from jsDelivr, while `pyd4_runtime.js` calls `loadPyodide`, fetches `game/dd_runtime.zip`, writes it into the Pyodide filesystem, fetches `dd_bridge.py` and `boot.py`, and executes the Python boot script. **Verified implementation.** This is a good browser architecture because Pyodide is specifically a CPython distribution for browser/Node WebAssembly and provides a robust JS↔Python FFI. citeturn885253search1 It is not a desktop graphics abstraction.

A platform-neutral visual contract should be extracted at the **scene/event layer**, for example:

```text
SceneFrame
  viewport: logical width/height
  layers: ordered SceneLayer[]
  actors: ActorVisual[]
  ui_regions: UIRegion[]

ActorVisual
  visual_id
  asset_id
  position
  facing
  pose
  frame_or_clip
  depth
  status_overlays

PlaybackEvent
  sequence
  kind          # move, impact, projectile, status, resource, camera, text
  actor_id
  target_ids
  visual_cue_id
  timing_hint
  payload
```

**Proposed future work.** Gameplay continues to emit authoritative ordered result events. A presentation mapper converts those events to visual cues. Web and SDL backends independently render the same scene/playback contract. Animation cancellation or frame skipping must never change gameplay completion or persistence, consistent with the repository’s existing operations-architecture direction.

**Input abstraction.** The browser currently mixes semantic commands with device events. The portable layer should standardize a small action vocabulary such as `navigate_up/down/left/right`, `accept`, `cancel`, `menu`, `inspect`, `pointer_move`, `pointer_primary`, and optional analog axes. **Proposed future work.** Backends map keyboard, mouse, touch, and controller signals into these actions. Game-specific command translation remains above the device layer. SDL already provides keyboard, mouse, joystick/controller, and graphics access across major desktop/mobile platforms. citeturn885253search5 The existing browser gamepad behavior can remain as a web backend implementation.

**Native desktop options.**

| Approach | Genuine native rendering? | Reuse of current frontend | Python authority | Portability/distribution | Main risk | Recommendation |
|---|---|---:|---:|---|---|---|
| CPython + pygame-ce/SDL | Yes | medium: reuse projections/contracts, rewrite renderer | Excellent | strong on Win/macOS/Linux; SDL also supports mobile | native renderer work, packaging/assets/font/audio differences | **Preferred native PoC** |
| CPython host + direct SDL3/C/C++ shell | Yes | medium-low | Excellent through embedding/FFI | excellent control; highest engineering cost | C/C++ host complexity and ABI/build matrix | **Later optimization/console bridge option** |
| Electron + existing web client + Python sidecar/Pyodide | No, Chromium renderer | very high | Good, but runtime integration choice matters | Win/macOS/Linux mature | large runtime, duplicates browser stack, still web rendering | **Fast packaging experiment only** |
| Tauri + existing web client | No, system WebView | very high | Good with sidecar or embedded strategy | Win/macOS/Linux and mobile tooling | WebView variation, Rust bridge, still browser presentation | **Lean hybrid experiment, not native-engine proof** |
| Godot frontend calling Python engine | Godot-native renderer | low-medium | Possible via process/extension bridge | broad export ecosystem | two-engine integration, Python embedding not first-class, console path still vendor-specific | **Research fallback, not first choice** |
| Kivy | Yes-ish cross-platform application UI/OpenGL stack | low | Excellent | desktop + Android/iOS packaging documented | UI paradigm mismatch with current scene/playback code; less game-specific tooling | **Useful mobile PoC alternative** |

pygame-ce is built on SDL and exposes SDL-oriented graphics/input from Python. citeturn358430search13turn358430search16 SDL3 itself officially supports Windows, macOS, Linux, iOS, and Android and is zlib-licensed. citeturn885253search5 PyInstaller can bundle Python applications with the interpreter and dependencies, but its outputs are OS-specific and should be built on each target OS; one-folder bundles are easier to diagnose than one-file bundles. citeturn358430search0turn358430search1 Kivy documents Android AAB/APK packaging through python-for-android/Buildozer and supports desktop, Android, and iOS packaging paths, making it evidence that CPython-family mobile distribution is feasible, though not automatically appropriate for DD’s renderer. citeturn829508search6turn829508search8

**Steam readiness.** The repository is not yet Steam-ready as an independently packaged desktop product because the supplied project has no desktop executable build, Steamworks integration, depot configuration, native save location policy, achievements, controller qualification matrix, or per-OS signing/notarization pipeline. **Verified absence in supplied export, not a claim about private/unseen work.** SteamPipe itself accepts separate Windows, macOS, and Linux launch options and depots/builds, so the critical prerequisite is a stable per-OS packaged build rather than a particular engine. citeturn829508search9 A minimal Steam readiness gate is: packaged Windows/Linux/macOS builds; deterministic save path and migration behavior; clean start/quit/relaunch; controller navigation; fullscreen/window persistence; crash-safe save handling; version display; build-number injection; and automated smoke tests against packaged artifacts. Steamworks API features can come after basic distribution.

**Platform path.** Windows, Linux, and macOS are credible first native targets because CPython, SDL, and packaging tools support them. **Reasonable inference supported by external docs.** Android is a second-stage target: SDL supports Android, Kivy/python-for-android shows a Python packaging path, but DD’s exact dependencies and native renderer must be qualified on real devices. citeturn885253search5turn829508search6 iOS is possible in principle through SDL/Kivy-style toolchains, but Apple toolchain/code-signing constraints require separate qualification. Consoles are a research gap, not a current capability. Godot’s own documentation notes that open-source engines cannot simply provide open console exports because console SDK licensing is proprietary; console work remains platform-holder and middleware dependent. citeturn829508search2 404 Engine should therefore define a host/runtime boundary that could support a console-specific native shell later, but should not advertise console support before a qualified port exists.

**Runtime/language recommendation.** Preserve Python as authoritative, extend the host/runtime matrix, and only selectively evolve hot paths. **Recommended.** CPython remains the reference runtime for desktop/tools/tests. Pyodide remains the browser runtime because it runs CPython on WebAssembly and is already integrated. citeturn885253search1 MicroPython remains a portability/constrained-runtime qualification target, not the reference runtime, because its standard library is deliberately subsetted and documented behavior can differ from CPython. citeturn885253search3turn885253search4 If a future SDL/C++ shell is desirable, CPython’s official embedding API is specifically designed for hosting Python inside another application. citeturn885253search0 Native extensions or C/Rust acceleration should be introduced only after benchmarks identify a bottleneck, with a pure-Python reference path preserved where browser/MicroPython portability matters.

Determinism should be strengthened by using explicit RNG instances and recording seeds/state where a reproducible simulation contract is desired. Python’s `random` documentation states that seeded `Random` instances can reproduce sequences, while also warning that some algorithms/seeding details may change across Python versions; the `random()` method’s sequence is the compatibility-guaranteed core under a compatible seeder. citeturn198397search8 **Proposed future work.** For cross-runtime, cross-version replay guarantees, 404 Engine should eventually define its own small PRNG protocol and either pin an algorithm or serialize authoritative random decisions. Do not assume today’s injected `random` objects alone guarantee byte-for-byte replay across CPython, Pyodide, and MicroPython versions.

## Developer experience, testing, reliability, and distribution

A second developer should not need to understand Dungeon Drifters’ internal campaign to start a 404 Engine game. The minimum viable developer experience should therefore be CLI-first and file-based. **Proposed future work.** A command such as `404 new my-game` should create a Python package, a game manifest, one character/archetype, one enemy, one encounter, one route/scene, one save namespace, and a headless test. `404 validate` should run content/schema validation. `404 run --headless` should execute a deterministic sample encounter; `404 run --web` and `404 run --desktop` should launch qualified backends when installed. `404 package <target>` should delegate to backend-specific packaging rather than hiding platform toolchains behind a false universal command.

The existing DD content system is a strong starting point. **Verified implementation.** Scaffolding already creates packages/tests and refreshes the generated catalog; `validate_content` checks package exports, catalog freshness, identity uniqueness, references, factories, authored move compatibility, equipment/vendor/discovery contracts, and save reconstruction. For 404 Engine, the validator should move from “knows every DD content domain” to a registry of validators supplied by engine modules and the game package. The core authoring contract should preserve stable IDs and explicit compatibility rules.

**Essential tooling for MVP:** project template, content scaffolding, validator, asset manifest validator, deterministic headless runner, structured state/operation inspector, test helpers/fixtures, save migration checker, web/native package commands, API docs, and two examples. **Proposed future work.** An asset manifest should map logical IDs to files plus metadata such as dimensions, frame layout, animation clips, audio category, and fallback behavior. The renderer should consume logical asset IDs, not DD paths. The current `presentation/visual_assets.py` and browser scene catalog/build process can inform this design.

**Optional tooling, deliberately deferred:** graphical scene editor, timeline editor, node graph, visual content database, WYSIWYG RPG editor, and integrated IDE. **Proposed future work.** These are only justified after the text/CLI format proves stable. Ren'Py is a useful specialized-engine precedent: it succeeds by targeting a narrow authoring domain with a scripting model and distribution tooling rather than competing feature-for-feature with general engines; the current official release supports desktop and mobile platforms and provides a WebAssembly web target in beta. citeturn198397search0turn198397search1 The lesson for 404 Engine is specialization plus strong workflow, not imitation of Ren'Py’s visual-novel model.

**Testing split.** The current 3,226-test collection should be partitioned by ownership only after package boundaries exist. **Proposed future work.** Engine-level tests should cover generic operation legality, state revisions, RNG behavior, snapshots, persistence ports, migration framework, content registry validation, scene/event schema, and backend conformance. DD tests should keep all balance, authored encounters, Drifter abilities, route policies, Hub behavior, DD persistence migrations, and campaign regression tests. Shared conformance suites should be importable by every backend/runtime.

The existing CI design is already aligned with independent distribution. **Verified implementation.** `.github/workflows/tests.yml` has independent Tests, Graphics, and Profile Service jobs. Graphics builds the browser distribution, starts a server, runs Playwright graphical tests, and uploads qualification artifacts even on failure. The profile-service job provisions PostgreSQL, runs service/client integration tests, compiles sources, migrates from zero, and runs `alembic check`. This is a better foundation than collapsing qualification into one all-or-nothing job.

**Recommended qualification matrix:**

| Contract | Reference qualification | Cross-platform/backend qualification |
|---|---|---|
| Gameplay operations | CPython pinned version | Pyodide, qualified MicroPython profile, future embedded CPython host |
| Deterministic fixtures | fixed RNG provider + golden event/state snapshots | identical semantic results, with explicit allowed serialization differences |
| Public API | engine unit tests + type/protocol checks | downstream sample game built against released package |
| Persistence | round-trip + migration chain from every supported schema | packaged-app save locations and upgrade tests per OS |
| Web renderer | Playwright behavior/pixel/DOM/perf diagnostics | Chromium plus selected Firefox/WebKit checks where practical |
| Native renderer | headless scene-contract tests + SDL integration | Windows/macOS/Linux packaged smoke, controller/input matrix |
| Content | schema/registry validation and generated catalog freshness | sample/DD packages validated independently |
| Performance | benchmark representative combat/route/save workloads | CPU time, peak RSS/heap, startup time, package size per target |

**Proposed future work.** Public API compatibility should be versioned independently from DD game versions. Python packaging tooling requires PEP 440-compatible public versions; semantic-style `major.minor.patch` can be used where major means intentionally incompatible public engine API. citeturn198397search9 Start with one engine release train even if internal packages are separate. Independent component releases should wait until a consumer demonstrably needs to upgrade one component without the others, because early multi-version matrices create maintenance overhead.

**Rolling export assessment.** `.github/workflows/onboarding-export.yml` is a good seed for an engine source distribution pipeline because it builds an exact-SHA archive, guards against stale runs, strips heavy assets deterministically, validates required contents, checks corruption, and publishes a rolling prerelease. **Verified implementation.** It is not yet an engine release mechanism because it exports the whole DD-oriented source/documentation/test tree and uses a moving prerelease tag. A future engine release should instead build versioned wheels/source distributions, backend artifacts, API docs, SBOM/license notices, and sample projects, while retaining an exact-SHA source archive for auditability.

## Comparative technology analysis and development sequences

The external comparison supports specialization and a layered graphics strategy rather than a rewrite.

| Technology | Architecture lesson for 404 Engine | Portability | License/maintenance consideration | Fit |
|---|---|---|---|---|
| Godot 4.x | mature general engine with broad 2D/3D editor/export stack; demonstrates the scope 404 should avoid duplicating | desktop, Android, iOS exports, web; console exports require licensed third parties/SDK access | MIT engine, large independent ecosystem | benchmark/complement, not replacement unless 404 abandons Python-authoritative premise citeturn829508search1turn829508search2 |
| SDL3 | thin cross-platform native substrate for graphics/input/audio/controller | Windows, macOS, Linux, iOS, Android, others | zlib, C API, long-lived low-level abstraction | strongest native backend foundation citeturn885253search5 |
| pygame-ce | Python-native 2D programming over SDL; lowers PoC cost | strongest on desktop; platform support follows Python/SDL packaging realities | community project, Python API, less engine/editor machinery | best first native renderer experiment citeturn358430search13turn358430search16 |
| Pyodide | CPython in WebAssembly with JS↔Python FFI | modern browsers/Node | preserves Python gameplay authority, browser main-thread performance needs care | keep for web citeturn885253search1turn885253search2 |
| Electron | Chromium + Node packaged desktop web app | Windows/macOS/Linux | heavy but predictable bundled browser | fastest web-wrapper path, not native renderer citeturn358430search21 |
| Tauri | system WebView + Rust host | desktop and mobile tooling | smaller host, WebView differences by OS | lean hybrid wrapper, not renderer independence citeturn358430search32turn358430search42 |
| Kivy/python-for-Android | Python-first app framework and mobile packaging path | desktop, Android, iOS | separate UI model/toolchain | useful evidence/alternative for mobile PoC citeturn829508search6turn829508search8 |
| Ren'Py | specialized engine value comes from narrow domain + authoring + packaging, not maximal generality | desktop, Android, iOS, beta web in current release | mostly MIT with LGPL/other bundled dependency obligations | strategic precedent for a specialized Python engine citeturn198397search0turn198397search5 |

Three requested sequences plus a fourth validation-led option were compared.

| Sequence | Benefits | Risks | Effort profile | Effect on ongoing DD | Smallest meaningful proof |
|---|---|---|---|---|---|
| **Gameplay engine first** | establishes product boundary early; unlocks independent game; clarifies API ownership | can postpone graphics lessons; risk of abstracting only from DD without second renderer/game | medium-high architecture, low graphics initially | low visual disruption, moderate import/package churn | package combat + state ops, then build a text/headless original arena game |
| **Desktop graphics first** | visible product milestone; early Steam/package learning; tests scene abstraction | can accidentally clone DOM behavior in native code while engine remains DD-bound | high renderer/platform effort | browser can remain unchanged, but two presentation stacks appear quickly | render one existing DD battle scene from a renderer-neutral event/scene fixture in SDL |
| **Incremental shared boundaries** | continuously proves both engine and presentation seams; minimizes big-bang move | coordination complexity; requires strict scope control | medium sustained effort | best preservation of playable DD | extract one operations slice + scene schema, run it in DD web and a tiny native viewer |
| **Validation-led “second game first”** | strongest anti-overgeneralization test; exposes real DD coupling immediately | sample may be blocked by packaging debt; can create temporary adapters | medium | minimal DD change until concrete reuse seam is known | build a 15-minute original game by importing existing modules, document every DD dependency, then extract only blockers |

The preferred sequence is **incremental shared boundaries with a validation-led second game as the forcing function**. **Recommendation, reasonable inference.** Gameplay-first alone risks creating an elegant API that still encodes `Drifter`, Hub, and DD route assumptions. Graphics-first alone risks building a second renderer against DD-specific presentation structures and calling it an engine. The combined approach forces each extracted contract to satisfy two consumers: Dungeon Drifters and a tiny independent game, while one graphical slice proves backend neutrality.

```mermaid
gantt
    title Recommended phased sequence (indicative, not a delivery commitment)
    dateFormat  YYYY-MM-DD
    axisFormat  %b %Y
    section Boundary proof
    Package map + public API inventory           :a1, 2027-01-01, 21d
    Independent headless mini-game spike         :a2, after a1, 28d
    section Core extraction
    Extract core/turnbased/content seams          :b1, after a2, 42d
    Persistence hooks + compatibility shims       :b2, after b1, 28d
    section Presentation
    Renderer-neutral scene/event contract         :c1, 2027-02-15, 35d
    SDL desktop vertical slice                     :c2, after c1, 42d
    section Productization
    CLI/templates/docs + package releases          :d1, after b2, 42d
    Packaged Win/Linux/macOS qualification         :d2, after c2, 42d
    section Validation
    Original game on web + desktop backend         :e1, after d1, 35d
```

The dates above are **unverified assumptions used only to express sequencing**. They are not schedules or estimates based on team velocity. The dependency ordering matters more than the calendar.

**Phase A, inventory and freeze. Proposed future work.** Define the DD V1.0 behavioral compatibility baseline, public operation candidates, persistence compatibility guarantees, package dependency rules, and the first non-DD sample concept. Record which imports are allowed across proposed boundaries. Add architecture tests that fail on forbidden reverse dependencies before moving code.

**Phase B, second-game spike without large refactor. Proposed future work.** Create `minimal-arena` outside DD using the smallest reusable subset of current battle/content/state modules. Temporary adapters are allowed. Every import or constructor argument that requires DD identity/content becomes an extraction issue. Success is a headless playable loop and save/load that contains no DD content.

**Phase C, extract core/turn-based/content packages. Proposed future work.** Move stable ID/value/result protocols, battle operations, content registry mechanics, and portable primitives behind package boundaries. Keep DD compatibility re-exports. Do not move DD progression or route systems unless the sample game proves they are reusable.

**Phase D, persistence split. Proposed future work.** Put `SavePort`, coordinator/envelope machinery, migration interfaces, and reconstruction hooks into engine persistence. DD supplies its schema codec and migrations. The independent game supplies a different save namespace/schema. Prove migration and corruption behavior with both.

**Phase E, renderer-neutral visual contract and native PoC. Proposed future work.** Extract the pure portions of `woodland/projection.mjs` conceptually into a shared schema. Make the web renderer consume that schema without losing current browser behavior. Build an SDL/pygame-ce viewer that renders one route scene and one complete battle playback batch from recorded fixtures, then connect it live to the Python engine.

**Phase F, developer productization. Proposed future work.** Add project templates, CLI, validators, asset manifest, packaged docs, sample games, versioned engine distributions, and downstream compatibility tests. Only here should “404 Engine” be treated as an independently consumable developer product.

**Phase G, platform qualification. Proposed future work.** Produce Windows/Linux/macOS desktop builds and package-level CI. Then investigate Android with an explicit runtime/backend spike. Defer console work until a platform-holder/porting path and SDK constraints are known.

## Risks, unresolved questions, acceptance criteria, and sources

The main risks are extraction-induced behavior change, hidden DD semantics in apparently generic types, renderer-contract overdesign, cross-runtime divergence, persistence compatibility damage, and platform packaging complexity. These are manageable because the repository already has unusually strong characterization and qualification infrastructure.

| Risk | Likelihood | Impact | Evidence/mitigation |
|---|---:|---:|---|
| Moving code changes DD behavior or RNG order | Medium | High | preserve exact characterization, inject/record RNG, avoid mechanics changes during moves |
| “Generic” engine still requires Drifter/Hub/DD IDs | High | High | mandatory independent sample game as release gate |
| Native renderer duplicates gameplay authority | Medium | High | scene/event contracts are read-only consumers; commands return to Python authority |
| Browser and native visual behavior diverge | Medium | Medium | shared scene fixtures and backend conformance tests |
| Persistence extraction breaks old saves | Medium | High | keep DD schema/migrations game-owned; migration-from-every-supported-version tests |
| MicroPython constraints distort desktop API design | Medium | Medium | define portable core subset; treat MicroPython as qualification profile, not universal lowest common denominator |
| PyInstaller/OS packaging surprises | Medium | Medium | build on each OS; qualify onedir first; sign/notarize later in target-specific pipelines citeturn358430search0turn358430search1 |
| Mobile support is assumed from SDL/Python availability | Medium | High | real-device Android PoC and packaging qualification before support claim |
| Console portability is overstated | High if marketed early | High | treat as research-only until licensed SDK/porting partner path exists citeturn829508search2 |
| Premature editor/tooling effort consumes engine work | Medium | Medium | CLI/text tooling MVP first; editor only after formats stabilize |
| Proprietary DD license complicates external engine release | High | High | 404 Engine needs an explicit independent license and clean separation of DD proprietary content/code before third-party distribution |

The last risk is especially important. **Verified implementation.** `LICENSE.md` marks Dungeon Drifters source code, game content, artwork, documentation, and other original materials as proprietary and forbids redistribution/commercialization/derivative works without permission. An independently distributed 404 Engine therefore needs an intentional licensing decision and a clear provenance boundary. This report does not infer what license 404 Builds should choose.

**Unresolved research questions.** The supplied asset-light export cannot establish the full production asset pipeline, actual GPU/CPU/memory behavior with all multimedia, code-signing/notarization status, Steamworks account/app configuration, Android/iOS experiments outside the repo, or any proprietary console SDK work. It also does not contain a completed independent 404 Engine package or non-DD consumer, so generality beyond DD is not yet empirically proven. The repository’s documentation references prior exact-SHA hosted qualifications and historical MicroPython runs, but this assessment did not independently reproduce every historical CI run or the full 3,226-test root suite within the available execution window. These are **explicit research gaps**, not inferred deficiencies.

**Minimum viable 404 Engine acceptance criteria.**

1. **Proposed future work:** An original non-DD game imports published/packaged 404 Engine components and no DD-specific package, content, or asset.
2. **Proposed future work:** Dungeon Drifters imports the same engine packages and retains V1.0 gameplay behavior, save compatibility, authoritative ownership, and browser/classic functionality.
3. **Proposed future work:** Public operations are renderer-neutral and state-authoritative; presentation can query/submit without owning gameplay rules.
4. **Proposed future work:** The content system can define at least two distinct games with independent IDs/catalogs and validates references without engine source edits.
5. **Proposed future work:** Persistence exposes engine protocols/migration hooks while each game owns its state schema; legacy DD saves remain covered by migration tests.
6. **Proposed future work:** A renderer-neutral scene/playback schema drives both the existing browser frontend and one genuinely native desktop backend.
7. **Proposed future work:** Keyboard, mouse, controller, and touch are represented through backend-mapped input actions; unsupported devices/platforms are not advertised.
8. **Proposed future work:** CPython is the reference runtime, Pyodide remains qualified for browser use, and MicroPython compatibility has an explicit supported subset/profile.
9. **Proposed future work:** Engine, DD, and backend test suites are separable; downstream compatibility tests build at least DD and the independent sample against candidate engine releases.
10. **Proposed future work:** Versioned engine artifacts, documentation, license notices, package metadata, and exact-source provenance are produced reproducibly.
11. **Proposed future work:** Windows, Linux, and macOS packaged builds pass install/start/play/save/relaunch/controller smoke tests before “desktop support” is claimed.
12. **Proposed future work:** Performance baselines exist for simulation throughput, representative battle latency, startup time, memory, renderer frame pacing, and packaged artifact size; optimization decisions are measurement-driven.

The answer to the project’s ultimate question is therefore concrete: **Dungeon Drifters becomes the first game powered by 404 Engine by extracting the already-existing authority boundaries, not by rewriting the game.** The operation layer, state ownership, persistence ports, content validation, runtime portability work, and renderer separation are already substantial engine material. The extraction should be driven by two simultaneous consumers, Dungeon Drifters and a small original game, while a shared scene/event contract lets the existing browser presentation remain functional and enables a genuine native desktop backend. The product should begin as a specialized turn-based RPG/simulation framework, where the repository has demonstrated depth, and only broaden when independent games create real requirements.

**Repository evidence index.** The most load-bearing internal sources used in this assessment are: `docs/current/operations-architecture-roadmap.md` (authority map, E01-E07 coupling register, operation inventory, O0-O9 closure); `docs/current/EOA-audit.md` (operations-architecture audit and public-operation direction); `docs/CONTENT_AUTHORING.md` (scaffolding, stable IDs, validator contract); `docs/probe.md` (MicroPython qualification history and scope limits); `root/src/app/game/game_state.py`; `root/src/app/game/party_state.py`; `root/src/app/game/overworld_session.py`; `root/src/app/combat/battle.py`; `root/src/app/combat/battle_operations.py`; `root/src/app/presentation/`; `root/src/app/persistence/`; `root/src/app/content/`; `root/web/python/dd_bridge.py`; `root/web/play/js/`; `root/web/play/woodland/`; `root/tests_graphics/README.md`; `.github/workflows/tests.yml`; and `.github/workflows/onboarding-export.yml`.

**External primary/official sources.**

[^cpython-embed]: Python Software Foundation, “Embedding Python in Another Application,” Python documentation, https://docs.python.org/3/extending/embedding.html  
[^pyodide]: Pyodide project, “Pyodide,” stable documentation, https://pyodide.org/en/stable/  
[^micropython-diff]: MicroPython project, “MicroPython differences from CPython,” https://docs.micropython.org/en/latest/genrst/  
[^micropython-lib]: MicroPython project, “MicroPython libraries,” https://docs.micropython.org/en/latest/library/  
[^sdl]: SDL project, “Simple DirectMedia Layer 3.0,” https://wiki.libsdl.org/SDL3/FrontPage  
[^godot-features]: Godot Engine, “List of features,” https://docs.godotengine.org/en/stable/about/list_of_features.html  
[^godot-faq]: Godot Engine, “Frequently asked questions,” https://docs.godotengine.org/en/stable/about/faq.html  
[^pygame]: pygame-ce project, documentation and project overview, https://pyga.me/docs/ and https://pyga.me/  
[^pyinstaller]: PyInstaller project, “What PyInstaller Does and How It Does It,” https://pyinstaller.org/en/stable/operating-mode.html  
[^electron]: Electron, “Introduction” and “Process Model,” https://www.electronjs.org/docs/latest/ and https://www.electronjs.org/docs/latest/tutorial/process-model  
[^tauri]: Tauri, “Architecture” and “Process Model,” https://v2.tauri.app/concept/architecture/ and https://tauri.app/concept/process-model/  
[^kivy-android]: Kivy, “Create a package for Android,” https://kivy.org/doc/stable/guide/packaging-android.html  
[^kivy-install]: Kivy, “Installing Kivy,” https://kivy.org/doc/stable/gettingstarted/installation.html  
[^steam]: Valve, “Uploading to Steam,” Steamworks Documentation, https://partner.steamgames.com/doc/sdk/uploading  
[^renpy-home]: Ren'Py, official project site and current platform overview, https://www.renpy.org/  
[^renpy-docs]: Ren'Py, official documentation, https://www.renpy.org/doc/html/  
[^renpy-license]: Ren'Py, “License,” https://renpy.org/dev-doc/html/license.html  
[^python-random]: Python Software Foundation, `random` module reproducibility notes, https://docs.python.org/3/library/random.html  
[^python-versioning]: Python Packaging Authority, “Versioning,” https://packaging.python.org/en/latest/discussions/versioning/
