from pathlib import Path
import sys

ROOT = Path(__file__).parents[1]
for path in (ROOT / "src", ROOT / "tools"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from b2_2g_surface_difficulty_refinement import (
    DAMAGE_PERCENTAGES,
    SEEDS,
    build_case_matrix,
    run_case,
)


def test_case_matrix_pairs_all_drivers_and_azhvielles_cost_profiles():
    cases = build_case_matrix()

    assert len(cases) == 228
    assert {case["damage_percent"] for case in cases} == set(DAMAGE_PERCENTAGES)
    assert {case["seed"] for case in cases} == set(SEEDS)
    assert sum(case["case_group"] == "core" for case in cases) == 192
    assert sum(case["case_group"] == "azh_experimental" for case in cases) == 36
    assert all(case["drifter_id"] == "azhvielle" for case in cases if case["case_group"] == "azh_experimental")


def test_azhvielles_experimental_case_uses_real_cost_override_and_records_pressure(tmp_path):
    summary, trace = run_case(
        "azhvielle",
        damage_percent=75,
        seed=20261204,
        mana_cost_profile="experimental",
        storage_root=tmp_path,
    )

    assert summary["advancement_policy"] == "skills_first"
    assert summary["growth_profile"] == "balanced"
    assert summary["surface_momentum_enabled"] is False
    assert summary["surface_damage_percent"] == 75
    assert trace["spell_costs_seen"] == {
        "Gloamweight Sepulcher": 3,
        "Gravemantle Rupture": 5,
        "Mournglass Bloom": 2,
    }
    assert trace["mana_cost_override_restored"] is True
    assert summary["battle_pressure"]
    assert all("healing_actions" in battle for battle in summary["battle_pressure"])
