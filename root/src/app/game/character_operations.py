"""Renderer-neutral exact-Drifter progression and respec operations."""

from app.game.game_state import GameState
from app.game.respec import RespecService


def increase_character_stat(game_state, drifter_id, stat_name):
    return _available_member(game_state, drifter_id).increase_permanent_stat(
        stat_name
    )


def purchase_character_skill(game_state, drifter_id, skill_id):
    return _available_member(game_state, drifter_id).purchase_advancement(skill_id)


def equip_character_move(game_state, drifter_id, move_id, *, slot):
    return _available_member(game_state, drifter_id).equip_normal_move(
        move_id,
        slot=slot,
    )


def preview_character_respec(game_state, drifter_id, *, save_port):
    _require_game_state(game_state)
    return RespecService(save_port=save_port).preview(game_state, drifter_id)


def respec_character(game_state, drifter_id, *, save_port, confirmed):
    _require_game_state(game_state)
    return RespecService(save_port=save_port).respec(
        game_state,
        drifter_id,
        confirmed=confirmed,
    )


def _available_member(game_state, drifter_id):
    _require_game_state(game_state)
    try:
        member = game_state.member_for_drifter_id(drifter_id)
    except (TypeError, ValueError) as error:
        raise ValueError("Drifter is not recruited") from error
    if not any(member is available for available in game_state.members_available_to_party):
        raise ValueError("Drifter is not available in this phase")
    return member


def _require_game_state(game_state):
    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState")


__all__ = [
    "equip_character_move",
    "increase_character_stat",
    "preview_character_respec",
    "purchase_character_skill",
    "respec_character",
]
