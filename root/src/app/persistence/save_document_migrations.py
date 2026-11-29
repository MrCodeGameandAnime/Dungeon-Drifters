"""Historical schema migration and immutable profile validation."""

from copy import deepcopy

from app.content.catalog import create_weapon_from_persistence_key, get_weapon_spec
from app.content.equipment_spec import get_equipment_template
from app.content.vendor_catalog import FIRST_CLEAR_REWARDS
from app.game.expedition_state import ExpeditionState
from app.game.hub_economy_state import new_hub_economy_snapshot
from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.persistence.save_document_primitives import (
    SaveStateValidationError,
    _require_exact_keys,
    _require_mapping,
    _validate_plain_document,
)
from app.persistence.save_document_schema import *
from app.persistence.save_document_validation import (
    _validate_document,
    _validate_legacy_overworld,
    _validate_legacy_party,
    _validate_legacy_schema8_document,
    _legacy_expedition_outcome,
    _validate_player,
    _validate_story,
    _validate_world,
)
from app.persistence.save_reconstruction import _canonical_profile
from app.player.advancement_state import AdvancementState, move_ids_for_kit
from app.player.player_state import PlayerState
from app.player.stats import PermanentStats
from app.snapshot import validate_plain_value

def _validate_migrated_current_document(document, *, migrate_legacy_expedition=False):
    if "expedition" not in document:
        _add_expedition_defaults(document)
    if migrate_legacy_expedition:
        _upgrade_legacy_expedition_records(document)
    party = document.get("party")
    if isinstance(party, dict) and "hub_economy" not in party:
        _add_hub_economy_defaults(document)
    _add_floor_four_run_defaults(document)
    _add_region_progression_defaults(document)
    _add_floor_five_approach_defaults(document)
    _add_floor_five_reunion_defaults(document)
    _validate_document(document, schema_version=DISK_SCHEMA_VERSION)
    return document

def migrate_schema_7(document):
    _validate_plain_document(document)
    schema_version = document.get("schema_version")
    if schema_version != _LEGACY_RUNTIME_SCHEMA_VERSION:
        raise SaveStateValidationError(
            "only schema 7 documents can be migrated"
        )

    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    overworld = migrated.get("overworld")
    missing_overworld = not isinstance(overworld, dict) or not {
        "current_route_node_id",
        "surface_route_begun",
        "dungeon_entrance_reached",
        "route_complete",
        "resolved_rest_node_ids",
        "current_contextual_route_phase",
    }.issubset(overworld)
    if missing_overworld:
        migrated["overworld"] = _opening_overworld_snapshot()
    elif isinstance(migrated["overworld"], dict):
        migrated["overworld"].setdefault("active_route_id", "surface")
    migrated.setdefault("metadata", {})
    migrated.setdefault("story", _empty_story_snapshot())
    migrated.setdefault("world", _empty_world_snapshot())
    player = migrated.get("player")
    if isinstance(player, dict):
        player.pop("combat", None)
    if missing_overworld and isinstance(migrated.get("world"), dict):
        defeated = migrated["world"].get("defeated_encounters", [])
        migrated["world"]["defeated_encounters"] = [
            encounter_id
            for encounter_id in defeated
            if encounter_id not in _SURFACE_ENCOUNTER_NODES
        ]
    _add_legacy_party_state(migrated)
    _add_signature_weapon_defaults(migrated)
    _add_legacy_active_drifter_ids(migrated)
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema_8(document):
    """Upgrade an original disk schema-8 payload without changing its input."""
    _validate_plain_document(document)
    _validate_legacy_schema8_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_legacy_party_state(migrated)
    migrated["overworld"].setdefault("active_route_id", "surface")
    _add_signature_weapon_defaults(migrated)
    _add_legacy_active_drifter_ids(migrated)
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema_9(document):
    """Upgrade an original disk schema-9 payload without changing its input."""
    _validate_legacy_current_document(document)
    return _migrate_previous_current_document(document)

def migrate_schema_10(document):
    """Upgrade a schema-10 save without changing its input."""
    validate_legacy_schema10_document(document)
    return _migrate_previous_current_document(document)

