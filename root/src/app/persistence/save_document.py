"""Compatibility facade for canonical save documents and reconstruction."""

from copy import deepcopy

from app.content.catalog import get_known_permanent_discovery_source
from app.game.game_state import GameState
from app.persistence import save_reconstruction
from app.persistence.save_document_migrations import *
from app.persistence.save_document_primitives import (
    SaveStateValidationError,
    _require_int,
    _validate_plain_document,
)
from app.persistence.save_document_schema import *
from app.persistence.save_document_validation import _validate_document
from app.persistence.save_document_relationships import (
    _validate_route_party_relationship,
)
from app.persistence.save_reconstruction import _canonical_profile


def build_save_document(game_state):
    if not isinstance(game_state, GameState):
        raise TypeError("game_state must be a GameState instance")

    source = deepcopy(game_state.snapshot())
    _require_int(source.get("schema_version"), "game.schema_version")
    player = source.get("player")
    if not isinstance(player, dict):
        raise SaveStateValidationError("game.player must be an object")
    identity = player.get("identity")
    if not isinstance(identity, dict):
        raise SaveStateValidationError("player.identity must be an object")
    profile = identity.get("profile")
    if profile is None:
        raise SaveStateValidationError(
            "disk saves require a selected canonical character profile"
        )
    player.pop("combat", None)
    _strip_companion_combat(source.get("party"))
    source["schema_version"] = DISK_SCHEMA_VERSION
    _validate_document(
        source,
        schema_version=DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return source


































































































def reconstruct_game_state(document):
    source_schema_version = (
        document.get("schema_version") if isinstance(document, dict) else None
    )
    document = validate_save_document(document)
    return save_reconstruction.reconstruct_validated_game_state(
        document,
        require_active_run_scope=(
            source_schema_version >= _PRE_M6_DISK_SCHEMA_VERSION
        ),
    )


def validate_save_document(document):
    """Validate and normalize a legacy or current save document without loading it."""
    _validate_plain_document(document)
    schema_version = document.get("schema_version")
    if schema_version == _LEGACY_RUNTIME_SCHEMA_VERSION:
        return migrate_schema_7(document)
    if schema_version == _LEGACY_DISK_SCHEMA_VERSION:
        if "party" not in document:
            return migrate_schema_8(document)
        _validate_legacy_current_document(
            document,
            schema_version=_LEGACY_DISK_SCHEMA_VERSION,
        )
        return _migrate_previous_current_document(document)
    if schema_version == _PREVIOUS_DISK_SCHEMA_VERSION:
        return migrate_schema_9(document)
    if schema_version == _PREVIOUS_CURRENT_DISK_SCHEMA_VERSION:
        return migrate_schema_10(document)
    if schema_version == _CURRENT_PREVIOUS_DISK_SCHEMA_VERSION:
        return migrate_schema_11(document)
    if schema_version == _PREVIOUS_DISK_SCHEMA_VERSION_CURRENT:
        return migrate_schema_12(document)
    if schema_version == _LATEST_PREVIOUS_DISK_SCHEMA_VERSION:
        return migrate_schema_13(document)
    if schema_version == _PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT:
        return migrate_schema14(document)
    if schema_version == _LATEST_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT:
        return migrate_schema15(document)
    if schema_version == _PRE_RESPEC_DISK_SCHEMA_VERSION:
        return migrate_schema16(document)
    if schema_version == _PRE_RUN_EVENT_DISK_SCHEMA_VERSION:
        return migrate_schema17(document)
    if schema_version == _PRE_EQUIPMENT_DISK_SCHEMA_VERSION:
        return migrate_schema18(document)
    if schema_version == _PRE_GENERATED_EQUIPMENT_DISK_SCHEMA_VERSION:
        return migrate_schema19(document)
    if schema_version == _PRE_ALCHEMIST_DISK_SCHEMA_VERSION:
        return migrate_schema20(document)
    if schema_version == _PRE_BOSS_HELPER_DISK_SCHEMA_VERSION:
        return migrate_schema21(document)
    if schema_version == _PRE_FLOOR_THREE_DISK_SCHEMA_VERSION:
        return migrate_schema22(document)
    if schema_version == _PRE_M6_DISK_SCHEMA_VERSION:
        return migrate_schema23(document)
    if schema_version == _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION:
        return migrate_schema24(document)
    if schema_version == _PRE_REGION_PROGRESSION_DISK_SCHEMA_VERSION:
        return migrate_schema25(document)
    if schema_version == _PRE_FLOOR_FOUR_RUN_DISK_SCHEMA_VERSION:
        return migrate_schema26(document)
    if schema_version == _PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION:
        return migrate_schema27(document)
    if schema_version == _M8_4_DISCOVERY_EVIDENCE_DISK_SCHEMA_VERSION:
        return migrate_schema28(document)
    if schema_version == _M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION:
        return migrate_schema29(document)
    if schema_version == _M8_7_FLOOR_FIVE_APPROACH_DISK_SCHEMA_VERSION:
        return migrate_schema30(document)
    if schema_version == DISK_SCHEMA_VERSION:
        normalized = deepcopy(document)
        if isinstance(normalized.get("player"), dict):
            normalized["player"].pop("combat", None)
        _strip_companion_combat(normalized.get("party"))
        _validate_document(
            normalized,
            schema_version=DISK_SCHEMA_VERSION,
            require_active_run_scope=True,
        )
        return normalized
    raise SaveStateValidationError(
        f"unsupported save schema: {schema_version!r}"
    )






























































































































__all__ = [
    "DISK_SCHEMA_VERSION",
    "SaveStateValidationError",
    "build_save_document",
    "get_known_permanent_discovery_source",
    "migrate_schema_7",
    "migrate_schema_9",
    "migrate_schema_12",
    "migrate_schema_13",
    "migrate_schema15",
    "migrate_schema16",
    "migrate_schema27",
    "reconstruct_game_state",
    "validate_legacy_schema8_document",
    "validate_legacy_schema9_document",
    "validate_legacy_schema12_document",
    "validate_legacy_schema13_document",
    "validate_legacy_schema15_document",
    "validate_legacy_schema16_document",
    "validate_legacy_schema27_document",
    "validate_profile_payload",
    "validate_save_document",
]
