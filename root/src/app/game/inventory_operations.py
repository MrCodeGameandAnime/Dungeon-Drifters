"""Renderer-neutral shared/carry inventory and consumable operations."""

from app.game.game_state import GameState
from app.game.hub_economy import HubEconomyService


def load_carried_supplies(game_state, *, item_id, quantity):
    _require_game_state(game_state)
    return HubEconomyService(game_state).load(item_id=item_id, quantity=quantity)


def unload_carried_supplies(game_state, *, item_id, quantity):
    _require_game_state(game_state)
    return HubEconomyService(game_state).unload(item_id=item_id, quantity=quantity)


def carried_consumable_unavailable_reason(game_state, item_id, drifter_id):
    _require_game_state(game_state)
    try:
        target = game_state.member_for_drifter_id(drifter_id)
    except (TypeError, ValueError):
        return "target_not_recruited"
    return game_state.party_state.carried_consumable_unavailable_reason(
        item_id,
        target,
        deployed_members=game_state.active_party_members,
    )


def use_carried_consumable(game_state, item_id, drifter_id):
    reason = carried_consumable_unavailable_reason(game_state, item_id, drifter_id)
    if reason is not None:
        return (False, item_id, drifter_id, 0, reason)
    target = game_state.member_for_drifter_id(drifter_id)
    resource = target.health if item_id == "healing_potion" else target.mana_resource
    before = resource.current
    use = (
        game_state.party_state.use_healing_potion
        if item_id == "healing_potion"
        else game_state.party_state.use_mana_potion
    )
    if not use(target, deployed_members=game_state.active_party_members):
        return (False, item_id, drifter_id, 0, "unavailable")
    return (True, item_id, drifter_id, resource.current - before, None)


def _require_game_state(game_state):
    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState")


__all__ = [
    "carried_consumable_unavailable_reason",
    "load_carried_supplies",
    "unload_carried_supplies",
    "use_carried_consumable",
]