def migrate_schema_11(document):
    """Upgrade a schema-11 save without changing its input."""
    validate_legacy_schema11_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_tier_v_success_defaults(migrated)
    _add_legacy_active_drifter_ids(migrated)
    _add_carried_supply_defaults(migrated)
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema_12(document):
    """Upgrade an immutable schema-12 payload with its legacy deployed pair."""
    validate_legacy_schema12_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_legacy_active_drifter_ids(migrated)
    _add_carried_supply_defaults(migrated)
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema_13(document):
    """Upgrade a schema-13 save with an empty carried-supplies pack."""
    validate_legacy_schema13_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_carried_supply_defaults(migrated)
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema14(document):
    """Upgrade an immutable schema-14 payload with empty M3 advancement state."""
    validate_legacy_schema14_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema15(document):
    """Upgrade schema-15 saves with empty permanent-discovery state."""
    validate_legacy_schema15_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_permanent_discovery_defaults(migrated)
    _add_respec_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema16(document):
    """Add respec history to a schema-16 save without changing its input."""
    validate_legacy_schema16_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_respec_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema17(document):
    """Add empty Floor II run-event state to an immutable schema-17 save."""
    validate_legacy_schema17_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema18(document):
    """Add empty equipment ownership state to an immutable schema-18 save."""
    validate_legacy_schema18_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_equipment_defaults(migrated)
    _add_floor_three_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema19(document):
    """Add rarity, modifier slots, and upgrade rank to M5 equipment."""
    validate_legacy_schema19_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_armor_generation_defaults(migrated)
    _add_floor_three_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema20(document):
    """Add empty loose-modifier ownership to an immutable schema-20 save."""
    validate_legacy_schema20_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    migrated["party"]["modifier_instances"] = []
    _add_floor_three_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema21(document):
    """Add Floor III state defaults to schema-21 saves."""
    validate_legacy_schema21_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_floor_three_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema22(document):
    """Add Floor III state defaults to immutable schema-22 saves."""
    validate_legacy_schema22_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_floor_three_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def migrate_schema23(document):
    """Add the initial expedition state to an immutable schema-23 save."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_M6_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_expedition_defaults(migrated)
    return _validate_migrated_current_document(
        migrated, migrate_legacy_expedition=True
    )

def migrate_schema24(document):
    """Add party-owned vendor state to immutable schema-24 saves."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_hub_economy_defaults(migrated)
    return _validate_migrated_current_document(
        migrated, migrate_legacy_expedition=True
    )

def migrate_schema25(document):
    """Add region progression and knowledge defaults to schema-25 saves."""
    validate_legacy_schema25_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_region_progression_defaults(migrated)
    return _validate_migrated_current_document(
        migrated, migrate_legacy_expedition=True
    )

def migrate_schema26(document):
    """Add active Floor IV run state to an immutable schema-26 save."""
    validate_legacy_schema26_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    return _validate_migrated_current_document(
        migrated, migrate_legacy_expedition=True
    )

