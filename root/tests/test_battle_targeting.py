from types import SimpleNamespace

import pytest

from app.combat.move import TargetType
from app.combat.battle_targeting import (
    enemy_for_target_id,
    enemy_target_for_move,
    living_enemies,
    player_target_for_move,
)


class Combatant:
    def __init__(self, alive=True):
        self.alive = alive

    def is_alive(self):
        return self.alive


class FirstChoice:
    def choice(self, options):
        return tuple(options)[0]


def test_player_targeting_requires_exact_enemy_when_multiple_are_alive():
    player = Combatant()
    enemies = (Combatant(), Combatant())
    enemy_move = SimpleNamespace(target=TargetType.ENEMY)

    assert living_enemies(enemies) == enemies
    with pytest.raises(ValueError, match="exact enemy target"):
        player_target_for_move(enemy_move, player, enemies)


def test_enemy_targeting_uses_live_party_members_and_validates_explicit_targets():
    enemy = Combatant()
    player = Combatant()
    ally = Combatant()
    defeated = Combatant(alive=False)
    move = SimpleNamespace(target=TargetType.ENEMY)

    assert enemy_target_for_move(
        move,
        enemy,
        player,
        party_members=(player, ally, defeated),
        rng=FirstChoice(),
    ) is player
    assert enemy_target_for_move(
        move,
        enemy,
        player,
        party_members=(player, ally, defeated),
        rng=FirstChoice(),
        target=ally,
    ) is ally
    with pytest.raises(ValueError, match="does not belong"):
        enemy_target_for_move(
            move,
            enemy,
            player,
            party_members=(player, ally),
            rng=FirstChoice(),
            target=Combatant(),
        )
    with pytest.raises(ValueError, match="defeated Drifters"):
        enemy_target_for_move(
            move,
            enemy,
            player,
            party_members=(player, ally, defeated),
            rng=FirstChoice(),
            target=defeated,
        )


def test_enemy_target_ids_remain_bound_to_their_battle():
    enemy = Combatant()

    assert enemy_for_target_id("enemy_1", ("enemy_1",), (enemy,)) is enemy
    with pytest.raises(ValueError, match="does not belong to this Battle"):
        enemy_for_target_id("enemy_2", ("enemy_1",), (enemy,))
