import importlib.util
import sys
from pathlib import Path


TOOL_PATH = Path(__file__).parents[1] / "tools" / "b2_2e_surface_encounter_pressure.py"
SPEC = importlib.util.spec_from_file_location(
    "b2_2e_surface_encounter_pressure",
    TOOL_PATH,
)
b2_2e_surface_encounter_pressure = importlib.util.module_from_spec(SPEC)
sys.modules["b2_2e_surface_encounter_pressure"] = b2_2e_surface_encounter_pressure
SPEC.loader.exec_module(b2_2e_surface_encounter_pressure)


def test_surface_counterfactuals_are_exact_and_leave_authored_encounters_unchanged():
    from app.content.catalog import get_encounter_spec

    expected = {
        "authored": {},
        "warrior_pair_one_goblin": {
            "surface_warrior_pair": ("goblin", "goblin_warrior"),
        },
        "shaman_pair_one_goblin": {
            "surface_shaman_pair": ("goblin", "goblin_shaman"),
        },
        "lord_without_warrior": {
            "surface_goblin_lord": ("goblin_lord", "goblin"),
        },
        "combined": {
            "surface_warrior_pair": ("goblin", "goblin_warrior"),
            "surface_shaman_pair": ("goblin", "goblin_shaman"),
            "surface_goblin_lord": ("goblin_lord", "goblin"),
        },
    }

    for variant_id, overrides in expected.items():
        assert b2_2e_surface_encounter_pressure.composition_overrides(
            variant_id
        ) == overrides

    assert get_encounter_spec("surface_warrior_pair").enemy_archetype_ids == (
        "goblin_warrior",
        "goblin_warrior",
    )
    assert get_encounter_spec("surface_shaman_pair").enemy_archetype_ids == (
        "goblin_shaman",
        "goblin_shaman",
    )
    assert get_encounter_spec("surface_goblin_lord").enemy_archetype_ids == (
        "goblin_lord",
        "goblin",
        "goblin_warrior",
    )
    assert b2_2e_surface_encounter_pressure.CHARACTER_PLANS["azhvielle"][0] == (
        "freeze_budgeted"
    )
    assert b2_2e_surface_encounter_pressure.AZH_ARCANE_TARGET_CASES == (
        ("authored", "boss_adds_first"),
        ("authored", "boss_lord_first"),
        ("lord_without_warrior", "boss_adds_first"),
        ("lord_without_warrior", "boss_lord_first"),
    )


def test_composition_reward_ledger_uses_authored_base_rewards_and_drops():
    assert b2_2e_surface_encounter_pressure.composition_reward_delta(
        "warrior_pair_one_goblin"
    ) == {"experience": -20, "gold": -2, "items": {}}
    assert b2_2e_surface_encounter_pressure.composition_reward_delta(
        "shaman_pair_one_goblin"
    ) == {"experience": -50, "gold": -4, "items": {}}
    assert b2_2e_surface_encounter_pressure.composition_reward_delta(
        "lord_without_warrior"
    ) == {"experience": -60, "gold": -5, "items": {"goblin_scrap": -1}}
    assert b2_2e_surface_encounter_pressure.composition_reward_delta(
        "combined"
    ) == {"experience": -130, "gold": -11, "items": {"goblin_scrap": -1}}


def test_actual_gold_delta_includes_outing_gold_banked_at_hub_return():
    before = {"player_gold": 57, "shared_gold": 0}
    after = {"player_gold": 0, "shared_gold": 75}

    assert b2_2e_surface_encounter_pressure.actual_gold_delta(before, after) == 18


def test_azh_boss_audit_tracks_arcane_setup_payoff_and_decision_pressure():
    attempt = {
        "battle_start": {
            "player": {
                "moves": [
                    {
                        "name": "Gravemantle Rupture",
                        "power": 17,
                        "accuracy": 80,
                        "resource_cost": 12,
                    },
                    {
                        "name": "Gloamweight Sepulcher",
                        "power": 15,
                        "accuracy": 86,
                        "resource_cost": 8,
                    },
                ],
            },
            "enemies": [
                {
                    "archetype_id": "goblin_lord",
                    "attributes": {"constitution": 10, "spirit": 7},
                },
            ],
        },
        "turns": [
            {
                "commands": [
                    {"action": "attack", "move": "Gravemantle Rupture"},
                ],
                "events": [
                    {
                        "actor": "Azhvielle",
                        "action": "Gravemantle Rupture",
                        "target": "Goblin Lord",
                        "type": "damage",
                        "amount": 14,
                        "hit": True,
                        "outcomes": [
                            {"type": "break_applied"},
                            {"type": "overcharge_gained"},
                        ],
                    },
                ],
            },
            {
                "commands": [
                    {"action": "heal"},
                    {"action": "attack", "move": "Gloamweight Sepulcher"},
                ],
                "events": [
                    {
                        "actor": "Azhvielle",
                        "action": "Gloamweight Sepulcher",
                        "target": "Goblin Lord",
                        "type": "damage",
                        "amount": 28,
                        "hit": True,
                        "outcomes": [
                            {"type": "overcharge_consumed"},
                            {"type": "break_cleared"},
                        ],
                    },
                ],
            },
            {
                "commands": [{"action": "defend"}],
                "events": [],
            },
        ],
    }

    summary = b2_2e_surface_encounter_pressure.summarize_azh_lord_attempt(attempt)

    assert summary["enemy_base_mitigation"] == {
        "physical": 2,
        "magical": 1,
        "hybrid": 2,
    }
    assert summary["arcane_setup_count"] == 1
    assert summary["arcane_payoff_count"] == 1
    assert summary["arcane_payoff_same_target_count"] == 1
    assert summary["move_damage"] == {
        "Gravemantle Rupture": 14,
        "Gloamweight Sepulcher": 28,
    }
    assert summary["healing_actions"] == 1
    assert summary["defend_actions"] == 1