def migrate_schema27(document):
    """Upgrade schema-27 saves without changing their historical event evidence."""
    validate_legacy_schema27_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _upgrade_legacy_expedition_records(migrated)
    _add_floor_five_approach_defaults(migrated)
    _add_floor_five_reunion_defaults(migrated)
    _validate_document(
        migrated,
        schema_version=DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return migrated

def migrate_schema28(document):
    """Add launch-frozen expedition outcomes to immutable schema-28 saves."""
    validate_legacy_schema28_document(document)
    migrated = deepcopy(document)
    _upgrade_legacy_expedition_records(migrated)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_floor_five_approach_defaults(migrated)
    _add_floor_five_reunion_defaults(migrated)
    _validate_document(
        migrated,
        schema_version=DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return migrated

def migrate_schema29(document):
    """Add the active Floor V approach identity to schema-29 saves."""
    validate_legacy_schema29_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_floor_five_approach_defaults(migrated)
    _add_floor_five_reunion_defaults(migrated)
    _validate_document(
        migrated,
        schema_version=DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return migrated

def migrate_schema30(document):
    """Add the distinct Floor V reunion run identity to schema-30 saves."""
    validate_legacy_schema30_document(document)
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    _add_floor_five_approach_defaults(migrated)
    _add_floor_five_reunion_defaults(migrated)
    _validate_document(
        migrated,
        schema_version=DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return migrated

def validate_legacy_schema9_document(document):
    """Validate and copy an immutable schema-9 profile payload."""
    _validate_legacy_current_document(document)
    return deepcopy(document)

def validate_legacy_schema10_document(document):
    """Validate and copy an immutable schema-10 profile payload."""
    _validate_document(
        document,
        schema_version=_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION,
        require_signature_weapon=False,
    )
    return deepcopy(document)

def validate_legacy_schema11_document(document):
    """Validate and copy an immutable schema-11 profile payload."""
    _validate_plain_document(document)
    _require_mapping(document, "game")
    if document.get("schema_version") != _CURRENT_PREVIOUS_DISK_SCHEMA_VERSION:
        raise SaveStateValidationError("save schema version mismatch")
    historical = deepcopy(document)
    players = [historical.get("player")]
    party = historical.get("party")
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        players.extend(party["companions"])
    for player in players:
        weapon = player.get("signature_weapon") if isinstance(player, dict) else None
        if isinstance(weapon, dict) and "tier_v_success" in weapon:
            raise SaveStateValidationError(
                "schema-11 signature weapon cannot contain tier_v_success"
            )
    historical["schema_version"] = _PREVIOUS_DISK_SCHEMA_VERSION_CURRENT
    _add_tier_v_success_defaults(historical)
    _validate_document(
        historical,
        schema_version=_PREVIOUS_DISK_SCHEMA_VERSION_CURRENT,
    )
    historical["schema_version"] = _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION
    _add_legacy_active_drifter_ids(historical)
    _add_carried_supply_defaults(historical)
    _add_advancement_defaults(historical)
    _add_permanent_discovery_defaults(historical)
    _add_floor_two_defaults(historical)
    _add_equipment_defaults(historical)
    _add_expedition_defaults(historical)
    _validate_document(
        historical,
        schema_version=_PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION,
    )
    return deepcopy(document)

def validate_legacy_schema12_document(document):
    """Validate and copy an immutable schema-12 payload without migrating it."""
    _validate_plain_document(document)
    _validate_document(document, schema_version=_PREVIOUS_DISK_SCHEMA_VERSION_CURRENT)
    return deepcopy(document)

def validate_legacy_schema13_document(document):
    """Validate and copy an immutable schema-13 payload without migrating it."""
    _validate_plain_document(document)
    _validate_document(document, schema_version=_LATEST_PREVIOUS_DISK_SCHEMA_VERSION)
    return deepcopy(document)

def validate_legacy_schema14_document(document):
    """Validate and copy an immutable schema-14 payload without migrating it."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT,
    )
    return deepcopy(document)

def validate_legacy_schema15_document(document):
    """Validate schema-15 profile history without mutating or upgrading it."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_LATEST_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT,
    )
    return deepcopy(document)

def validate_legacy_schema16_document(document):
    """Validate schema-16 profile history without mutating or upgrading it."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_RESPEC_DISK_SCHEMA_VERSION,
    )
    return deepcopy(document)

def validate_legacy_schema17_document(document):
    """Validate schema-17 profile history without changing its shape."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_RUN_EVENT_DISK_SCHEMA_VERSION,
    )
    return deepcopy(document)

def validate_legacy_schema18_document(document):
    """Validate schema-18 profile history without changing its shape."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_EQUIPMENT_DISK_SCHEMA_VERSION,
    )
    return deepcopy(document)

def validate_legacy_schema19_document(document):
    """Validate immutable schema-19 equipment payloads without changing shape."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_GENERATED_EQUIPMENT_DISK_SCHEMA_VERSION,
    )
    return deepcopy(document)

def validate_legacy_schema20_document(document):
    """Validate immutable schema-20 equipment and event history."""
    _validate_plain_document(document)
    _validate_document(document, schema_version=_PRE_ALCHEMIST_DISK_SCHEMA_VERSION)
    return deepcopy(document)

def validate_legacy_schema21_document(document):
    """Validate immutable schema-21 saves without helper-selection events."""
    _validate_plain_document(document)
    _validate_document(document, schema_version=_PRE_BOSS_HELPER_DISK_SCHEMA_VERSION)
    return deepcopy(document)

def validate_legacy_schema22_document(document):
    """Validate immutable schema-22 saves without adding Floor III state."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_FLOOR_THREE_DISK_SCHEMA_VERSION,
    )
    return deepcopy(document)

def validate_legacy_schema23_document(document):
    """Validate an immutable pre-M6 schema-23 profile payload."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_M6_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema24_document(document):
    """Validate an immutable schema-24 profile before vendor-state migration."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema25_document(document):
    """Validate immutable schema-25 profile history without upgrading it."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_REGION_PROGRESSION_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema26_document(document):
    """Validate an immutable schema-26 profile without Floor IV run state."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_FLOOR_FOUR_RUN_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema27_document(document):
    """Validate immutable schema-27 saves before M8.4 reward evidence."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema28_document(document):
    """Validate immutable schema-28 M8.4 payloads before M8.5 outcomes."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_M8_4_DISCOVERY_EVIDENCE_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema29_document(document):
    """Validate immutable schema-29 expedition history before M8.7 state."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    return deepcopy(document)

def validate_legacy_schema30_document(document):
    """Validate immutable schema-30 history before the Reunion encounter."""
    _validate_plain_document(document)
    _validate_document(
        document,
        schema_version=_M8_7_FLOOR_FIVE_APPROACH_DISK_SCHEMA_VERSION,
        require_active_run_scope=True,
    )
    party = document["party"]
    if party["floor_five_cleared"] or party["region_two_unlocked"]:
        raise SaveStateValidationError(
            "schema-30 history cannot contain the M8.8 Floor V clear"
        )
    if "m8_ashen_regent_defeated" in document["story"]["completed_events"]:
        raise SaveStateValidationError(
            "schema-30 history cannot contain the M8.8 victory event"
        )
    return deepcopy(document)

def validate_legacy_schema8_document(document):
    """Validate and copy an original schema-8 disk payload without migrating it."""
    _validate_plain_document(document)
    _validate_legacy_schema8_document(document)
    return deepcopy(document)

def validate_profile_payload(document):
    """Validate current payloads or immutable historical profile documents."""
    from app.persistence.save_document import validate_save_document
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _LEGACY_DISK_SCHEMA_VERSION
        and "party" not in document
    ):
        return validate_legacy_schema8_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PREVIOUS_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema9_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _CURRENT_PREVIOUS_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema11_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PREVIOUS_DISK_SCHEMA_VERSION_CURRENT
    ):
        return validate_legacy_schema12_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _LATEST_PREVIOUS_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema13_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT
    ):
        return validate_legacy_schema14_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _LATEST_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT
    ):
        return validate_legacy_schema15_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PRE_RESPEC_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema16_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PRE_RUN_EVENT_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema17_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PRE_EQUIPMENT_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema18_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PRE_GENERATED_EQUIPMENT_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema19_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PRE_ALCHEMIST_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema20_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PRE_BOSS_HELPER_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema21_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PRE_FLOOR_THREE_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema22_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PRE_M6_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema23_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema24_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PRE_REGION_PROGRESSION_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema25_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PRE_FLOOR_FOUR_RUN_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema26_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema27_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _M8_4_DISCOVERY_EVIDENCE_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema28_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema29_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version")
        == _M8_7_FLOOR_FIVE_APPROACH_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema30_document(document)
    if (
        isinstance(document, dict)
        and document.get("schema_version") == _PREVIOUS_CURRENT_DISK_SCHEMA_VERSION
    ):
        return validate_legacy_schema10_document(document)
    normalized = validate_save_document(document)
    if normalized != document:
        raise SaveStateValidationError("profile payload is not canonical")
    return normalized

