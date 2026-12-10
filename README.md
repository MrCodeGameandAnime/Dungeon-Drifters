# Dungeon Drifters

**Release preparation:** v0.9.5. The latest published release is v0.9; v0.9.5 has not yet been tagged or published.

Dungeon Drifters is a single-player, character-driven fantasy RPG set in Ketlyv. Choose from four distinct Drifters, build a permanent roster, take a legal pair into ordinary expeditions, and progress through a finite campaign from the Surface to the Floor V reunion with the Ashen Regent. A genuine Floor V victory unlocks Region 2, which does not yet have a playable route.

## Play

- [Play in the browser](https://mrcodegameandanime.github.io/Dungeon-Drifters/play/) (the published site updates when a qualified change reaches `master`).
- Run the terminal game with Python 3.14 from `root/`:

  ```powershell
  python src\run_game.py
  ```

## Current Game

- Four individually authored Drifters, persistent progression, party management, and the two-plus-two loop: one active pair explores while the other two may run a passive expedition.
- Surface and Floors I-V, including the Drowned Reliquary, paired Ashen Vault approach, and separate four-Drifter Ashen Regent battle.
- Turn-based combat with character-specific moves, status effects, Supers, equipment, and shared Momentum.
- Hub vendors, finite stock, crafting, Alchemy, Enchanting, discoveries, optional character stories, and claim-once expedition reports.
- Local-first save/load and supported historical-save migration. Cloud synchronization is not enabled in the playable game.

## Engine And Clients

The completed O0-O9 operations architecture exposes renderer-independent, authoritative Python operations for eligibility, combat intents, party and inventory actions, equipment and Hub transactions, route lifecycle, expeditions, discoveries, story, and persistence. Stable battle and combatant identities, ordered combat results, and initiative projections are produced by the engine. Terminal and browser clients translate input and render those results; they do not duplicate gameplay rules.

The playable browser and terminal clients use the same Python gameplay authority. The browser build runs through Pyodide. The source artwork includes integrated static M8 destination illustrations and enemy portraits. Environmental and four-Drifter animation assets are present as source assets, but animated environments and combat are not integrated into the playable game. Enemy animation coverage and the separately governed graphical client remain in development.

## Qualification

The latest fully qualified gameplay baseline before this documentation update is `090d3fc852d84ed43e66f349dcdcea70d1bb2c67`:

- Hosted Tests: 3,198 root tests and 102 web tests passed; browser smoke, authored-content validation, compilation, and browser build passed.
- Hosted Profile Service: 57 tests passed, including PostgreSQL integration, migration-from-zero, and Alembic parity.
- [Exact-SHA Tests run](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48559492284) and [rolling engine export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48559491932) passed.
- Pinned MicroPython v1.29.0 qualification is recorded in [`docs/probe.md`](docs/probe.md): native and forced-overlay CPython, semantic parity, 1488 KiB stable (3/3), and 1216 KiB expected memory limit (3/3).

These results qualify the stated baseline; the v0.9.5 documentation candidate is qualified separately by its exact-SHA hosted runs after publication to `dungeon`.

## Roadmap And Documentation

- [Project overview and character guide](docs/README.md)
- [Change log](docs/CHANGE_LOG.md)
- [Development roadmap](docs/current/milestones/development-roadmap.md)
- [Operations architecture closure](docs/current/operations-architecture-roadmap.md)
- [Integrated campaign balance report](docs/current/milestones/b2-integrated-campaign-balance.md) (B2 remains open pending its final review)
- [Graphical development roadmap](docs/current/graphics/development-roadmap.md)

The M8 campaign and O0-O9 operations architecture are closed. B2 balance review and graphical integration are tracked separately; this release preparation does not begin new gameplay or graphical implementation.
