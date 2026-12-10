"""Reusable encounter-local scaling for resolved enemy damage."""

from app.combat.combatant import is_enemy_combatant


def validate_damage_retained_percent(retained_percent):
    if isinstance(retained_percent, bool) or not isinstance(retained_percent, int):
        raise TypeError("damage retained percent must be an integer")
    if not 1 <= retained_percent <= 100:
        raise ValueError("damage retained percent must be from 1 through 100")
    return retained_percent


def scale_resolved_damage(source, target, damage, retained_percent):
    """Scale final damage only when an enemy harms a non-enemy combatant."""
    validate_damage_retained_percent(retained_percent)
    if isinstance(damage, bool) or not isinstance(damage, int):
        raise TypeError("resolved damage must be an integer")
    if damage < 0:
        raise ValueError("resolved damage must not be negative")
    if damage == 0 or retained_percent == 100:
        return damage
    if not is_enemy_combatant(source) or is_enemy_combatant(target):
        return damage
    return max(1, damage * retained_percent // 100)


__all__ = ["scale_resolved_damage", "validate_damage_retained_percent"]