def _validate_legacy_current_document(
    document,
    *,
    schema_version=_PREVIOUS_DISK_SCHEMA_VERSION,
):
    _validate_plain_document(document)
    allowed_keys = {
        "schema_version",
        "player",
        "story",
        "world",
        "overworld",
        "party",
        "metadata",
    }
    _require_mapping(document, "game")
    _require_exact_keys(document, allowed_keys, "game")
    if document["schema_version"] != schema_version:
        raise SaveStateValidationError("save schema version mismatch")
    _validate_player(document["player"], require_signature_weapon=False)
    _validate_story(document["story"])
    _validate_world(document["world"])
    _validate_legacy_overworld(document["overworld"], document["world"])
    _validate_legacy_party(document["party"], document["player"])
    at_dungeon_entrance = (
        document["overworld"]["current_route_node_id"]
        == _DUNGEON_ENTRANCE_NODE_ID
    )
    if at_dungeon_entrance != (
        document["party"]["phase"] != DungeonPhase.OUTSIDE.value
    ):
        raise SaveStateValidationError(
            "dungeon entrance and party phase are inconsistent"
        )
    validate_plain_value(document["metadata"], "game.metadata")

def _migrate_previous_current_document(document):
    migrated = deepcopy(document)
    migrated["schema_version"] = DISK_SCHEMA_VERSION
    migrated["overworld"].setdefault("active_route_id", "surface")
    migrated["party"].setdefault("floor_one_cleared", False)
    migrated["party"].setdefault("floor_one_runs_started_after_clear", 0)
    migrated["party"].setdefault("outing_xp_multiplier_percent", 100)
    migrated["party"].setdefault("crafting_experience", 0)
    _add_carried_supply_defaults(migrated)
    if isinstance(migrated.get("player"), dict):
        migrated["player"].pop("combat", None)
    _strip_companion_combat(migrated.get("party"))
    _add_signature_weapon_defaults(migrated)
    _add_tier_v_success_defaults(migrated)
    _add_legacy_active_drifter_ids(migrated)
    _add_advancement_defaults(migrated)
    _add_permanent_discovery_defaults(migrated)
    _add_floor_two_defaults(migrated)
    _add_equipment_defaults(migrated)
    return _validate_migrated_current_document(migrated)

