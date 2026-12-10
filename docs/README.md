![](<../root/res/Dungeon Drifters Heros.png>)

# Dungeon Drifters

**Release preparation:** v0.9.5. The latest published release is v0.9; v0.9.5 has not yet been tagged or published.

Dungeon Drifters is a single-player, character-driven fantasy RPG set in Ketlyv. Choose a Drifter, develop a permanent roster, and take a legal pair through a dangerous campaign where each character's combat identity and the choices made at the Hub shape the expedition.

## The Drifters

### <img src="../root/res/sprites/Ser%20Branoc/Ser%20Branoc%20Sprite.png" width="48" height="48" alt=""> Ser Branoc, the Unbroken Crest

A relentless close-range fighter built around endurance, retaliation, and physical force. His Sunder-Spire, Brace, and Ironwake techniques reward holding ground and answering pressure.

### <img src="../root/res/sprites/Azhvielle/Azhvielle%20Sprite.png" width="48" height="48" alt=""> Azhvielle, the Unconfessed

A dangerous Black Mage who combines elemental pressure, Frost, and Gravemantle with calculated resource use. Her spells can control the pace of a fight, but her physical defenses are limited.

### <img src="../root/res/sprites/Zhaivra%20Kelyth/Zhaivra%20Kelyth%20Sprite.png" width="48" height="48" alt=""> Zhaivra Kelyth, the Uncontrolled Reagent

A Rogue Archer built around preparation, precision, and alchemical aggression. Fire and Poison Infused Barbs make inventory preparation part of her combat style.

### <img src="../root/res/sprites/Joruun%20Veyr/Joruun%20Veyr%20Sprite.png" width="48" height="48" alt=""> Joruun Veyr, the Bloody Storm Monk

A fast, aggressive Monk whose techniques draw on Water, Air, and Lightning. He chains martial pressure with Stun and elemental techniques to keep combat moving.

## Campaign And Systems

The playable campaign runs from the Surface through Floor V:

- Begin alone, recruit companions, and form a permanent four-Drifter roster. Ordinary outings use a legal two-member active pair.
- Progress through Floors I-III, including the Floor II temporary boss helper and the four-Drifter Floor III reunion encounter.
- Explore the Drowned Reliquary on Floor IV with its paired route, Rest checkpoints, permanent discoveries, equipment and recovery rewards, and Tidebound Curator boss.
- Reach the Ashen Vault on Floor V with a paired approach. Revealing its arena enables a separate Hub-launched four-Drifter battle against the Ashen Regent. Victory permanently unlocks Region 2; Region 2 has no playable route yet.
- Use the Hub for progression, shared inventory, equipment, finite-stock vendors, weapon crafting, Alchemy, Enchanting, and expeditions. The inactive pair can run passive assignments while the active pair explores.
- Complete optional pair stories, archive memories, discoveries, and authored expedition reports. Eligible reports have frozen outcomes and claim-once settlement.
- Fight with character-specific moves, status effects, Supers, and shared encounter Momentum. Momentum updates symmetrically as either faction establishes control.

Local saves preserve campaign progression and support validated historical migrations. Cloud synchronization is not enabled in the playable game.

### Current Balance Disposition

The qualified balance work includes two owner-approved production adjustments: Azhvielle's Gloamweight Sepulcher, Mournglass Bloom, and Gravemantle Rupture cost 4, 3, and 6 Mana respectively; Surface enemy-attributed damage is retained at 65% for ordinary Dungeon Approach encounters and 50% for the Goblin Lord, with Momentum disabled on the Surface. Canonical Momentum and damage behavior apply from Floor I onward. These settings are qualified gameplay values, not a claim that every build or strategy succeeds. B2 remains open pending its final independent review.

## Engine And Clients

The O0-O9 operations architecture is complete and closed. Python owns gameplay state, eligibility, validation, combat resolution, progression, settlement, and persistence. Its renderer-independent operations expose complete combat intents, stable battle and combatant identities, ordered combat result batches, initiative projections, and party, inventory, Hub, route, expedition, discovery, and story actions. The terminal and browser clients translate input and render authoritative projections; they do not maintain parallel gameplay rules.

The browser build uses Pyodide and shares the Python gameplay authority with the terminal client. Saves are local-first. Cloud synchronization is not active.

## Artwork And Graphical Development

The playable browser game includes two static region illustrations and six static enemy/boss portraits, with accessible descriptions and fallbacks. The repository also contains a completed environmental animation asset library and baseline animation/VFX packages for all four Drifters. These are delivered source assets, not animated features in the game. Animated environment playback, animated combat, enemy move animation coverage, and full graphical battle/overworld integration remain incomplete and are governed separately by the [graphical development roadmap](current/graphics/development-roadmap.md).

## Play And Development

**Browser:** [Play Dungeon Drifters](https://mrcodegameandanime.github.io/Dungeon-Drifters/play/). The public Pages site deploys from `master`; the v0.9.5 preparation branch is not live until production integration is completed.

**Terminal:** Use CPython 3.14 from the `root/` directory:

```powershell
python src\run_game.py
```

For tests and development tools, install the development dependency from `root/`:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
python -m pytest web_tests
```

The project uses CPython 3.14.6 for current hosted qualification. Browser qualification builds the Pyodide site and runs the real Playwright smoke journey. MicroPython v1.29.0 is separately qualified as a portability probe, not as a shipped game client. Its current accepted profile is 1488 KiB stable (3/3) and 1216 KiB expected memory limit (3/3), with native/forced-overlay CPython and semantic parity passing. See [`probe.md`](probe.md) for executable identity and historical evidence.

## Qualification Snapshot

The latest fully qualified gameplay baseline before this documentation update is `090d3fc852d84ed43e66f349dcdcea70d1bb2c67`:

- 3,198 root tests and 102 web tests passed.
- 57 profile-service tests passed, including PostgreSQL integration, migration-from-zero, and Alembic parity.
- Authored-content validation, Python compilation, browser build, and cumulative Playwright smoke passed.
- Exact-SHA hosted [Tests](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48559492284) and [rolling engine export](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/48559491932) passed.

The O0-O9 architecture and M8 campaign have been accepted and closed. B2 balance review and graphical integration remain separate work; M9 is governed by its own release qualification plan.

## Project References

- [Change log](CHANGE_LOG.md)
- [Development roadmap](current/milestones/development-roadmap.md)
- [Operations architecture roadmap](current/operations-architecture-roadmap.md)
- [M8 finite campaign record](current/milestones/m8-region-content-loop.md)
- [Integrated campaign balance report](current/milestones/b2-integrated-campaign-balance.md)
- [M9 release qualification](current/milestones/m9-release-qualification.md)
- [Content authoring guide](CONTENT_AUTHORING.md)
- [Balance probe](../root/tools/balance_probe.py)
- [Campaign measurement tool](../root/tools/campaign_measurement.py)

The [change log](CHANGE_LOG.md) preserves prior release history. The current development roadmap links to milestone records and identifies which work is complete, open, or separately governed.
