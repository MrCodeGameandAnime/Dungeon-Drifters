import pytest

from app.combat.damage_scaling import scale_resolved_damage
from app.content.catalog import create_drifter, create_enemy_state
from app.player.player_state import PlayerState


@pytest.mark.parametrize(
    "damage,percent,expected",
    (
        (0, 65, 0),
        (1, 65, 1),
        (2, 65, 1),
        (9, 65, 5),
        (10, 65, 6),
        (9, 50, 4),
        (10, 50, 5),
        (9, 100, 9),
    ),
)
def test_resolved_enemy_damage_scaling_uses_floor_and_positive_minimum(
    damage,
    percent,
    expected,
):
    enemy = create_enemy_state("goblin", tier=0)
    drifter = PlayerState(create_drifter("branoc"))

    assert scale_resolved_damage(enemy, drifter, damage, percent) == expected


@pytest.mark.parametrize(
    "source_kind,target_kind",
    (("drifter", "drifter"), ("drifter", "enemy"), ("enemy", "enemy")),
)
def test_damage_scaling_leaves_non_enemy_to_drifter_damage_unchanged(
    source_kind,
    target_kind,
):
    enemy = create_enemy_state("goblin", tier=0)
    drifter = PlayerState(create_drifter("branoc"))
    source = enemy if source_kind == "enemy" else drifter
    target = enemy if target_kind == "enemy" else drifter

    assert scale_resolved_damage(source, target, 17, 65) == 17


@pytest.mark.parametrize(
    "damage,percent",
    ((-1, 65), (1, 0), (1, 101), (True, 65), (1, True), (1.5, 65)),
)
def test_damage_scaling_rejects_invalid_values(damage, percent):
    enemy = create_enemy_state("goblin", tier=0)
    drifter = PlayerState(create_drifter("branoc"))

    with pytest.raises((TypeError, ValueError)):
        scale_resolved_damage(enemy, drifter, damage, percent)