def _add_legacy_active_drifter_ids(document):
    party = document.get("party")
    if not isinstance(party, dict) or "active_drifter_ids" in party:
        return
    player = document.get("player")
    if not isinstance(player, dict):
        raise SaveStateValidationError("game.player must be an object")
    active_ids = [_canonical_profile(player).drifter_id]
    companions = party.get("companions")
    if not isinstance(companions, list):
        raise SaveStateValidationError("party.companions must be a list")
    if companions:
        active_ids.append(_canonical_profile(companions[0]).drifter_id)
    party["active_drifter_ids"] = active_ids

def _add_signature_weapon_defaults(document):
    players = [document.get("player")]
    party = document.get("party")
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        players.extend(party["companions"])
    for player in players:
        if not isinstance(player, dict) or "signature_weapon" in player:
            continue
        weapon_snapshot = player.get("equipment", {}).get("weapon")
        if not isinstance(weapon_snapshot, dict):
            raise SaveStateValidationError(
                "legacy Drifter is missing its signature weapon"
            )
        try:
            weapon = create_weapon_from_persistence_key(
                weapon_snapshot["type"]
            )
            progression = get_weapon_spec(weapon.item_id).progression
        except (KeyError, TypeError, ValueError) as error:
            raise SaveStateValidationError(
                "legacy Drifter has an invalid signature weapon"
            ) from error
        if progression is None:
            raise SaveStateValidationError(
                "legacy signature weapon progression is missing"
            )
        player["signature_weapon"] = {
            "weapon_id": weapon.item_id,
            "components": {
                slot.slot_id: slot.starting_component_id
                for slot in progression.slots
            },
            "slot_progress": {
                slot.slot_id: 0 for slot in progression.slots
            },
            "learned_technique_ids": [],
            "tier_v_success": False,
        }

def _add_tier_v_success_defaults(document):
    players = [document.get("player")]
    party = document.get("party")
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        players.extend(party["companions"])
    for player in players:
        if not isinstance(player, dict):
            continue
        weapon = player.get("signature_weapon")
        if isinstance(weapon, dict):
            weapon.setdefault("tier_v_success", False)

def _add_legacy_party_state(document):
    player = document.get("player")
    if not isinstance(player, dict):
        raise SaveStateValidationError("game.player must be an object")
    overworld = document.get("overworld")
    at_dungeon_entrance = (
        isinstance(overworld, dict)
        and overworld.get("current_route_node_id") == _DUNGEON_ENTRANCE_NODE_ID
    )
    shared_gold = 0
    phase = DungeonPhase.OUTSIDE.value
    if at_dungeon_entrance:
        shared_gold = player["gold"]
        player["gold"] = 0
        phase = DungeonPhase.HUB.value
    document["party"] = {
        "companions": [],
        "shared_gold": shared_gold,
        "shared_items": {},
        "carried_items": {},
        "tutorial_complete": False,
        "phase": phase,
        "outing_rewards": {"experience": 0, "gold": 0, "items": {}},
        "floor_one_cleared": False,
        "floor_one_runs_started_after_clear": 0,
        "outing_xp_multiplier_percent": 100,
        "crafting_experience": 0,
    }

def _add_carried_supply_defaults(document):
    party = document.get("party")
    if isinstance(party, dict):
        party.setdefault("carried_items", {})

def _add_advancement_defaults(document):
    players = [document.get("player")]
    party = document.get("party")
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        players.extend(party["companions"])
    for player in players:
        if not isinstance(player, dict):
            raise SaveStateValidationError("legacy Drifter is invalid")
        if "advancement" in player:
            raise SaveStateValidationError(
                "legacy Drifter already contains M3 advancement state"
            )
        profile = _canonical_profile(player)
        normal_move_ids, super_move_ids = move_ids_for_kit(
            profile.drifter_id,
            profile.combat_moves,
        )
        player["advancement"] = AdvancementState(
            profile.drifter_id,
            normal_move_ids,
            super_move_ids,
        ).snapshot()

