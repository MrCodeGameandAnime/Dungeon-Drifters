# Dungeon Drifters Change Log

## v1.0

This entry consolidates the unpublished v0.9.5 preparation work. M9 is
sealed for the source release; the GitHub `v1.0` release records the tagged
revision and its qualification. Previously published entries follow unchanged.

### Gameplay and Balance

- Completed the finite campaign through Floor V, including the Drowned
  Reliquary, Ashen Vault, four-Drifter reunion battles and durable Region 2
  unlock. Region 2 has no playable route yet.
- Accepted the B2 balance configuration: Gloamweight Sepulcher costs 4 Mana,
  Mournglass Bloom 3 and Gravemantle Rupture 6. Surface enemy-attributed damage
  retains 65% for ordinary Approach encounters and 50% for the Goblin Lord;
  Momentum is disabled on the Surface and remains canonical from Floor I.
- Preserved authored enemy profiles and encounter compositions, the XP curve,
  three Growth Points per level, Tier V rarity and the two-Drifter outing
  structure. Overleveling remains an intentional benefit.
- Preserved recruitment, equipment, crafting, Alchemy, Enchanting, expeditions,
  discoveries, optional stories, Rest and route-specific settlement. Crafting
  progression balance is deferred to its own review.

### Graphics and Presentation

- Integrated the graphical Dungeon Approach through arrival at the first Hub:
  animated Drifters and enemies, environmental layers, combat feedback, route
  and map views, Rest scenes, character selection, menus and HUD.
- Added responsive layouts, fullscreen and keyboard, mouse and touch input.
  The browser defaults to the graphical Approach; Classic is explicitly
  selectable and remains the fallback outside supported graphical locations.
- Corrected standalone Rest and continuation scene selection, presentation
  fallback and touch access to the Super action. Graphical Hub and later-floor
  presentation are outside this release boundary.

### Engine and Architecture

- Completed O0-O9 operations architecture: Python owns gameplay eligibility,
  execution, progression and persistence; terminal and browser adapters
  consume renderer-independent operations.
- Added stable battle and combatant identities, complete combat intents,
  ordered result batches, initiative and effect projections, and canonical
  content identities for graphical presentation.
- Separated read-only queries from lifecycle operations. Consolidated route
  settlement and recovery, party and inventory, equipment and crafting,
  commerce, expeditions, discoveries and story operations without changing
  save schemas or route-specific persistence policies.
- Preserved historical save migration, snapshot comparisons, transactional
  rollback and retry behavior. Portable-runtime changes deferred unnecessary
  imports and reduced retained allocations.

### Assets and Distribution

- Consolidated the Approach environment library from 120 active files to 71,
  retaining 22 scene definitions and 10 shared animation sheets; the recorded
  reduction was 54.54 MiB. The browser builder packages referenced assets and
  resolves them through the presentation manifest.
- Integrated the Pyodide browser distribution and retained the separate rolling
  lightweight engine export, which omits non-Markdown files under `root/res/`.

### Qualification and Stability

- Exact candidate `dedfc1f7cc54130fbb77ca8d8819eb9c77fc4bb6` passed
  [hosted Tests, Graphics and Profile Service](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209666):
  3,226 root, 114 web and 57 profile-service tests, content validation,
  compilation, browser build, cumulative Playwright smoke, PostgreSQL
  integration, migration from zero and Alembic parity. The
  [rolling export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/49886209320)
  also passed on that SHA.
- Accepted G4 evidence covers four authentic starting-Drifter campaigns and
  an uninterrupted Branoc journey through first Hub arrival. Integrated
  graphics checks cover desktop, landscape touch emulation, fullscreen,
  save/continue and Classic fallback; emulation is not physical-device
  certification.
- The local pinned MicroPython v1.29.0 matrix passed native and forced-overlay
  CPython 3.14.6, semantic parity, 1488 KiB stable 3/3 and 1216 KiB expected
  limit 3/3. A separate fixed batch passed 1488 KiB 6/6 and produced the
  expected limit 6/6. The verified executable was 488,960 bytes, SHA-256
  `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA`.
