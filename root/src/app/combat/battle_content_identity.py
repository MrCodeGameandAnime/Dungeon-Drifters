"""Canonical content identities for renderer-neutral battle projections."""


def combatant_content_id(combatant):
    drifter_id = getattr(combatant, "drifter_id", None)
    if isinstance(drifter_id, str):
        return drifter_id
    profile = getattr(getattr(combatant, "character", None), "profile", None)
    if profile is not None:
        from app.content.drifter_identity import canonical_drifter_id

        return canonical_drifter_id(profile)
    archetype_id = getattr(combatant, "archetype_id", None)
    return archetype_id if isinstance(archetype_id, str) else None


def authored_move_content_id_for(combatant, move_key):
    for ordinal, move in enumerate(combatant.combat_moves, start=1):
        if move.name != move_key:
            continue
        if getattr(combatant, "character", None) is not None:
            from app.player.advancement_state import move_id_for_name

            drifter_id = combatant_content_id(combatant)
            starting_id = move_id_for_name(drifter_id, move.name)
            starting_ids = (
                combatant._advancement_state.starting_normal_move_ids
                + combatant._advancement_state.starting_super_move_ids
            )
            if starting_id in starting_ids:
                return starting_id
            from app.content.advancement_combat_spec import get_advancement_move

            for skill_id in combatant.purchased_active_skill_ids:
                if get_advancement_move(skill_id).name == move.name:
                    return skill_id
            return starting_id
        archetype_id = combatant_content_id(combatant)
        if archetype_id is not None:
            slug = _content_id_slug(move.name)
            if slug:
                return "enemy_%s_move_%s" % (archetype_id, slug)
            return "enemy_%s_move_%s" % (archetype_id, ordinal)
        return None
    return None


def _content_id_slug(value):
    parts = []
    separator = False
    for character in value.lower():
        if "a" <= character <= "z" or "0" <= character <= "9":
            parts.append(character)
            separator = False
        elif parts and not separator:
            parts.append("_")
            separator = True
    return "".join(parts).strip("_")