def _add_respec_defaults(document):
    players = [document.get("player")]
    party = document.get("party")
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        players.extend(party["companions"])
    for player in players:
        if not isinstance(player, dict):
            raise SaveStateValidationError("legacy Drifter is invalid")
        advancement = player.get("advancement")
        if not isinstance(advancement, dict):
            raise SaveStateValidationError("legacy advancement state is invalid")
        if "purchased_stat_points" in advancement or "respec_count" in advancement:
            raise SaveStateValidationError(
                "legacy Drifter already contains respec history"
            )
        advancement["purchased_stat_points"] = {
            name: 0 for name in PermanentStats.STAT_NAMES
        }
        advancement["respec_count"] = 0

def _add_permanent_discovery_defaults(document):
    players = [document.get("player")]
    party = document.get("party")
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        players.extend(party["companions"])
    for player in players:
        if not isinstance(player, dict):
            raise SaveStateValidationError("legacy Drifter is invalid")
        if "permanent_discovery_bonuses" in player:
            raise SaveStateValidationError(
                "legacy Drifter already contains permanent-discovery bonuses"
            )
        player["permanent_discovery_bonuses"] = {
            "max_hp": 0,
            "max_mana": 0,
            "growth_points_awarded": 0,
        }
    world = document.get("world")
    if not isinstance(world, dict):
        raise SaveStateValidationError("game.world must be an object")
    existing_claims = world.get("permanent_discovery_claims", [])
    if existing_claims != []:
        raise SaveStateValidationError(
            "legacy world already contains permanent-discovery claims"
        )
    world["permanent_discovery_claims"] = []

def _add_floor_two_defaults(document):
    party = document.get("party")
    world = document.get("world")
    if not isinstance(party, dict):
        raise SaveStateValidationError("game.party must be an object")
    if not isinstance(world, dict):
        raise SaveStateValidationError("game.world must be an object")
    party_defaults = {
        "floor_two_cleared": False,
        "floor_two_runs_started_after_clear": 0,
        "floor_two_run_id": None,
        "floor_two_outing_xp_multiplier_percent": 100,
        "resolved_run_events": [],
    }
    for key, value in party_defaults.items():
        if key in party:
            raise SaveStateValidationError(
                f"legacy party already contains {key}"
            )
        party[key] = value
    if "discovered_permanent_discovery_sources" in world:
        raise SaveStateValidationError(
            "legacy world already contains discovered discovery sources"
        )
    claims = world.get("permanent_discovery_claims", [])
    world["discovered_permanent_discovery_sources"] = list(claims)
    _add_floor_three_defaults(document)

def _add_floor_three_defaults(document):
    party = document.get("party")
    if not isinstance(party, dict):
        raise SaveStateValidationError("game.party must be an object")
    defaults = {
        "floor_three_cleared": False,
        "floor_three_runs_started_after_clear": 0,
        "floor_three_run_id": None,
        "floor_three_outing_xp_multiplier_percent": 100,
    }
    for key, value in defaults.items():
        if key in party:
            raise SaveStateValidationError(f"legacy party already contains {key}")
        party[key] = value

def _add_floor_four_run_defaults(document):
    party = document.get("party")
    if not isinstance(party, dict):
        raise SaveStateValidationError("game.party must be an object")
    defaults = {
        "floor_four_runs_started_after_clear": 0,
        "floor_four_run_id": None,
        "floor_four_outing_xp_multiplier_percent": 100,
    }
    for key, value in defaults.items():
        if key in party:
            raise SaveStateValidationError(f"legacy party already contains {key}")
        party[key] = value

def _add_equipment_defaults(document):
    player = document.get("player")
    party = document.get("party")
    if not isinstance(player, dict) or not isinstance(party, dict):
        raise SaveStateValidationError("legacy game is missing equipment owners")
    players = [player]
    companions = party.get("companions")
    if not isinstance(companions, list):
        raise SaveStateValidationError("legacy party companions are invalid")
    players.extend(companions)
    for member in players:
        if not isinstance(member, dict):
            raise SaveStateValidationError("legacy Drifter is invalid")
        if "equipment_refs" in member:
            raise SaveStateValidationError(
                "legacy Drifter already contains M5 equipment references"
            )
        member["equipment_refs"] = {
            slot: None for slot in PlayerState.EQUIPMENT_REFERENCE_SLOTS
        }
    if "equipment_instances" in party:
        raise SaveStateValidationError(
            "legacy party already contains M5 equipment instances"
        )
    party["equipment_instances"] = []
    if "modifier_instances" in party:
        raise SaveStateValidationError(
            "legacy party already contains M5 modifier instances"
        )
    party["modifier_instances"] = []

def _upgrade_legacy_expedition_records(document):
    expedition = document["expedition"]
    assignment = expedition["active_assignment"]
    if assignment is not None:
        assignment["frozen_outcome"] = _legacy_expedition_outcome(assignment)
        assignment["report_content_id"] = None
    for report in expedition["reports"]:
        report["frozen_outcome"] = _legacy_expedition_outcome(report)
        report["report_content_id"] = None

