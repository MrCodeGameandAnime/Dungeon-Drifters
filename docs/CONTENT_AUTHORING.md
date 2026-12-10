# Content Authoring

Dungeon Drifters uses one Python-authored content catalog. The supported
scaffolder covers portable package-based content; several newer domains use
their owning typed registries and are not scaffoldable as standalone packages.
Run the commands below from `root/`. The configured environment is one level
above it.

## Scaffolded Content

Use a new lowercase `snake_case` ID that is not already in use:

```powershell
..\.venv\Scripts\python.exe -m tools.scaffold_content enemy new_enemy
..\.venv\Scripts\python.exe -m tools.scaffold_content weapon new_weapon
..\.venv\Scripts\python.exe -m tools.scaffold_content drifter new_drifter
..\.venv\Scripts\python.exe -m tools.scaffold_content encounter new_encounter
..\.venv\Scripts\python.exe -m tools.scaffold_content route new_route
..\.venv\Scripts\python.exe -m tools.scaffold_content recruitment_event new_recruitment_event
```

The current scaffolder supports exactly these package types:

| Type | Authored package | Export |
| --- | --- | --- |
| Enemy | `src/app/content/enemies/<id>/enemy.py` | `ENEMY` |
| Weapon | `src/app/content/weapons/<id>/weapon.py` | `WEAPON` |
| Drifter | `src/app/content/drifters/<id>/drifter.py` | `DRIFTER` |
| Encounter | `src/app/content/encounters/<id>/encounter.py` | `ENCOUNTER` |
| Route | `src/app/content/routes/<id>/route.py` | `ROUTE` |
| Recruitment event | `src/app/content/recruitment_events/<id>/recruitment_event.py` | `RECRUITMENT_EVENT` |

Scaffolding creates a primary module, package export, and focused test, then
refreshes the generated catalog. It refuses collisions and never overwrites
existing files. Placeholder content is intentionally invalid until every
`TODO(CONTENT-AUTHORING)` marker has been replaced.

## Other Authored Domains

These domains have typed definitions and validators, but no general-purpose
scaffold command. Edit the existing owner rather than creating a parallel
catalog or inventing new runtime behavior.

| Domain | Current source of authored definitions |
| --- | --- |
| Weapon slots, component recipes, and grade materials | `src/app/content/weapon_progression_spec.py` plus each weapon package |
| Armor templates, modifiers, and upgrade policies | `src/app/content/equipment_spec.py`, `armor_spec.py`, and `armor_progression_spec.py` |
| Vendor stock, prices, and initial offers | `src/app/content/vendor_catalog.py` and `hub_economy.py` |
| Permanent discovery sources and placements | `src/app/content/catalog.py` and `permanent_discovery_spec.py` |
| Fixed run-event armor and item rewards | `src/app/content/run_event_reward_spec.py` |
| Region membership and destination knowledge | `src/app/content/region_progression_spec.py` |
| Authored character story scenes | `src/app/content/m8_story_scenes.py` |
| Advancement and combat capability definitions | `src/app/content/advancement_spec.py` and `advancement_combat_spec.py` |
| Passive expedition eligibility and reward behavior | `src/app/game/expedition_state.py` and `expeditions.py` |

The generated `src/app/content/_generated_catalog.py` is an output; never edit
it manually. Runtime access and cross-domain lookups belong in
`src/app/content/catalog.py`. Persistence validation is a separate contract,
not a reason to duplicate content definitions.

## Stable Identity And Compatibility

Content IDs, route-node IDs, discovery/reward source IDs, and weapon
`persistence_key` values can be referenced by saves and immutable event
history. Do not rename or reuse a shipped identity. The current disk schema is
31; check `src/app/persistence/save_document_schema.py` for the authoritative
version and migration boundaries at the time of a change. A new persistent
field, retired identity, or historical validation exception needs an explicit
migration and regression coverage; content authoring alone does not authorize
one.

Encounters reference enemy archetype IDs; routes reference encounter IDs and
derive their immediate successors from node order. Resolve those references
through the generated catalog and existing specs. Do not copy encounter,
reward, enemy-drop, or successor definitions into a second table.

## Generate And Validate

After adding or changing a scaffolded package, run the supported generator and
read-only validator:

```powershell
..\.venv\Scripts\python.exe tools\generate_content_catalog.py
..\.venv\Scripts\python.exe -m tools.validate_content
..\.venv\Scripts\python.exe -m pytest tests\test_content_tooling.py
```

Before submitting a content change, run the affected tests and the applicable
shared checks:

```powershell
..\.venv\Scripts\python.exe -m pytest
..\.venv\Scripts\python.exe -m pytest web_tests
..\.venv\Scripts\python.exe -m compileall src tests web_tests tools
git diff --check
```

The validator checks discovered package exports, catalog freshness, immutable
specifications, identity uniqueness, references, factories, authored move
compatibility, equipment/vendor/discovery contracts, and supported save
reconstruction. Follow a changed owner’s focused test guidance as well; a
validator pass does not prove a new route is playable or a reward is reachable.

Adding content should compose behavior already supported by the engine. A new
move mechanic, persistent owner, reward transaction, target rule, or combat
contract is engine work and must be separately designed and tested before
content can depend on it.
