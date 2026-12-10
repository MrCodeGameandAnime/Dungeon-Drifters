from app.content.catalog import create_enemy_state, get_enemy_spec
from app.content.enemies.varkh_seer.enemy import ENEMY


def test_varkh_seer_enemy_identity_and_construction():
    assert get_enemy_spec("varkh_seer") is ENEMY
    first = create_enemy_state("varkh_seer")
    second = create_enemy_state("varkh_seer")
    assert first is not second
    assert first.health is not second.health
    assert first.mana_resource is not second.mana_resource
    assert first.super_resource is not second.super_resource
    assert first.permanent_stats is not second.permanent_stats