def _add_expedition_defaults(document):
    if "expedition" in document:
        raise SaveStateValidationError(
            "legacy save already contains M6 expedition state"
        )
    document["expedition"] = ExpeditionState().snapshot()

def _add_hub_economy_defaults(document):
    party = document.get("party")
    player = document.get("player")
    if not isinstance(party, dict) or not isinstance(player, dict):
        raise SaveStateValidationError(
            "legacy save is missing M6.5 party ownership state"
        )
    if "hub_economy" in party:
        raise SaveStateValidationError(
            "legacy party already contains M6.5 vendor state"
        )
    companions = party.get("companions")
    shared_items = party.get("shared_items")
    if not isinstance(companions, list) or not isinstance(shared_items, dict):
        raise SaveStateValidationError(
            "legacy party roster or shared inventory is invalid"
        )
    recruited_ids = [_canonical_profile(player).drifter_id]
    recruited_ids.extend(_canonical_profile(companion).drifter_id for companion in companions)
    clear_flags = {
        "floor_one": party.get("floor_one_cleared", False),
        "floor_two": party.get("floor_two_cleared", False),
        "floor_three": party.get("floor_three_cleared", False),
        "floor_four": party.get("floor_four_cleared", False),
    }
    party["hub_economy"] = new_hub_economy_snapshot(
        recruited_drifter_ids=recruited_ids,
        floor_one_cleared=clear_flags["floor_one"],
        floor_two_cleared=clear_flags["floor_two"],
        floor_three_cleared=clear_flags["floor_three"],
        floor_four_cleared=clear_flags["floor_four"],
    )
    overworld = document.get("overworld")
    route_id = (
        overworld.get("active_route_id", "surface")
        if isinstance(overworld, dict)
        else "surface"
    )
    if route_id in {"floor_one", "floor_two", "floor_three", "floor_four"} and (
        party.get("phase") == DungeonPhase.OUTING.value
    ):
        route_nodes = {
            "floor_one": _FLOOR_ONE_ROUTE_NODE_IDS,
            "floor_two": _FLOOR_TWO_ROUTE_NODE_IDS,
            "floor_three": _FLOOR_THREE_ROUTE_NODE_IDS,
            "floor_four": _FLOOR_FOUR_ROUTE_NODE_IDS,
        }[route_id]
        current_node_id = overworld.get("current_route_node_id")
        progress = current_node_id in route_nodes[1:] or any(
            isinstance(event, dict)
            and event.get("kind") == "encounter_rewards"
            for event in party.get("resolved_run_events", [])
        )
        party["hub_economy"]["outing_sequence"] = 1
        party["hub_economy"]["active_outing"] = {
            "outing_id": "outing_1",
            "floor_id": route_id,
            "has_encounter_progress": progress,
        }

    smoke_powder = shared_items.pop("smoke_powder", 0)
    if smoke_powder:
        shared_items["charcoal_dust"] = (
            shared_items.get("charcoal_dust", 0) + smoke_powder
        )
    for reward in FIRST_CLEAR_REWARDS:
        if clear_flags.get(reward.floor_id, False):
            shared_items[reward.item_id] = (
                shared_items.get(reward.item_id, 0) + reward.quantity
            )

def _add_region_progression_defaults(document):
    party = document.get("party")
    story = document.get("story")
    if not isinstance(party, dict) or not isinstance(story, dict):
        raise SaveStateValidationError(
            "legacy save is missing region or story state owners"
        )
    for key in (
        "floor_four_cleared",
        "floor_five_cleared",
        "region_two_unlocked",
    ):
        party.setdefault(key, False)
    story.setdefault("knowledge_facts", {})

def _add_floor_five_approach_defaults(document):
    party = document.get("party")
    if not isinstance(party, dict):
        raise SaveStateValidationError("legacy party state is invalid")
    party.setdefault("floor_five_approach_run_id", None)

def _add_floor_five_reunion_defaults(document):
    party = document.get("party")
    if not isinstance(party, dict):
        raise SaveStateValidationError("legacy party state is invalid")
    party.setdefault("floor_five_reunion_run_id", None)

