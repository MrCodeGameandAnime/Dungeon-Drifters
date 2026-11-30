from app.content.catalog import create_enemy_state, get_enemy_spec
from app.content.enemies.crypt_wraith.enemy import ENEMY


def test_crypt_wraith_enemy_identity_and_construction():
    assert get_enemy_spec("crypt_wraith") is ENEMY
    first = create_enemy_state("crypt_wraith")
    second = create_enemy_state("crypt_wraith")
    assert first is not second
    assert first.health is not second.health
    assert first.mana_resource is not second.mana_resource
    assert first.super_resource is not second.super_resource
    assert first.permanent_stats is not second.permanent_stats
