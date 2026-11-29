from app.game.outing_rewards import (
    OutingRewards,
    floor_five_approach_payout,
    standard_floor_payout,
)
from app.game.party_state import OutingRewards as PartyStateOutingRewards


def test_party_state_keeps_compatibility_export_for_outing_rewards():
    assert PartyStateOutingRewards is OutingRewards


def test_standard_floor_payout_preserves_partial_xp_gold_and_items():
    rewards = OutingRewards(1200, 11, {"medicinal_herb": 2})

    payout = standard_floor_payout(
        rewards,
        active_party_size=2,
        xp_multiplier_percent=50,
        partial=True,
    )

    assert payout.snapshot() == {
        "experience": 300,
        "gold": 6,
        "items": {"medicinal_herb": 2},
    }


def test_floor_five_approach_payout_preserves_its_distinct_xp_formula():
    rewards = OutingRewards(1200, 11, {"spirit_relic": 1})

    payout = floor_five_approach_payout(
        rewards,
        active_party_size=2,
        partial=True,
    )

    assert payout.snapshot() == {
        "experience": 600,
        "gold": 6,
        "items": {"spirit_relic": 1},
    }