def _add_armor_generation_defaults(document):
    party = document.get("party")
    instances = party.get("equipment_instances") if isinstance(party, dict) else None
    if not isinstance(instances, list):
        raise SaveStateValidationError(
            "legacy party equipment instances are invalid"
        )
    historical_keys = {
        "instance_id",
        "definition_id",
        "source_id",
        "secured",
        "stat_bonuses",
    }
    for index, instance in enumerate(instances):
        if not isinstance(instance, dict) or set(instance) != historical_keys:
            raise SaveStateValidationError(
                f"legacy equipment instance {index} has an invalid schema-19 shape"
            )
        try:
            template = get_equipment_template(instance.get("definition_id"))
        except (TypeError, ValueError) as error:
            raise SaveStateValidationError(
                f"legacy equipment instance {index} has an unknown definition"
            ) from error
        instance["rarity"] = "common" if template.is_armor else None
        instance["upgrade_rank"] = 0
        instance["modifier_slots"] = {}
    if "modifier_instances" in party:
        raise SaveStateValidationError(
            "schema-19 party already contains M5 modifier instances"
        )
    party["modifier_instances"] = []

def _strip_companion_combat(party):
    if not isinstance(party, dict):
        return
    companions = party.get("companions")
    if isinstance(companions, list):
        for companion in companions:
            if isinstance(companion, dict):
                companion.pop("combat", None)

def _opening_overworld_snapshot():
    return {
        "active_route_id": "surface",
        "current_route_node_id": _FIRST_SURFACE_NODE_ID,
        "surface_route_begun": False,
        "dungeon_entrance_reached": False,
        "route_complete": False,
        "resolved_rest_node_ids": [],
        "current_contextual_route_phase": ContextualRoutePhase.ENTER_ENCOUNTER.value,
    }

def _empty_story_snapshot():
    return {
        "current_chapter": None,
        "current_scene": None,
        "current_location": None,
        "story_flags": [],
        "completed_events": [],
        "player_decisions": {},
    }

def _empty_world_snapshot():
    return {
        "discovered_locations": [],
        "defeated_encounters": [],
        "opened_objects": [],
        "consumed_objects": [],
        "dungeon_changes": {},
    }


__all__ = [
    '_validate_migrated_current_document',
    'migrate_schema_7',
    'migrate_schema_8',
    'migrate_schema_9',
    'migrate_schema_10',
    'migrate_schema_11',
    'migrate_schema_12',
    'migrate_schema_13',
    'migrate_schema14',
    'migrate_schema15',
    'migrate_schema16',
    'migrate_schema17',
    'migrate_schema18',
    'migrate_schema19',
    'migrate_schema20',
    'migrate_schema21',
    'migrate_schema22',
    'migrate_schema23',
    'migrate_schema24',
    'migrate_schema25',
    'migrate_schema26',
    'migrate_schema27',
    'migrate_schema28',
    'migrate_schema29',
    'migrate_schema30',
    'validate_legacy_schema9_document',
    'validate_legacy_schema10_document',
    'validate_legacy_schema11_document',
    'validate_legacy_schema12_document',
    'validate_legacy_schema13_document',
    'validate_legacy_schema14_document',
    'validate_legacy_schema15_document',
    'validate_legacy_schema16_document',
    'validate_legacy_schema17_document',
    'validate_legacy_schema18_document',
    'validate_legacy_schema19_document',
    'validate_legacy_schema20_document',
    'validate_legacy_schema21_document',
    'validate_legacy_schema22_document',
    'validate_legacy_schema23_document',
    'validate_legacy_schema24_document',
    'validate_legacy_schema25_document',
    'validate_legacy_schema26_document',
    'validate_legacy_schema27_document',
    'validate_legacy_schema28_document',
    'validate_legacy_schema29_document',
    'validate_legacy_schema30_document',
    'validate_legacy_schema8_document',
    'validate_profile_payload',
    '_validate_legacy_current_document',
    '_migrate_previous_current_document',
    '_add_legacy_active_drifter_ids',
    '_add_signature_weapon_defaults',
    '_add_tier_v_success_defaults',
    '_add_legacy_party_state',
    '_add_carried_supply_defaults',
    '_add_advancement_defaults',
    '_add_respec_defaults',
    '_add_permanent_discovery_defaults',
    '_add_floor_two_defaults',
    '_add_floor_three_defaults',
    '_add_floor_four_run_defaults',
    '_add_equipment_defaults',
    '_upgrade_legacy_expedition_records',
    '_add_expedition_defaults',
    '_add_hub_economy_defaults',
    '_add_region_progression_defaults',
    '_add_floor_five_approach_defaults',
    '_add_floor_five_reunion_defaults',
    '_add_armor_generation_defaults',
    '_strip_companion_combat',
    '_opening_overworld_snapshot',
    '_empty_story_snapshot',
    '_empty_world_snapshot',
]
