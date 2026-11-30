from app.content.catalog import create_enemy_state, get_enemy_spec
from app.content.enemies.reliquary_bulwark.enemy import ENEMY


def test_reliquary_bulwark_enemy_identity_and_construction():
    assert get_enemy_spec("reliquary_bulwark") is ENEMY
    first = create_enemy_state("reliquary_bulwark")
    second = create_enemy_state("reliquary_bulwark")
    assert first is not second
    assert first.health is not second.health
    assert first.mana_resource is not second.mana_resource
    assert first.super_resource is not second.super_resource
    assert first.permanent_stats is not second.permanent_stats