- Earlier 1488 KiB runs were intermittent. Retained heap maps showed 93,568
  and 96,336 free bytes but only 576 and 480 contiguous bytes; a 584-byte
  dictionary allocation required 592 aligned bytes. The probe retained a
  completed session, fallback objects and overlapping snapshots. Releasing
  those probe-only references preserved the full snapshot comparisons and
  existing assertions. No production save behavior or heap threshold changed;
  the result does not rule out fragmentation in long-running sessions.
- Historical failures, comparison runs and raw-log references remain in the
  [M9 evidence ledger](current/milestones/m9-release-evidence-ledger.md) and
  [runtime probe record](probe.md). The documentation changes in this entry
  are not a new hosted qualification.

### Known Limitations

- Graphical play ends at first Hub arrival; Classic continues through Floor V.
  Region 2 is unlocked but has no playable route.
- Native Android, desktop and console distributions are deferred. Browser
  saves are local; cloud synchronization is not enabled in the playable build.
- Browser startup recovery and cold-load measurements remain tracked in
  [#39](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/39) and
  [#40](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/40).
  Physical-device certification and further crafting balance are deferred.

## v0.9

v0.9 completes M7 Momentum and the finite M8 campaign expansion through the
Floor V reunion boss:

- added the shared, encounter-wide Momentum meter with symmetric critical-hit,
  outgoing-damage, and mitigation advantages that update dynamically as
  battlefield control changes
- expanded signature weapons with 48 authored Grade II-IV component recipes
  across the four Drifters, preserving existing weapon identities and crafting
  progression
- added the Drowned Reliquary (Floor IV), four new enemy archetypes, the
  Tidebound Curator, Grade-IV material sources, and first-clear rewards
- added the Ashen Vault (Floor V) paired approach and its separate,
  Hub-launched four-Drifter reunion battle against the Ashen Regent
- added persistent region and knowledge progression; a genuine Floor V clear
  unlocks Region 2, which is visible in the Hub Portal but has no playable
  destination in this release
- expanded permanent discoveries, armor and recovery rewards, and expeditions
  with authored-source-gated Equipment, Recovery, Scouting, Story, and Elite
  reports alongside Training and Material assignments
- added six optional pair scenes, Azhvielle's Archive Memory, and the Reliquary
  Echo story, with persistent decisions and no relationship-stat or combat
  bonuses
- integrated two destination illustrations and six enemy/boss portraits as
  static presentation assets, with accessible descriptions and readable
  fallbacks; no animated combat renderer was added
- preserved local-first saves and the two-plus-two expedition loop; cloud
  synchronization remains disabled in v0.9 builds
- closed and sealed M8 after exact-SHA hosted qualification and the pinned
  MicroPython matrix

M8 final qualification candidate `745ea4fd91f1affeb5ee2d7c6b11afc1ebfca747`
passed [GitHub Actions 46138482393](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/46138482393):
2,733 root tests, 97 web tests, and 55 profile-service tests, plus cumulative
browser smoke, PostgreSQL integration, migration-from-zero, and Alembic parity.
The pinned MicroPython v1.29.0 matrix passed on runtime candidate
`4eef22af3b87067fe22a48ec3ee58627a7f71f74`: 1472 KiB stable (3/3) and 1216 KiB
expected memory limit (3/3).

## v0.8

v0.8 completes the M6.5 Hub specialization and economy expansion:

The v0.8 game uses local profile saves. Cloud synchronization is not enabled in
the distributed builds; the profile-sync interfaces and service are integration
foundations for future host support.

- reorganized Hub services around four specialists: Merchant, Blacksmith,
  Enchanter, and Alchemist
- added finite vendor stock, qualifying-return replenishment, same-visit
  buyback, and routing of eligible sold goods into future vendor stock
- added quantity-based shared inventory for tradeable weapon components,
  including recovery of displaced installed parts
- added independent persistent Alchemy and Enchanting progression, deterministic
  recipe mastery, Mana Potions, and rare Return Talisman crafting
- added permanent discovered-affix knowledge and learned-affix application
  with grade-matched Magic Crystals, while preserving M5 modifier extraction
- migrated and validated the new Hub economy state, with atomic local
  transactions and protection against duplicate or partial operations
- qualified the cumulative Python, web, content, browser, PostgreSQL, migration,
  and build checks; separately qualified the pinned MicroPython runtime

## v0.7

v0.7 expands the playable dungeon route through the Floor III boss and adds
permanent party progression and passive expeditions:

- separated the permanent four-Drifter roster from the selected active pair,
  with ordered pair selection and exact-member progression ownership
- added carried supplies, Hub trading, healing and escape items, and alchemy
  while preserving distinct secured storage and at-risk outing rewards
- added per-Drifter skill advancement, move loadouts, respec, permanent
  discoveries, and explicit physical/magical split-damage resolution
- added Floor II and Floor III encounters, enemy tiers, hazards, rewards,
  discoveries, and persistence across rests and outings
- added the temporary third combatant for the Floor II boss, post-clear Hub
  recruitment of D3 and D4, and the four-Drifter Floor III boss
- added owned armor instances, armor upgrades, modifier management, and
  authored fixed Ring and Pendant equipment
- added passive, timer-based expeditions to completed floors, with energy
  limited to expedition launches and deterministic Training and Material
  assignments initially available
- kept expedition time presentation-only in the browser; Python remains
  authoritative for elapsed time, completion, settlement, and rewards
- qualified the cumulative test, browser, PostgreSQL, migration, content, and
  build workflows for the completed M1-M6 implementation

## v0.6

v0.6 turns the portable gameplay runtime into a playable browser game and
establishes the first dungeon progression loop:

- added a Pyodide-powered Play page while preserving the existing public site
  structure and navigation
- added local-first profile saves and a synchronization foundation through the
  Dungeon Drifters profile API, including explicit conflict recovery
- added the Hub onboarding loop: recruit a companion, fight as a two-Drifter
  party, return to the Hub, and secure the tutorial rewards
- added Floor I with ten battles, two Rest points, the Goblin Lord, extraction,
  and replay from the Hub
- added the Hub merchant's signature-weapon component crafting, installation,
  improvement, and Tier V progression flows
- consolidated overlapping tests and recorded test ownership ahead of the
  M1-M9 development program, without changing production behavior
- passed browser gameplay and persistence journeys, PostgreSQL profile-service,
  content, and build checks; retained the established pinned MicroPython
  qualification, with no runtime changes during T0

At the v0.6 release, the playable endpoint was the Floor I Goblin Lord and
return to the Hub. Later dungeon floors and M1-M9 systems were planned work
at that time.

## v0.5

v0.5 establishes Dungeon Drifters as a headless-capable runtime and prepares
the project for future multiplatform builds:

- created GitHub Pages site in the repository root with a static home page,
  character pages, Ketlyv world material, gameplay documentation, and contact
  surface
- separated gameplay orchestration from terminal presentation and input
  through semantic session and Battle boundaries
- added renderer-neutral presentation models and step-driven session APIs so
  the runtime can be constructed, inspected, and advanced without a terminal
  renderer
- separated new-game construction from terminal input and preserved injected
  Battle, resolver, RNG, UI, and persistence boundaries for alternate hosts
- completed the MYP0-MYP20 MicroPython campaign with portable source repairs,
  narrow compatibility overlays, and no second gameplay implementation
- qualified the same headless runtime under native CPython, forced-overlay
  CPython, and pinned MicroPython v1.29.0
- qualified the complete authored surface route: eight encounters, three
  Rests, the Goblin Lord, Dungeon Entrance, fourteen fresh enemy instances,
  and final progression to Level 9, 68 EXP, 24 Growth Points, and 75 gold
- sealed the constrained-runtime observation at 448K passing three of three
  runs and 416K reaching MemoryError three of three runs
- decoupled the headless session import boundary from desktop disk persistence
  while preserving the existing save repository and schema behavior

The v0.5 runtime is headless-ready but does not yet claim a playable Pyodide
browser build. The static site is the public project surface; browser execution
is the next host integration built on the qualified runtime boundary.

## v0.4

v0.4 establishes the portable content-authoring and repository foundation while
preserving the v0.3 gameplay boundary:

- unified enemy, weapon, Drifter, encounter, and route authoring behind the
  `app.content` facade
- added deterministic generated catalogs with read-only content validation
- added persistent content scaffolding for all five supported content types
- preserved schema-8 persistence identities and reconstruction behavior
- derived encounter rewards, Boss state, route successors, and map content from
  canonical authored specifications
- moved the Python project under `root/src`, `root/tests`, and `root/tools`
- reorganized active design, historical milestone, and content-authoring docs
- moved the README version history into this change log
- stopped tracking local-only map and menu reference assets
- added catalog validation and the complete regression suite to CI
- made no new gameplay, dungeon, party, or progression-system scope changes

The playable endpoint remains the v0.3 surface route:

```text
Goblin Lord defeated
-> final rewards applied
-> Dungeon Entrance displayed
-> surface route complete
-> no dungeon action available
-> end of v0.4
```

## v0.3

v0.3 completes and hardens the single-Drifter surface campaign:

- verified all four Drifters through the complete authored Goblin route
- proved persistent ownership across combat, overworld menus, Rest, and retry
- proved encounter-local cleanup and exact multi-enemy identity isolation
- proved complete progression to Level 9, 68 EXP, 24 Growth Points, and 75 gold
- proved save, exit, load, and continuation through the remaining route
- preserved canonical equipment, inventory, run state, and prepared payloads
- verified inactive final Battle views and truthful overworld presentation
- ends after the Goblin Lord at the passive Dungeon Entrance endpoint
- does not enter the dungeon or introduce companions or party state

## v0.2.10

v0.2.10 completes the M10 surface-route session:

- added the persistent overworld session and authored twelve-node route shell
- added eight authored encounters and deterministic enemy compositions
- added one-to-four enemy Battle orchestration with stable target identity,
  ordered enemy phases, exact targeting, suppression, cleanup, and inactive
  final views
- added route-aware Map encounter inspection without creating runtime enemies
- added signature-weapon inspection and narrow equipment presentation
- added atomic encounter EXP and gold rewards, nonlinear progression to the
  Level 250 cap, carryover EXP, and controlled permanent-stat growth
- added three authored Rest nodes with full HP/Mana recovery or route skip
- added schema-8 atomic disk save/load with schema-7 migration, validation,
  invalid-save recovery, and startup Load/New Game selection
- preserved schema-7 inspection snapshots and excluded Battle/UI runtime state
  from disk persistence

## v0.2.9

v0.2.9 completes the M9 UI/engine separation milestone:

- added a controlling UI/engine separation plan in
  `docs/m9-ui-engine-separation.md`
- added immutable renderer-neutral battle presentation models
- added a pure `BattlePresenter` and bounded structured battle log session
- replaced raw Battle menu input with typed semantic action, move, and Back
  intents
- moved terminal rendering and input handling into a stateless
  `TerminalBattleUI`
- kept Battle responsible for orchestration, resolver calls, accepted-action
  completion, and victory/defeat flow
- added the persistent Super meter and five-option ordinary action hierarchy
  with disabled Items and Escape states
- restored universal Heal as a resolver-backed self-heal with a three-action
  cooldown, without adding healing moves to character loadouts
- added structured move roles, affinities, summaries, and dynamic Brace and
  Ironwake presentation without consuming combat state
- verified all four Drifters through resolver compatibility tests and
  deterministic Goblin vertical slices
- removed the obsolete private Battle menu bridge after the UI migration
- completed the four Drifter identity pass with encounter-local mechanics for
  Brace, Gravemantle, Frost, Infused Barb, Burn, Poison, Conductive,
  Turbulence, Lightning Storm, Stun, and universal Heal
- added the deterministic M9 balance snapshot tool with fixed 25-seed Goblin,
  100-seed stress, eight-route, and natural Super-usage coverage

## v0.2.8.5

v0.2.8.5 adds the first post-M8 stat-scaling pass and targeted hardening:

- added the central `app.player.scaling` contract for all six permanent stats
- moved authored starting Level 1 stat distributions into player loadout modules
- derived player HP from Constitution and player Mana from Spirit, including
  level-based resource growth through explicit recalculation
- replaced raw additive damage scaling with basis-point output scaling for
  Strength, Dexterity, and Intelligence
- wired Strength physical negation into incoming physical damage
- wired Dexterity accuracy and dodge into ordinary hit chance
- wired Intuition Super gain scaling into landed non-Super damage hits
- wired Intuition crit chance into landed damage moves and surfaced crit state
  through `MoveResult`
- updated Battle rendering to visibly show critical hits
- added resolver compatibility coverage proving all four authored Drifter
  structured move rosters enter the resolver path successfully
- completed an M8 hardening audit across combat, player, enemy, snapshot, and
  progression boundaries without changing move data, enemy data, or Battle flow

## v0.2.8

v0.2.8 completes the Milestone 8 structured Goblin Battle integration:

- rewired player-selected structured moves through `CombatResolver`
- rewired ordinary Goblin enemy actions through authored structured moves
- added structured Attack and Super submenus to the terminal Battle flow
- integrated Defend as a core resolver-backed action
- routed accepted action completion through `CombatState`
- rendered Battle output from `MoveResult` values
- expanded the terminal HUD to show HP, Mana, Super, Defend, and relevant
  temporary combat state
- removed legacy Battle-owned attack, recovery, miss, damage, and universal
  enemy-healing helpers
- verified the Goblin vertical slice from character selection through victory
  using structured moves and resolver-backed combat

## v0.2.7

v0.2.7 adds the standalone Milestone 7 combat resolver and related pre-M8
contracts:

- added `CombatResolver` for canonical actor-owned structured moves
- added deterministic accuracy, scaling, mitigation, damage, and healing rules
- added Mana and persistent Super spending/generation in resolver flow
- added enemy archetype, rank, role, behavior, capability, and tier metadata
- corrected the ordinary Goblin to a two-move common `BASIC_ATTACKS` roster
  with 0 Mana
- moved enemy definitions, runtime state, registration, factory, scaling, and
  authored Goblin content into `app.enemies`
- added the core Defend contract for resolver-level damage reduction and
  temporary encounter-owned defending state
- completed the current structured Branoc, Azhvielle, and Zhaivra active
  rosters as four standard attacks plus one Super each
- preserved unsupported character-specific effects as deferred comments instead
  of active mechanic tags
- kept the interactive `Battle` loop on the legacy path for Milestone 8
- documented that complete structured Battle playability still depends on M8
  integration and remaining character-kit/mechanic work

## v0.2.5

v0.2.5 is the architecture checkpoint currently merged through Milestone 6:

- added canonical Drifter profiles and profile-attached character identity
- added compact character selection and profile confirmation flow
- added console screen transitions
- added `GameState`, `StoryState`, and `WorldState`
- added serializable `PlayerState` and `GameState` snapshots
- separated character loadout definitions from runtime state
- migrated to six permanent stats
- added validated resource and stat mutation boundaries
- added shared `Combatant` protocol
- added `EnemyState` and moved enemy runtime HP out of Battle-owned integers
- normalized enemy moves as structured `Move` definitions
- added validated `Move` and `MoveResult` contracts
- clarified active move resources as `None`, `Mana`, and `Super`
- preserved the v0.1 vertical slice while preparing for later resolver work

## v0.2

v0.2 added the first persistent state foundation:

- refactored the project into domain packages
- added structured move data for playable classes
- implemented `Health`, `Mana`, `Level`, `Exp`, and stat objects
- preserved legacy `Character` attributes through compatibility properties
- added `PlayerState` for selected character, gold, inventory, and equipment
- created `PlayerState` in the main flow
- changed `Battle` to receive player runtime state
- moved player HP mutation into persistent `PlayerState.health`
- added `CombatState` as temporary per-battle state

## v0.1

v0.1 established the first complete playable slice:

- restored a clean root launcher
- fixed character selection
- fixed story execution order
- connected story choices to battle or escape
- added deterministic smoke coverage for attack and flee paths
- kept the first playable loop focused on one Goblin encounter
