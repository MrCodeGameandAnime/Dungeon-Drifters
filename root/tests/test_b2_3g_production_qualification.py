from tools.b2_3g_production_qualification import _journey_summary
from app.player.progression import xp_required_for_next_level


def test_journey_summary_derives_total_experience_from_level_state():
    scenario = {
        "battles": [{"node_id": "surface_goblin_solo", "winner": "player"}],
        "scenario_id": "branoc-qualified-seed",
        "drifter_id": "branoc",
        "seed": 20261201,
        "stop_reason": "hub_reached",
        "first_recruitment": {
            "shared_gold": 75,
            "cost": 65,
            "affordable": True,
        },
        "end": {
            "health": {"current": 90},
            "mana": {"current": 20},
            "shared_gold": 75,
            "level": 3,
            "xp_into_level": 17,
        },
        "start": {"shared_gold": 0},
    }

    summary = _journey_summary(scenario)

    assert summary["ending_level"] == 3
    assert summary["total_experience"] == (
        xp_required_for_next_level(1)
        + xp_required_for_next_level(2)
        + 17
    )
