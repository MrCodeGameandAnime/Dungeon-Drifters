from app.content.catalog import create_enemy_state, get_enemy_spec
from tools.generate_content_catalog import discover_enemy_ids


EXPECTED_ENEMY_IDS = (
    "ashbound_hound",
    "ashen_regent",
    "brine_oracle",
    "burrowmaw",
    "cave_skitterer",
    "cinder_wretch",
    "crypt_wraith",
    "drowned_stalker",
    "gloomfang_ravager",
    "goblin",
    "goblin_elite",
    "goblin_lord",
    "goblin_shaman",
    "goblin_warrior",
    "grave_revenant",
    "graveguard",
    "hollow_skeleton",
    "ossuary_sovereign",
    "reliquary_bulwark",
    "reliquary_scribe",
    "reliquary_sentinel",
    "reliquary_servitor",
    "stoneback_lurker",
    "tidebound_curator",
    "varkh_lancer",
    "varkh_overlord",
    "varkh_scout",
    "varkh_seer",
    "varkh_warwarden",
    "venomfang_spider",
)


def test_b1_roster_has_exactly_the_thirty_authored_archetypes():
    assert discover_enemy_ids() == EXPECTED_ENEMY_IDS


def test_every_b1_archetype_has_four_constructible_tiers():
    for archetype_id in EXPECTED_ENEMY_IDS:
        spec = get_enemy_spec(archetype_id)
        assert spec.supported_tiers == (0, 1, 2, 3)
        assert tuple(profile.tier for profile in spec.tier_profiles) == (1, 2, 3)
        for tier in range(4):
            enemy = create_enemy_state(archetype_id, tier=tier)
            assert enemy.archetype_id == archetype_id
            assert enemy.health.maximum > 0
            assert enemy.combat_moves
            assert any(move.resource_cost == 0 for move in enemy.combat_moves)
