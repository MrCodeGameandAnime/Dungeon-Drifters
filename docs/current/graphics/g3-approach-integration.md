# G3 Dungeon Approach integration

The opt-in browser preview at `?graphics=approach` covers the authored Dungeon Approach through first Hub arrival. Classic remains the default. The existing `?graphics=woodland` entry opens the same preview. The rendering path uses the accepted positioned DOM scene, the programmatic HUD and the target-first interaction from G1.

## Playable coverage

| Authoritative battle nodes | Scene |
| --- | --- |
| `surface_goblin_solo`, `surface_goblin_pair`, `surface_warrior_solo`, `surface_warrior_pair` | Woodland Road with Falling Leaves |
| `surface_shaman_solo`, `surface_shaman_pair` | Ritual Clearing with ritual residue |
| `surface_elite_patrol` | Final Approach with the patrol barricade |
| `surface_goblin_lord` | Goblin Lord Battlefield with the Goblin Lord, a Goblin, a Goblin Warrior, ambient dust and the independently anchored Battle Standard |

Live victories open Woodland Rest with the campfire, Ritual Clearing recovery with residue suppressed, or Final Approach recovery with barricade suppressed where the engine routes to Rest. Victory over the Goblin Lord opens the Dungeon Entrance composition on first Hub arrival. The existing route and Hub controls remain available beneath the scene.

Ser Branoc, Azhvielle, Zhaivra Kelyth and Joruun Veyr each use their canonical sprites and starting action bindings. Shaman, Elite and Lord use existing reaction, defeat, victory and authored move sheets. Action layers can bind to the acting combatant, the resolved target, a projectile trajectory or the Battle Standard. These are presentation associations at the published content IDs.

## Authority and qualification

Engine baseline `4bb3a4c924990ff54bd55935b00392981d82081a` supplies eligibility, complete intents, opening and resolved action batches, and route settlement. The browser binds the current canonical route node, encounter, combatant and action IDs. Rest choices, rewards, saving and first Hub arrival use the current Python operations through the existing browser shell.

The independent `Graphics` job runs the Approach journey alongside the Woodland Road, projection, composition, interaction and lifecycle tests under `root/tests_graphics/`. The Approach smoke uses the built browser and real Python intents and transitions with deterministic test-only low enemy HP. It captures all eight battles, three Rest scenes, the Dungeon Entrance and the additional starter openings. This verifies route and rendering integration under the fixture. Normal engine and Classic browser coverage qualify the unchanged campaign paths.

## Retained dependencies

- [#38](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/38) tracks authoritative location identity for standalone Rest views and checkpoint reload. Without a live transition supplying the preceding battle identity, the browser retains the existing route controls and text presentation. The direct BrowserRuntime probe reached Woodland Rest and loaded its saved checkpoint successfully.
- [#37](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/37) remains a nonblocking polish item. Its cause is unconfirmed.
- G4 retains representative physical mobile and controller checks, narrow-landscape readability, full-application performance with the Python runtime, and browser-process/GPU memory measurement. Advancement mappings and broader campaign coverage remain separately scoped.
