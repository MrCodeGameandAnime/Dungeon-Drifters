import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
TOOL_DIR = ROOT / "tools"
for path in (ROOT / "src", TOOL_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import b2_2f_surface_difficulty_calibration as calibration
import b2_starting_viability_audit as viability


def test_resolved_damage_scale_uses_floor_rounding_and_one_damage_minimum():
    assert calibration.scale_resolved_damage(23, 80) == 18
    assert calibration.scale_resolved_damage(23, 65) == 14
    assert calibration.scale_resolved_damage(23, 50) == 11
    assert calibration.scale_resolved_damage(1, 50) == 1
    assert calibration.scale_resolved_damage(0, 50) == 0


def test_surface_damage_scope_scales_final_enemy_hit_after_normal_resolution():
    from app.combat import resolver
    from app.combat.move import MoveKind
    from app.content.catalog import create_enemy_state
    from app.game.new_game import create_new_game

    source = create_enemy_state("goblin")
    base_target = create_new_game("branoc").player_state
    move = next(move for move in source.combat_moves if move.kind is MoveKind.DAMAGE)
    resolved = resolver._landed_damage(source, base_target, move, combat_state=None)

    scaled_source = create_enemy_state("goblin")
    scaled_target = create_new_game("branoc").player_state
    with calibration.resolved_surface_damage_scope(65):
        actual = resolver._apply_damage(
            scaled_source,
            scaled_target,
            move,
            combat_state=None,
        )

    assert actual == max(1, resolved * 65 // 100)


def test_surface_damage_scope_does_not_scale_player_attributed_damage():
    from app.combat import resolver
    from app.combat.move import MoveKind
    from app.game.new_game import create_new_game

    source = create_new_game("branoc").player_state
    target = create_new_game("azhvielle").player_state
    move = next(move for move in source.combat_moves if move.kind is MoveKind.DAMAGE)
    resolved = resolver._landed_damage(source, target, move, combat_state=None)

    scaled_source = create_new_game("branoc").player_state
    scaled_target = create_new_game("azhvielle").player_state
    with calibration.resolved_surface_damage_scope(50):
        actual = resolver._apply_damage(
            scaled_source,
            scaled_target,
            move,
            combat_state=None,
        )

    assert actual == resolved


def test_surface_damage_scope_scales_enemy_attributed_poison_only():
    from app.combat.status_state import StatusState
    from app.content.catalog import create_enemy_state
    from app.game.new_game import create_new_game

    source = create_enemy_state("goblin")
    target = create_new_game("branoc").player_state
    hp_before = target.health.current
    status = StatusState()
    status.apply_poison(source, target)
    tick_damage = status.poison_status(target).damage_per_tick

    with calibration.resolved_surface_damage_scope(50):
        status._advance_poison(target)

    assert target.health.current == hp_before - max(1, tick_damage * 50 // 100)


def test_surface_enemy_hp_scale_changes_only_encounter_instance():
    from app.content.catalog import create_enemy_state, get_enemy_spec

    enemy = create_enemy_state("goblin")
    authored = get_enemy_spec("goblin")
    original_maximum = enemy.health.maximum
    enemy.health.current = max(1, original_maximum - 3)

    viability.scale_surface_enemy_health((enemy,), 65)

    assert enemy.health.maximum == max(1, original_maximum * 65 // 100)
    assert enemy.health.current == max(1, (original_maximum - 3) * 65 // 100)
    assert get_enemy_spec("goblin") is authored
    assert authored.hp == original_maximum


def test_surface_enemy_hp_scale_rejects_invalid_percent_without_mutation():
    from types import SimpleNamespace

    enemy = SimpleNamespace(health=SimpleNamespace(current=20, maximum=30))

    for percent in (0, 101, True, 65.0):
        try:
            viability.scale_surface_enemy_health((enemy,), percent)
        except ValueError:
            pass
        else:
            raise AssertionError(f"invalid HP scale accepted: {percent!r}")

    assert (enemy.health.current, enemy.health.maximum) == (20, 30)
