"""Rebuild authoritative runtime state from a validated save document."""

from app.content.catalog import (
    create_weapon_from_persistence_key,
    get_drifter_spec_by_choice,
)
from app.game.expedition_state import ExpeditionState
from app.game.game_state import GameState
from app.game.overworld_state import OverworldState
from app.game.party_state import PartyState
from app.game.story_state import StoryState
from app.game.world_state import WorldState
from app.persistence.save_document_primitives import (
    SaveStateValidationError,
    _require_exact_keys,
    _require_mapping,
)
from app.player.character_run_state import (
    CharacterRunCheckpoint,
    InfusionKind,
    PreparedPayloadId,
    RunItemId,
)
from app.player.player_state import PlayerState


def reconstruct_validated_game_state(document, *, require_active_run_scope):
    try:
        profile = _canonical_profile(document["player"])
        character = profile.create_character()
        player = _reconstruct_player(character, document["player"])
        story = StoryState.from_snapshot(document["story"])
        world = WorldState.from_snapshot(document["world"])
        overworld = OverworldState.from_snapshot(document["overworld"])
        companions = tuple(
            _reconstruct_player(
                _canonical_profile(snapshot).create_character(),
                snapshot,
            )
            for snapshot in document["party"]["companions"]
        )
        party = PartyState.from_snapshot(
            document["party"],
            companions=companions,
            require_active_run_scope=require_active_run_scope,
        )
        return GameState.from_persistent_parts(
            player,
            story,
            world,
            overworld,
            document["metadata"],
            party,
            ExpeditionState.from_snapshot(document["expedition"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        if isinstance(error, SaveStateValidationError):
            raise
        raise SaveStateValidationError(
            f"save reconstruction failed: {error}"
        ) from error


def _reconstruct_player(character, snapshot):
    inventory_items = tuple(
        _reconstruct_item(item, "player.inventory")
        for item in snapshot["inventory"]
    )
    equipment_items = {
        slot: _reconstruct_equipment_item(item, f"player.equipment.{slot}")
        for slot, item in snapshot["equipment"].items()
    }
    run_state = snapshot["run_state"]
    checkpoint = CharacterRunCheckpoint(
        inventory=tuple(
            (RunItemId(item_id), quantity)
            for item_id, quantity in run_state["inventory"].items()
        ),
        prepared_payloads=tuple(
            (
                PreparedPayloadId(payload_id),
                None if infusion is None else InfusionKind(infusion),
            )
            for payload_id, infusion in run_state["prepared_payloads"].items()
        ),
    )
    return PlayerState.from_persistent_snapshot(
        character,
        snapshot,
        inventory_items=inventory_items,
        equipment_items=equipment_items,
        run_checkpoint=checkpoint,
    )


def _canonical_profile(player_snapshot):
    identity = player_snapshot["identity"]
    _require_mapping(identity, "player.identity")
    _require_exact_keys(
        identity,
        {"display_name", "full_display_name", "archetype_name", "profile"},
        "player.identity",
    )
    profile_data = identity["profile"]
    _require_mapping(profile_data, "player.identity.profile")
    _require_exact_keys(
        profile_data,
        {"choice", "short_name", "display_name"},
        "player.identity.profile",
    )
    if not isinstance(profile_data["choice"], str):
        raise SaveStateValidationError("profile choice must be a string")
    profile = get_drifter_spec_by_choice(profile_data["choice"])
    if profile is None:
        raise SaveStateValidationError(
            f"unknown character profile: {profile_data['choice']!r}"
        )
    if profile_data != {
        "choice": profile.choice,
        "short_name": profile.short_name,
        "display_name": profile.display_name,
    }:
        raise SaveStateValidationError("character profile identity is not canonical")
    character = profile.create_character()
    if identity["display_name"] != character.display_name:
        raise SaveStateValidationError("character display name is not canonical")
    if identity["full_display_name"] != character.full_display_name:
        raise SaveStateValidationError("character full display name is not canonical")
    if identity["archetype_name"] != character.archetype_name:
        raise SaveStateValidationError("character archetype is not canonical")
    return profile


def _reconstruct_item(item, path):
    if isinstance(item, dict):
        return _reconstruct_weapon(item, path)
    if isinstance(item, (str, bool, int, float)) or item is None:
        return item
    raise SaveStateValidationError(f"{path} contains an unsupported item")


def _reconstruct_equipment_item(item, path):
    if item is None:
        return None
    if not isinstance(item, dict):
        raise SaveStateValidationError(f"{path} must be a known weapon or null")
    return _reconstruct_weapon(item, path)


def _reconstruct_weapon(payload, path):
    weapon_type = payload.get("type")
    if not isinstance(weapon_type, str):
        raise SaveStateValidationError(f"{path}.type must be a known weapon type")
    try:
        weapon = create_weapon_from_persistence_key(weapon_type)
    except ValueError as error:
        raise SaveStateValidationError(
            f"{path} contains an unknown weapon type"
        ) from error

    if payload != _weapon_payload(weapon):
        raise SaveStateValidationError(f"{path} does not match authored weapon data")
    return weapon


def _weapon_payload(weapon):
    return {
        "type": weapon.persistence_key,
        "name": weapon.name,
        "weapon_type": weapon.weapon_type,
        "intended_wielder": weapon.intended_wielder,
        "stat_bonuses": weapon.stat_bonuses,
        "value": weapon.value,
        "description": weapon.description,
    }
