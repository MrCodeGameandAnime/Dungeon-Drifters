"""Outing reward values and deterministic payout calculations."""

from app.game.value_validation import item_stacks, nonnegative_int
from app.player.scaling import secured_xp_bonus_bps_from_intuition


class OutingRewards:
    def __init__(self, experience=0, gold=0, items=None):
        self._experience = nonnegative_int("experience", experience)
        self._gold = nonnegative_int("gold", gold)
        self._items = item_stacks({} if items is None else items)

    @property
    def experience(self):
        return self._experience

    @property
    def gold(self):
        return self._gold

    @property
    def items(self):
        return dict(self._items)

    def snapshot(self):
        return {
            "experience": self.experience,
            "gold": self.gold,
            "items": self.items,
        }

    @classmethod
    def from_snapshot(cls, snapshot):
        return cls(
            experience=snapshot["experience"],
            gold=snapshot["gold"],
            items=snapshot["items"],
        )


def standard_floor_payout(
    rewards,
    *,
    active_party_size,
    xp_multiplier_percent,
    partial,
):
    denominator = 100 * active_party_size * (2 if partial else 1)
    experience_each = rewards.experience * xp_multiplier_percent // denominator
    gold = rewards.gold
    if partial:
        gold = (gold + 1) // 2
    return OutingRewards(
        experience=experience_each * active_party_size,
        gold=gold,
        items=rewards.items,
    )


def floor_five_approach_payout(rewards, *, active_party_size, partial):
    denominator = active_party_size * (2 if partial else 1)
    experience_each = rewards.experience // denominator
    gold = rewards.gold
    if partial:
        gold = (gold + 1) // 2
    return OutingRewards(
        experience=experience_each * active_party_size,
        gold=gold,
        items=rewards.items,
    )


def secured_xp_awards(party_members, secured_experience):
    if not party_members:
        raise ValueError("secured XP requires at least one eligible Drifter")
    experience_each = secured_experience // len(party_members)
    awards = []
    for member in party_members:
        intuition_bonus_bps = secured_xp_bonus_bps_from_intuition(
            member.effective_stat("intuition")
        )
        award = experience_each + (
            experience_each * intuition_bonus_bps // 10000
        )
        member.exp_state.validate_gain_amount(award)
        awards.append(award)
    return tuple(awards)


__all__ = [
    "OutingRewards",
    "floor_five_approach_payout",
    "secured_xp_awards",
    "standard_floor_payout",
]
