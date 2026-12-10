"""Battle item targeting and authoritative inventory dispatch."""

from app.content.drifter_identity import canonical_drifter_id
from app.combat.result import MoveResult


def use_battle_potion(party_state, party_members, *, item_id, target_id):
    if party_state is None or item_id not in {"healing_potion", "mana_potion"}:
        return None

    target = None
    for member in party_members:
        if (
            f"drifter_{canonical_drifter_id(member.character.profile)}"
            == target_id
        ):
            target = member
            break
    if target is None:
        return None

    is_healing = item_id == "healing_potion"
    resource = target.health if is_healing else target.mana_resource
    before_restoring = resource.current
    use_potion = (
        party_state.use_healing_potion
        if is_healing
        else party_state.use_mana_potion
    )
    if not use_potion(target, deployed_members=tuple(party_members)):
        return None

    result = MoveResult(
        accepted=True,
        hit=True,
        move_name="Healing Potion" if is_healing else "Mana Potion",
        resource_spent=0,
        damage=0,
        healing=resource.current - before_restoring,
        statuses_applied=(),
        reason=None,
    )
    return target, result


def consume_smoke_bomb_for_escape(party_state, allowed):
    return bool(
        allowed
        and party_state is not None
        and party_state.consume_carried_supplies({"smoke_bomb": 1})
    )
