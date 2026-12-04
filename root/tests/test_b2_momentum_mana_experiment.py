import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
for path in (ROOT / "src", TOOLS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from app.combat.momentum import MomentumState
from app.game.new_game import create_new_game
from app.player.progression import xp_required_for_next_level

import b2_chronological_campaign_audit as chronological
import b2_starting_viability_audit as viability


def test_experiment_configs_pin_the_four_requested_combinations():
    assert viability.EXPERIMENT_CONFIGS == {
        "C0": {"surface_momentum_enabled": True, "mana_cost_profile": "current"},
        "C1": {"surface_momentum_enabled": False, "mana_cost_profile": "current"},
        "C2": {"surface_momentum_enabled": True, "mana_cost_profile": "experimental"},
        "C3": {"surface_momentum_enabled": False, "mana_cost_profile": "experimental"},
    }


def test_disabled_momentum_has_no_accumulation_or_faction_bonuses():
    meter = viability._momentum_for_experiment("surface", False)

    assert meter.position == MomentumState.NEUTRAL_POSITION
    assert meter.shift(-2) == MomentumState.NEUTRAL_POSITION
    assert meter.shift(4) == MomentumState.NEUTRAL_POSITION
    for is_enemy in (False, True):
        assert meter.advantage_for(is_enemy) == 0
        assert meter.critical_bonus_percent_points(is_enemy) == 0
        assert meter.outgoing_damage_bonus_percent(is_enemy) == 0
        assert meter.incoming_mitigation_percent(is_enemy) == 0
    assert meter.position == MomentumState.NEUTRAL_POSITION


def test_momentum_override_is_surface_only():
    surface_meter = viability._momentum_for_experiment("surface", False)
    assert type(surface_meter) is MomentumState
    assert surface_meter.enabled is False
    for route_id in ("floor_one", "floor_two", "floor_three", "floor_four", "floor_five_approach", "floor_five_reunion"):
        meter = viability._momentum_for_experiment(route_id, False)
        assert type(meter) is MomentumState
        assert meter.enabled is True
        assert meter.shift(1) == MomentumState.NEUTRAL_POSITION + 1


def test_experimental_spell_costs_preserve_every_other_authored_move_field():
    player = create_new_game("azhvielle").player_state
    original = tuple(player.character.combat_moves)

    saved = viability._apply_mana_cost_profile(player, "experimental")
    by_name = {move.name: move for move in player.combat_moves}
    expected = {
        "Gloamweight Sepulcher": 3,
        "Mournglass Bloom": 2,
        "Gravemantle Rupture": 5,
    }
    for name, cost in expected.items():
        changed = by_name[name]
        authored = next(move for move in original if move.name == name)
        assert changed.resource_cost == cost
        assert changed.power == authored.power
        assert changed.accuracy == authored.accuracy
        assert changed.mechanic == authored.mechanic
        assert changed.scales_with == authored.scales_with
        assert changed.frost_backlash == authored.frost_backlash

    viability._restore_mana_cost_profile(player, saved)
    assert tuple(player.character.combat_moves) == original


def test_experimental_cost_profile_does_not_touch_other_drifters():
    player = create_new_game("branoc").player_state
    original = tuple(player.character.combat_moves)

    saved = viability._apply_mana_cost_profile(player, "experimental")

    assert saved is None
    assert tuple(player.character.combat_moves) == original


def test_balanced_growth_profile_alternates_constitution_and_role_primary():
    cases = {
        "branoc": ("constitution", "strength"),
        "azhvielle": ("constitution", "intelligence"),
        "zhaivra": ("constitution", "dexterity"),
        "joruun": ("constitution", "spirit"),
    }
    for drifter_id, cycle in cases.items():
        assert [
            chronological._growth_stat_for_point(
                drifter_id,
                "balanced",
                index,
                set(cycle),
            )
            for index in range(4)
        ] == [cycle[0], cycle[1], cycle[0], cycle[1]]


def test_experiment_grid_pairs_same_character_seed_growth_and_strategy(monkeypatch, tmp_path):
    calls = []

    def run_scenario(drifter_id, strategy_id, **kwargs):
        calls.append((drifter_id, strategy_id, kwargs))
        return {
            "drifter_id": drifter_id,
            "strategy_id": strategy_id,
            "seed": kwargs["seed"],
            "growth_profile": kwargs["growth_profile"],
            "experiment_id": kwargs["experiment_id"],
        }

    monkeypatch.setattr(viability, "run_surface_viability_scenario", run_scenario)
    result = viability.run_momentum_mana_experiment(
        seeds=(11, 22),
        growth_profiles=("constitution_first", "specialist", "balanced"),
        storage_root=tmp_path,
    )

    assert len(calls) == 4 * 5 * 3 * 2
    by_key = {}
    for drifter_id, strategy_id, kwargs in calls:
        key = (drifter_id, strategy_id, kwargs["growth_profile"], kwargs["seed"])
        by_key.setdefault(key, set()).add(kwargs["experiment_id"])
    assert len(by_key) == 5 * 3 * 2
    assert all(configs == set(viability.EXPERIMENT_CONFIGS) for configs in by_key.values())
    assert result["paired_comparison"] is True
    assert result["seeds"] == [11, 22]
    assert result["growth_profiles"] == ["constitution_first", "specialist", "balanced"]
    assert len(result["scenarios"]) == len(calls)
    assert {call[1] for call in calls if call[0] == "azhvielle"} == {
        "freeze_budgeted",
        "arcane_loop",
    }


def test_experiment_move_costs_restore_after_surface_stall(tmp_path):
    result = viability.run_surface_viability_scenario(
        "azhvielle",
        "freeze_budgeted",
        seed=20261201,
        growth_profile="specialist",
        surface_momentum_enabled=False,
        mana_cost_profile="experimental",
        max_failures_per_encounter=1,
        storage_root=tmp_path,
    )

    assert result["surface_momentum_enabled"] is False
    assert result["mana_cost_profile"] == "experimental"
    assert result["mana_cost_override_restored"] is True
    assert result["battles"]
    assert all(row["momentum"]["mode"] == "disabled" for row in result["battles"])
    assert all(row["momentum"]["positions"] == [5] for row in result["battles"])
    assert sum(row["casts"] for row in result["spell_usage"].values()) > 0
    assert sum(row["mana_spent"] for row in result["spell_usage"].values()) > 0
    assert set(result["spell_costs_seen"].values()).issubset({2, 3, 5})


def test_azh_arcane_overcharge_policy_uses_authoritative_experimental_moves(tmp_path):
    result = viability.run_surface_viability_scenario(
        "azhvielle",
        "arcane_loop",
        seed=20261201,
        growth_profile="specialist",
        surface_momentum_enabled=True,
        mana_cost_profile="experimental",
        max_failures_per_encounter=1,
        storage_root=tmp_path,
    )

    assert result["battles"]
    assert sum(row["casts"] for row in result["spell_usage"].values()) > 0
    assert result["spell_usage"]["Gravemantle Rupture"]["casts"] > 0
    assert result["spell_usage"]["Gloamweight Sepulcher"]["casts"] > 0
    assert result["mana_cost_override_restored"] is True
    assert result["spell_costs_seen"] == {
        "Gloamweight Sepulcher": 3,
        "Mournglass Bloom": 2,
        "Gravemantle Rupture": 5,
    }


def test_cumulative_xp_reference_remains_authoritative():
    player = create_new_game("branoc").player_state
    threshold = xp_required_for_next_level(1)
    player.gain_experience(threshold + 7)

    assert viability._cumulative_experience(player) == threshold + 7
