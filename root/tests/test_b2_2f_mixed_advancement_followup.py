from pathlib import Path
import sys
import tempfile

import pytest

ROOT = Path(__file__).parents[1]
for path in (ROOT / "src", ROOT / "tools"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from b2_2f_mixed_advancement_followup import (
    run_mixed_advancement_study,
    run_mixed_case,
)


@pytest.mark.parametrize(
    ("drifter_id", "profile_id", "role_stat", "split"),
    (
        ("branoc", "skill_balanced", "strength", "even"),
        ("azhvielle", "skill_tempered", "intelligence", "role_favored"),
    ),
)
def test_mixed_advancement_buys_skills_and_invests_in_constitution_and_role(
    drifter_id, profile_id, role_stat, split
):
    with tempfile.TemporaryDirectory(prefix="dd-b2-2f-mixed-test-") as root:
        summary, trace = run_mixed_case(
            drifter_id,
            profile_id,
            seed=20261204,
            storage_root=Path(root),
        )

    purchases = [
        event["skill_id"]
        for event in trace["progression_events"]
        if event["type"] == "skill_purchase"
    ]
    stat_counts = {}
    for event in trace["progression_events"]:
        if event["type"] == "stat_increase":
            stat_counts[event["stat"]] = stat_counts.get(event["stat"], 0) + 1

    assert purchases == [f"{drifter_id}_a01", f"{drifter_id}_p01"]
    assert stat_counts["constitution"] > 0
    assert stat_counts[role_stat] > 0
    if split == "even":
        assert abs(stat_counts["constitution"] - stat_counts[role_stat]) <= 1
    else:
        assert stat_counts[role_stat] >= 2 * stat_counts["constitution"]
    assert summary["surface_damage_percent"] == 50
    assert summary["surface_momentum_enabled"] is False


def test_followup_rejects_original_three_seed_coverage(tmp_path):
    with pytest.raises(ValueError, match="more than the original three seeds"):
        run_mixed_advancement_study(
            seeds=(20261201, 20261202, 20261203),
            storage_root=tmp_path,
        )


def test_followup_rejects_duplicate_seed_observations(tmp_path):
    with pytest.raises(ValueError, match="paired seeds must be unique"):
        run_mixed_advancement_study(
            seeds=(20261201, 20261202, 20261201, 20261203),
            storage_root=tmp_path,
        )
