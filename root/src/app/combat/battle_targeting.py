"""Deterministic target selection and battle target identity checks."""

from app.combat.move import TargetType


def living_enemies(enemies):
    return tuple(enemy for enemy in enemies if enemy.is_alive())


def player_target_for_move(move, player_state, enemies):
    if move.target == TargetType.ENEMY:
        available = living_enemies(enemies)
        if len(available) == 1:
            return available[0]
        if not available:
            raise ValueError("no living enemy is available")
        raise ValueError("an exact enemy target is required")
    if move.target == TargetType.SELF:
        return player_state
    raise ValueError(f"Unsupported player move target: {move.target!r}")


def enemy_target_for_move(
    move,
    enemy,
    player_state,
    *,
    party_members,
    rng,
    target=None,
):
    if move.target == TargetType.ENEMY:
        if target is not None:
            if party_members is not None:
                valid_target = any(target is member for member in party_members)
            else:
                valid_target = target is player_state
            if not valid_target:
                raise ValueError("enemy target does not belong to this party")
            if not target.is_alive():
                raise ValueError("defeated Drifters cannot be targeted")
            return target
        if party_members is not None:
            living_party = tuple(
                member for member in party_members if member.is_alive()
            )
            if not living_party:
                raise ValueError("no living Drifter is available")
            return rng.choice(living_party)
        return player_state
    if move.target == TargetType.SELF:
        return enemy
    raise ValueError(f"Unsupported enemy move target: {move.target!r}")


def enemy_for_target_id(target_id, enemy_target_ids, enemies):
    for current_id, enemy in zip(enemy_target_ids, enemies):
        if current_id == target_id:
            return enemy
    raise ValueError("target ID does not belong to this Battle")
