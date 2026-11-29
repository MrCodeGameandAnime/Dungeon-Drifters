"""Strict schema and domain validation for persisted game documents."""

from copy import deepcopy
from uuid import UUID

from app.content.catalog import (
    create_weapon_from_persistence_key,
    get_drifter_spec_by_choice,
    get_known_permanent_discovery_source,
    get_permanent_discovery_search_floor_id,
    get_route_node_spec,
    get_weapon_spec,
)
from app.content.equipment_spec import get_equipment_template
from app.content.hub_economy import get_supply_item
from app.content.permanent_discovery_spec import (
    is_valid_permanent_discovery_source_id,
)
from app.content.region_progression_spec import M8_KNOWLEDGE_FACT_IDS
from app.content.route_spec import RouteNodeKind
from app.content.vendor_catalog import (
    FIRST_CLEAR_REWARDS,
    VENDOR_IDS,
    VENDOR_MERCHANDISE,
)
from app.content.weapon_progression_spec import (
    MAX_CRAFTING_EXPERIENCE,
    get_weapon_component_spec,
)
from app.game.hub_economy_state import new_hub_economy_snapshot
from app.game.expedition_state import ExpeditionState
from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.game.run_event_validation import validate_run_event_history
from app.items.armor_modifier import ArmorModifierInstance
from app.items.equipment import EquipmentInstance
from app.persistence.save_document_primitives import (
    SaveStateValidationError,
    _require_exact_keys,
    _require_int,
    _require_int_min,
    _require_int_range,
    _require_mapping,
    _validate_plain_document,
    _validate_unique_string_list,
)
from app.persistence.save_document_schema import *
from app.persistence.save_reconstruction import (
    _canonical_profile,
    _reconstruct_weapon,
)
from app.player.advancement_state import AdvancementState, move_ids_for_kit
from app.player.character_run_state import InfusionKind, PreparedPayloadId, RunItemId
from app.player.player_state import PlayerState
from app.player.progression import (
    MAXIMUM_LEVEL,
    MINIMUM_LEVEL,
    xp_required_for_next_level,
)
from app.player.resources import Super
from app.player.stats import PermanentStats
from app.snapshot import validate_plain_value

def _validate_document(
    document,
    *,
    schema_version,
    require_signature_weapon=None,
    require_active_run_scope=False,
):
    from app.persistence.save_document_relationships import (
        _validate_route_hub_economy_relationship,
        _validate_equipment_relationships,
        _validate_armor_reward_event_relationship,
        _validate_m8_5_expedition_destination_clears,
        _validate_expedition_equipment_identity,
        _validate_discovery_event_world_relationship,
        _validate_route_party_relationship,
        _validate_expedition_relationships,
    )
    allowed_keys = {
        "schema_version",
        "player",
        "story",
        "world",
        "overworld",
        "party",
        "metadata",
    }
    if schema_version >= _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION:
        allowed_keys.add("expedition")
    _require_mapping(document, "game")
    _require_exact_keys(document, allowed_keys, "game")
    if document["schema_version"] != schema_version:
        raise SaveStateValidationError("save schema version mismatch")
    if schema_version >= _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION:
        try:
            ExpeditionState.from_snapshot(
                document["expedition"],
                allow_legacy_shape=(
                    schema_version < _M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION
                ),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise SaveStateValidationError(
                f"game.expedition is invalid: {error}"
            ) from error
        if schema_version < _M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION:
            _validate_legacy_expedition_outcomes(document["expedition"])
    if require_signature_weapon is None:
        require_signature_weapon = schema_version >= _PREVIOUS_DISK_SCHEMA_VERSION_CURRENT
    equipment_by_id = {}
    equipment_bonuses_by_member = None
    if schema_version >= _PRE_GENERATED_EQUIPMENT_DISK_SCHEMA_VERSION:
        raw_party = document.get("party")
        if not isinstance(raw_party, dict):
            raise SaveStateValidationError("game.party must be an object")
        equipment_by_id = _validate_equipment_instances(
            raw_party.get("equipment_instances"),
            require_generation_state=(
                schema_version >= _PRE_ALCHEMIST_DISK_SCHEMA_VERSION
            ),
        )
        equipment_bonuses_by_member = _validate_equipment_relationships(
            document["player"], raw_party, equipment_by_id
        )
    if schema_version >= _M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION:
        _validate_expedition_equipment_identity(
            document["expedition"], set(equipment_by_id)
        )
    _validate_player(
        document["player"],
        require_signature_weapon=require_signature_weapon,
        require_advancement=(
            schema_version >= _LATEST_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT
        ),
        require_respec_state=(
            schema_version >= _PRE_RUN_EVENT_DISK_SCHEMA_VERSION
        ),
        require_discovery_bonuses=(
            schema_version >= _PRE_RESPEC_DISK_SCHEMA_VERSION
        ),
        require_equipment_refs=(
            schema_version >= _PRE_GENERATED_EQUIPMENT_DISK_SCHEMA_VERSION
        ),
        equipment_stat_bonuses=(
            None
            if equipment_bonuses_by_member is None
            else equipment_bonuses_by_member[0]
        ),
    )
    _validate_story(
        document["story"],
        require_knowledge_facts=(
            schema_version >= _PRE_FLOOR_FOUR_RUN_DISK_SCHEMA_VERSION
        ),
    )
    _validate_world(
        document["world"],
        require_permanent_discovery_claims=(
            schema_version >= _PRE_RESPEC_DISK_SCHEMA_VERSION
        ),
        require_discovered_permanent_discovery_sources=(
            schema_version >= _PRE_EQUIPMENT_DISK_SCHEMA_VERSION
        ),
        require_authored_discovery_sources=(
            schema_version >= _PRE_EQUIPMENT_DISK_SCHEMA_VERSION
        ),
        allow_m8_4_discovery_sources=(
            schema_version >= _M8_4_DISCOVERY_EVIDENCE_DISK_SCHEMA_VERSION
        ),
    )
    _validate_overworld(
        document["overworld"],
        document["world"],
        allow_floor_three=schema_version >= _PRE_M6_DISK_SCHEMA_VERSION,
        allow_floor_four=(
            schema_version >= _PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION
        ),
        allow_floor_five=(
            schema_version >= _M8_7_FLOOR_FIVE_APPROACH_DISK_SCHEMA_VERSION
        ),
        allow_floor_five_reunion=(
            schema_version >= _M8_8_FLOOR_FIVE_REUNION_DISK_SCHEMA_VERSION
        ),
    )
    if schema_version < _PRE_ALCHEMIST_DISK_SCHEMA_VERSION and any(
        isinstance(event, dict) and event.get("kind") == "armor_reward"
        for event in document["party"].get("resolved_run_events", [])
    ):
        raise SaveStateValidationError(
            "legacy run history cannot contain M5 armor reward events"
        )
    if schema_version < _PRE_M6_DISK_SCHEMA_VERSION and any(
        isinstance(event, dict) and event.get("kind") == "boss_helper_selection"
        for event in document["party"].get("resolved_run_events", [])
    ):
        raise SaveStateValidationError(
            "legacy run history cannot contain boss-helper selection events"
        )
    if schema_version < _PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION and any(
        isinstance(event, dict)
        and (
            event.get("floor_id") == "floor_four"
            or any(
                isinstance(entry, dict) and "source_id" in entry
                for entry in event.get("result", {}).get("entries", [])
            )
        )
        for event in document["party"].get("resolved_run_events", [])
    ):
        raise SaveStateValidationError(
            "legacy run history cannot contain Floor IV event evidence"
        )
    if schema_version < _M8_4_DISCOVERY_EVIDENCE_DISK_SCHEMA_VERSION and any(
        isinstance(event, dict)
        and (
            event.get("kind") == "fixed_item_reward"
            or (
                isinstance(event.get("result"), dict)
                and "reward_source_ids" in event["result"]
            )
        )
        for event in document["party"].get("resolved_run_events", [])
    ):
        raise SaveStateValidationError(
            "legacy run history cannot contain M8.4 reward evidence"
        )
    equipment_by_id = _validate_party(
        document["party"],
        document["player"],
        require_signature_weapon=require_signature_weapon,
        require_advancement=(
            schema_version >= _LATEST_PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT
        ),
        require_respec_state=(
            schema_version >= _PRE_RUN_EVENT_DISK_SCHEMA_VERSION
        ),
        require_discovery_bonuses=(
            schema_version >= _PRE_RESPEC_DISK_SCHEMA_VERSION
        ),
        require_active_drifter_ids=(
            schema_version >= _LATEST_PREVIOUS_DISK_SCHEMA_VERSION
        ),
        require_carried_supplies=(
            schema_version >= _PREVIOUS_CURRENT_DISK_SCHEMA_VERSION_CURRENT
        ),
        require_floor_two_state=(
            schema_version >= _PRE_EQUIPMENT_DISK_SCHEMA_VERSION
        ),
        require_equipment_instances=(
            schema_version >= _PRE_GENERATED_EQUIPMENT_DISK_SCHEMA_VERSION
        ),
        require_generated_equipment_state=(
            schema_version >= _PRE_ALCHEMIST_DISK_SCHEMA_VERSION
        ),
        require_modifier_instances=(
            schema_version >= _PRE_BOSS_HELPER_DISK_SCHEMA_VERSION
        ),
        require_floor_three_state=(
            schema_version >= _PRE_M6_DISK_SCHEMA_VERSION
        ),
        require_hub_economy=(
            schema_version >= _PRE_REGION_PROGRESSION_DISK_SCHEMA_VERSION
        ),
        require_region_progression=(
            schema_version >= _PRE_FLOOR_FOUR_RUN_DISK_SCHEMA_VERSION
        ),
        require_floor_four_run_state=(
            schema_version >= _PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION
        ),
        require_floor_five_approach_run_state=(
            schema_version >= _M8_7_FLOOR_FIVE_APPROACH_DISK_SCHEMA_VERSION
        ),
        require_floor_five_reunion_run_state=(
            schema_version >= _M8_8_FLOOR_FIVE_REUNION_DISK_SCHEMA_VERSION
        ),
        allow_m8_4_discovery_sources=(
            schema_version >= _M8_4_DISCOVERY_EVIDENCE_DISK_SCHEMA_VERSION
        ),
        require_active_run_scope=require_active_run_scope,
        equipment_by_id=equipment_by_id,
        equipment_bonuses_by_member=(
            None
            if equipment_bonuses_by_member is None
            else equipment_bonuses_by_member[1:]
        ),
    )
    allow_floor_one_expedition_launch = (
        schema_version >= _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION
        and document["expedition"]["active_assignment"] is not None
    )
    allow_floor_one_progress_checkpoint = False
    if schema_version >= _PRE_REGION_PROGRESSION_DISK_SCHEMA_VERSION:
        active_outing = document["party"]["hub_economy"]["active_outing"]
        allow_floor_one_expedition_launch = allow_floor_one_expedition_launch or (
            active_outing is not None
            and active_outing["floor_id"] == "floor_one"
            and not active_outing["has_encounter_progress"]
        )
        allow_floor_one_progress_checkpoint = (
            active_outing is not None
            and active_outing["floor_id"] == "floor_one"
            and active_outing["has_encounter_progress"]
        )
    _validate_route_party_relationship(
        document["overworld"],
        document["party"],
        require_floor_three_state=(
            schema_version >= _PRE_M6_DISK_SCHEMA_VERSION
        ),
        require_floor_four_run_state=(
            schema_version >= _PRE_M8_4_REWARD_EVIDENCE_DISK_SCHEMA_VERSION
        ),
        require_floor_five_approach_run_state=(
            schema_version >= _M8_7_FLOOR_FIVE_APPROACH_DISK_SCHEMA_VERSION
        ),
        require_floor_five_reunion_run_state=(
            schema_version >= _M8_8_FLOOR_FIVE_REUNION_DISK_SCHEMA_VERSION
        ),
        allow_floor_one_expedition_launch=allow_floor_one_expedition_launch,
        allow_floor_one_progress_checkpoint=allow_floor_one_progress_checkpoint,
    )
    if schema_version >= _PRE_REGION_PROGRESSION_DISK_SCHEMA_VERSION:
        _validate_route_hub_economy_relationship(
            document["overworld"],
            document["party"],
        )
    if schema_version >= _M8_8_FLOOR_FIVE_REUNION_DISK_SCHEMA_VERSION:
        party_state = document["party"]
        completed_events = document["story"]["completed_events"]
        ashen_arena_revealed = "m8_ashen_arena_revealed" in completed_events
        regent_defeated = "m8_ashen_regent_defeated" in completed_events
        if document["overworld"]["active_route_id"] == "floor_five_reunion" and not ashen_arena_revealed:
            raise SaveStateValidationError(
                "the active Reunion requires durable arena reveal evidence"
            )
        if party_state["floor_five_cleared"] != party_state["region_two_unlocked"]:
            raise SaveStateValidationError(
                "the Floor V clear and Region 2 unlock must be committed together"
            )
        if party_state["floor_five_cleared"] != regent_defeated:
            raise SaveStateValidationError(
                "the Floor V clear must match the Ashen Regent victory event"
            )
    if schema_version >= _PRE_HUB_ECONOMY_DISK_SCHEMA_VERSION:
        _validate_expedition_relationships(
            document["expedition"],
            document["player"],
            document["party"],
            document["overworld"],
        )
        if schema_version >= _M8_5_EXPEDITION_REPORT_DISK_SCHEMA_VERSION:
            _validate_m8_5_expedition_destination_clears(
                document["expedition"], document["party"]
            )
    if schema_version >= _PRE_ALCHEMIST_DISK_SCHEMA_VERSION:
        _validate_armor_reward_event_relationship(
            document["party"], equipment_by_id
        )
    if schema_version >= _PRE_EQUIPMENT_DISK_SCHEMA_VERSION:
        _validate_discovery_event_world_relationship(
            document["world"], document["party"]
        )
    validate_plain_value(document["metadata"], "game.metadata")

def _validate_hub_economy(state, *, party, player):
    expected_keys = {
        "alchemy_xp",
        "enchanting_xp",
        "known_affix_ids",
        "component_stacks",
        "vendor_stock",
        "future_stock_queue",
        "buyback_records",
        "hub_visit_sequence",
        "current_hub_visit_id",
        "outing_sequence",
        "active_outing",
        "last_settled_outing_id",
        "last_replenished_outing_id",
        "transaction_sequence",
    }
    _require_mapping(state, "party.hub_economy")
    _require_exact_keys(state, expected_keys, "party.hub_economy")
    for field in (
        "alchemy_xp",
        "enchanting_xp",
        "hub_visit_sequence",
        "outing_sequence",
        "transaction_sequence",
    ):
        _require_int_min(state[field], 0, f"party.hub_economy.{field}")

    from app.content.armor_spec import MODIFIER_DEFINITIONS

    known_affix_ids = state["known_affix_ids"]
    if not isinstance(known_affix_ids, list) or any(
        not isinstance(value, str) for value in known_affix_ids
    ):
        raise SaveStateValidationError(
            "party.hub_economy.known_affix_ids must be a list of IDs"
        )
    if known_affix_ids != sorted(set(known_affix_ids)):
        raise SaveStateValidationError(
            "party.hub_economy.known_affix_ids must be sorted and unique"
        )
    known_affixes = {item.modifier_id for item in MODIFIER_DEFINITIONS}
    if any(value not in known_affixes for value in known_affix_ids):
        raise SaveStateValidationError(
            "party.hub_economy contains an unknown discovered affix"
        )

    component_stacks = state["component_stacks"]
    _require_mapping(component_stacks, "party.hub_economy.component_stacks")
    known_component_ids = {
        item.item_id
        for item in VENDOR_MERCHANDISE
        if item.category == "component"
    }
    for component_id, quantity in component_stacks.items():
        if component_id not in known_component_ids:
            raise SaveStateValidationError(
                "party.hub_economy contains an unknown weapon component"
            )
        _require_int_min(
            quantity,
            1,
            f"party.hub_economy.component_stacks.{component_id}",
        )

    stock = state["vendor_stock"]
    _require_mapping(stock, "party.hub_economy.vendor_stock")
    _require_exact_keys(stock, set(VENDOR_IDS), "party.hub_economy.vendor_stock")
    offer_specs = {
        (offer.vendor_id, item.item_id): offer
        for item in VENDOR_MERCHANDISE
        for offer in item.offers
    }
    recruited_ids = {_canonical_profile(player).drifter_id}
    recruited_ids.update(
        _canonical_profile(member).drifter_id
        for member in party.get("companions", [])
    )
    floor_clears = {
        "floor_one": party.get("floor_one_cleared", False),
        "floor_two": party.get("floor_two_cleared", False),
        "floor_three": party.get("floor_three_cleared", False),
        "floor_four": party.get("floor_four_cleared", False),
    }
    for vendor_id in VENDOR_IDS:
        vendor_stock = stock[vendor_id]
        _require_mapping(
            vendor_stock,
            f"party.hub_economy.vendor_stock.{vendor_id}",
        )
        for item_id, quantity in vendor_stock.items():
            _require_int_min(
                quantity,
                0,
                f"party.hub_economy.vendor_stock.{vendor_id}.{item_id}",
            )
            offer = offer_specs.get((vendor_id, item_id))
            if offer is None or offer.future_content:
                raise SaveStateValidationError(
                    f"party.hub_economy contains an unknown {vendor_id} offer"
                )
            if quantity > offer.stock_cap:
                raise SaveStateValidationError(
                    f"party.hub_economy stock exceeds its cap: {item_id}"
                )
            if (
                offer.unlock_after_floor is not None
                and not floor_clears.get(offer.unlock_after_floor, False)
            ):
                raise SaveStateValidationError(
                    f"party.hub_economy contains a locked offer: {item_id}"
                )
            if (
                offer.unlock_drifter_id is not None
                and offer.unlock_drifter_id not in recruited_ids
            ):
                raise SaveStateValidationError(
                    f"party.hub_economy contains a Drifter-locked offer: {item_id}"
                )

    visit_sequence = state["hub_visit_sequence"]
    current_visit_id = state["current_hub_visit_id"]
    if current_visit_id is not None and (
        not isinstance(current_visit_id, str)
        or visit_sequence < 1
        or current_visit_id != f"hub_visit_{visit_sequence}"
    ):
        raise SaveStateValidationError(
            "party.hub_economy.current_hub_visit_id is invalid"
        )

    future_stock_queue = state["future_stock_queue"]
    buyback_records = state["buyback_records"]
    for field, value in (
        ("future_stock_queue", future_stock_queue),
        ("buyback_records", buyback_records),
    ):
        if not isinstance(value, list):
            raise SaveStateValidationError(
                f"party.hub_economy.{field} must be a list"
            )

    merchandise_by_id = {item.item_id: item for item in VENDOR_MERCHANDISE}
    sale_ids = set()
    owned_equipment_ids = {
        item["instance_id"] for item in party.get("equipment_instances", [])
    }
    for index, record in enumerate(buyback_records):
        path = f"party.hub_economy.buyback_records[{index}]"
        _require_mapping(record, path)
        is_equipment = "equipment_snapshot" in record
        expected_keys = (
            {
                "sale_id",
                "vendor_id",
                "visit_id",
                "item_id",
                "original_unit_payout",
                "equipment_snapshot",
            }
            if is_equipment
            else {
                "sale_id",
                "vendor_id",
                "visit_id",
                "item_id",
                "remaining_quantity",
                "original_unit_payout",
            }
        )
        _require_exact_keys(record, expected_keys, path)
        sale_id = record["sale_id"]
        if (
            not isinstance(sale_id, str)
            or not sale_id.startswith("sale_")
            or not sale_id.removeprefix("sale_").isdigit()
            or int(sale_id.removeprefix("sale_")) < 1
            or int(sale_id.removeprefix("sale_")) > state["transaction_sequence"]
            or sale_id in sale_ids
        ):
            raise SaveStateValidationError(f"{path}.sale_id is invalid or duplicated")
        sale_ids.add(sale_id)
        vendor_id = record["vendor_id"]
        if vendor_id not in VENDOR_IDS:
            raise SaveStateValidationError(f"{path}.vendor_id is unknown")
        if current_visit_id is None or record["visit_id"] != current_visit_id:
            raise SaveStateValidationError(f"{path}.visit_id is not the active Hub visit")
        item_id = record["item_id"]
        merchandise = merchandise_by_id.get(item_id)
        if merchandise is None or merchandise.sale_vendor_id != vendor_id:
            raise SaveStateValidationError(f"{path} does not match an authored sale route")
        if is_equipment:
            if merchandise.category != "armor":
                raise SaveStateValidationError(f"{path} is not eligible equipment")
            equipment_snapshot = record["equipment_snapshot"]
            try:
                escrowed = EquipmentInstance.from_snapshot(equipment_snapshot)
            except (KeyError, TypeError, ValueError) as error:
                raise SaveStateValidationError(f"{path}.equipment_snapshot is invalid") from error
            template = get_equipment_template(item_id)
            if (
                escrowed.definition_id != item_id
                or not escrowed.secured
                or escrowed.instance_id in owned_equipment_ids
                or template.sale_value_gold != record["original_unit_payout"]
            ):
                raise SaveStateValidationError(f"{path} equipment escrow is inconsistent")
        else:
            _require_int_min(record["remaining_quantity"], 1, f"{path}.remaining_quantity")
            if (
                merchandise.resale_price is None
                or merchandise.resale_price != record["original_unit_payout"]
            ):
                raise SaveStateValidationError(f"{path}.original_unit_payout is invalid")
        _require_int_min(record["original_unit_payout"], 0, f"{path}.original_unit_payout")

    for index, entry in enumerate(future_stock_queue):
        path = f"party.hub_economy.future_stock_queue[{index}]"
        _require_mapping(entry, path)
        _require_exact_keys(
            entry,
            {"sale_id", "specialist_id", "item_id", "remaining_quantity"},
            path,
        )
        sale_id = entry["sale_id"]
        if (
            not isinstance(sale_id, str)
            or not sale_id.startswith("sale_")
            or not sale_id.removeprefix("sale_").isdigit()
            or int(sale_id.removeprefix("sale_")) < 1
            or int(sale_id.removeprefix("sale_")) > state["transaction_sequence"]
            or sale_id in sale_ids
        ):
            raise SaveStateValidationError(f"{path}.sale_id is invalid or duplicated")
        sale_ids.add(sale_id)
        merchandise = merchandise_by_id.get(entry["item_id"])
        if (
            merchandise is None
            or not merchandise.future_stock_eligible
            or merchandise.sale_vendor_id != entry["specialist_id"]
        ):
            raise SaveStateValidationError(f"{path} is not an eligible future-stock sale")
        _require_int_min(
            entry["remaining_quantity"],
            1,
            f"{path}.remaining_quantity",
        )

    outing_sequence = state["outing_sequence"]
    active_outing = state["active_outing"]
    if active_outing is not None:
        _require_mapping(active_outing, "party.hub_economy.active_outing")
        _require_exact_keys(
            active_outing,
            {"outing_id", "floor_id", "has_encounter_progress"},
            "party.hub_economy.active_outing",
        )
        outing_id = active_outing["outing_id"]
        if (
            not isinstance(outing_id, str)
            or outing_sequence < 1
            or outing_id != f"outing_{outing_sequence}"
        ):
            raise SaveStateValidationError(
                "party.hub_economy.active_outing.outing_id is invalid"
            )
        if active_outing["floor_id"] not in {
            "floor_one",
            "floor_two",
            "floor_three",
            "floor_four",
            "floor_five_approach",
            "floor_five_reunion",
        } or not isinstance(active_outing["has_encounter_progress"], bool):
            raise SaveStateValidationError(
                "party.hub_economy.active_outing is invalid"
            )
        if current_visit_id is not None:
            raise SaveStateValidationError(
                "an active outing cannot have an active Hub visit"
            )
    for field in ("last_settled_outing_id", "last_replenished_outing_id"):
        value = state[field]
        if value is not None and (
            not isinstance(value, str)
            or not value.startswith("outing_")
            or not value.removeprefix("outing_").isdigit()
            or int(value.removeprefix("outing_")) > outing_sequence
        ):
            raise SaveStateValidationError(
                f"party.hub_economy.{field} is invalid"
            )

def _validate_legacy_schema8_document(document):
    allowed_keys = {
        "schema_version",
        "player",
        "story",
        "world",
        "overworld",
        "metadata",
    }
    _require_mapping(document, "game")
    _require_exact_keys(document, allowed_keys, "game")
    if document["schema_version"] != _LEGACY_DISK_SCHEMA_VERSION:
        raise SaveStateValidationError("save schema version mismatch")
    _validate_player(document["player"], require_signature_weapon=False)
    _validate_story(document["story"])
    _validate_world(document["world"])
    _validate_legacy_overworld(document["overworld"], document["world"])
    validate_plain_value(document["metadata"], "game.metadata")

def _validate_legacy_party(party, player):
    _require_mapping(party, "party")
    _require_exact_keys(
        party,
        {
            "companions",
            "shared_gold",
            "shared_items",
            "tutorial_complete",
            "phase",
            "outing_rewards",
        },
        "party",
    )
    if not isinstance(party["companions"], list) or len(party["companions"]) > 1:
        raise SaveStateValidationError("party.companions must contain at most one Drifter")
    lead_profile = _canonical_profile(player)
    companion_ids = set()
    for index, companion in enumerate(party["companions"]):
        _validate_player(companion, require_signature_weapon=False)
        choice = _canonical_profile(companion).choice
        if choice == lead_profile.choice or choice in companion_ids:
            raise SaveStateValidationError("party contains a duplicate Drifter")
        companion_ids.add(choice)

    _require_int_min(party["shared_gold"], 0, "party.shared_gold")
    _validate_item_stacks(party["shared_items"], "party.shared_items")
    if not isinstance(party["tutorial_complete"], bool):
        raise SaveStateValidationError("party.tutorial_complete must be a boolean")
    try:
        phase = DungeonPhase(party["phase"])
    except (TypeError, ValueError) as error:
        raise SaveStateValidationError("party.phase is invalid") from error
    if phase is DungeonPhase.COMPLETE:
        raise SaveStateValidationError(
            "complete party phase is not supported by this save schema"
        )

    rewards = party["outing_rewards"]
    _require_mapping(rewards, "party.outing_rewards")
    _require_exact_keys(rewards, {"experience", "gold", "items"}, "party.outing_rewards")
    _require_int_min(rewards["experience"], 0, "party.outing_rewards.experience")
    _require_int_min(rewards["gold"], 0, "party.outing_rewards.gold")
    _validate_item_stacks(rewards["items"], "party.outing_rewards.items")
    has_pending_rewards = bool(
        rewards["experience"] or rewards["gold"] or rewards["items"]
    )
    has_companion = bool(party["companions"])
    if phase is DungeonPhase.OUTING:
        raise SaveStateValidationError(
            "outing cannot be saved without a battle snapshot"
        )
    if phase is DungeonPhase.OUTSIDE and (
        has_companion
        or party["shared_gold"]
        or party["tutorial_complete"]
        or has_pending_rewards
    ):
        raise SaveStateValidationError("outside party state contains dungeon progress")
    if phase in {DungeonPhase.PARTY_READY, DungeonPhase.OUTING, DungeonPhase.EXTRACTION} and not has_companion:
        raise SaveStateValidationError("active dungeon phase requires a companion")
    if phase in {DungeonPhase.HUB, DungeonPhase.PARTY_READY} and has_pending_rewards:
        raise SaveStateValidationError("pending rewards require an outing or extraction phase")
    if party["tutorial_complete"] and phase is not DungeonPhase.HUB:
        raise SaveStateValidationError("completed tutorial must be at the hub")
    if phase is DungeonPhase.HUB and (
        has_companion != party["tutorial_complete"]
    ):
        raise SaveStateValidationError(
            "hub party membership must match tutorial completion"
        )
    if phase is DungeonPhase.EXTRACTION and (
        rewards["experience"] % (1 + len(party["companions"]))
    ):
        raise SaveStateValidationError(
            "outing experience must divide evenly across the party"
        )

def _validate_party(
    party,
    player,
    *,
    require_signature_weapon=True,
    require_advancement=False,
    require_respec_state=False,
    require_discovery_bonuses=False,
    require_active_drifter_ids=False,
    require_carried_supplies=False,
    require_floor_two_state=False,
    require_floor_three_state=False,
    require_floor_four_run_state=False,
    require_floor_five_approach_run_state=False,
    require_floor_five_reunion_run_state=False,
    allow_m8_4_discovery_sources=False,
    require_hub_economy=False,
    require_region_progression=False,
    require_active_run_scope=False,
    require_equipment_instances=False,
    require_generated_equipment_state=False,
    require_modifier_instances=False,
    equipment_by_id=None,
    equipment_bonuses_by_member=None,
):
    _require_mapping(party, "party")
    expected_keys = {
        "companions",
        "shared_gold",
        "shared_items",
        "tutorial_complete",
        "phase",
        "outing_rewards",
        "floor_one_cleared",
        "floor_one_runs_started_after_clear",
        "outing_xp_multiplier_percent",
        "crafting_experience",
    }
    if require_active_drifter_ids:
        expected_keys.add("active_drifter_ids")
    if require_carried_supplies:
        expected_keys.add("carried_items")
    if require_floor_two_state:
        expected_keys.update(
            {
                "floor_two_cleared",
                "floor_two_runs_started_after_clear",
                "floor_two_run_id",
                "floor_two_outing_xp_multiplier_percent",
                "resolved_run_events",
            }
        )
    if require_floor_three_state:
        expected_keys.update(
            {
                "floor_three_cleared",
                "floor_three_runs_started_after_clear",
                "floor_three_run_id",
                "floor_three_outing_xp_multiplier_percent",
            }
        )
    if require_floor_four_run_state:
        expected_keys.update(
            {
                "floor_four_runs_started_after_clear",
                "floor_four_run_id",
                "floor_four_outing_xp_multiplier_percent",
            }
        )
    if require_region_progression:
        expected_keys.update(
            {
                "floor_four_cleared",
                "floor_five_cleared",
                "region_two_unlocked",
            }
        )
    if require_floor_five_approach_run_state:
        expected_keys.add("floor_five_approach_run_id")
    if require_floor_five_reunion_run_state:
        expected_keys.add("floor_five_reunion_run_id")
    if require_equipment_instances:
        expected_keys.add("equipment_instances")
    if require_modifier_instances:
        expected_keys.add("modifier_instances")
    if require_hub_economy:
        expected_keys.add("hub_economy")
    _require_exact_keys(party, expected_keys, "party")
    if require_hub_economy:
        _validate_hub_economy(
            party["hub_economy"],
            party=party,
            player=player,
        )
    if require_equipment_instances and equipment_by_id is None:
        equipment_by_id = _validate_equipment_instances(
            party["equipment_instances"],
            require_generation_state=require_generated_equipment_state,
        )
    if equipment_by_id is None:
        equipment_by_id = {}
    if require_modifier_instances:
        modifier_by_id = _validate_modifier_instances(party["modifier_instances"])
        if set(modifier_by_id) & set(equipment_by_id):
            raise SaveStateValidationError(
                "modifier and equipment instance IDs must be unique"
            )
    companions = party["companions"]
    max_companions = 3 if require_active_drifter_ids else 1
    if not isinstance(companions, list) or len(companions) > max_companions:
        raise SaveStateValidationError(
            f"party.companions must contain at most {max_companions} Drifters"
        )
    lead_profile = _canonical_profile(player)
    companion_ids = set()
    for index, companion in enumerate(companions):
        _validate_player(
            companion,
            require_signature_weapon=require_signature_weapon,
            require_advancement=require_advancement,
            require_respec_state=require_respec_state,
            require_discovery_bonuses=require_discovery_bonuses,
            require_equipment_refs=require_equipment_instances,
            equipment_stat_bonuses=(
                None
                if equipment_bonuses_by_member is None
                else equipment_bonuses_by_member[index]
            ),
        )
        choice = _canonical_profile(companion).choice
        if choice == lead_profile.choice or choice in companion_ids:
            raise SaveStateValidationError("party contains a duplicate Drifter")
        companion_ids.add(choice)

    active_ids = None
    if require_active_drifter_ids:
        active_ids = party["active_drifter_ids"]
        if not isinstance(active_ids, list) or len(active_ids) not in {1, 2}:
            raise SaveStateValidationError(
                "party.active_drifter_ids must contain one or two Drifters"
            )
        if any(not isinstance(value, str) or not value for value in active_ids):
            raise SaveStateValidationError(
                "party.active_drifter_ids must contain canonical IDs"
            )
        if len(active_ids) != len(set(active_ids)):
            raise SaveStateValidationError(
                "party.active_drifter_ids must not contain duplicates"
            )
        player_id = lead_profile.drifter_id
        recruited_ids = {player_id}
        recruited_ids.update(
            _canonical_profile(companion).drifter_id
            for companion in companions
        )
        if any(drifter_id not in recruited_ids for drifter_id in active_ids):
            raise SaveStateValidationError(
                "party.active_drifter_ids must refer to recruited Drifters"
            )
        expected_active_count = 2 if companions else 1
        if len(active_ids) != expected_active_count:
            raise SaveStateValidationError(
                "party.active_drifter_ids size disagrees with recruited roster"
            )
        if not companions and active_ids != [player_id]:
            raise SaveStateValidationError(
                "a solo roster must actively deploy its starting Drifter"
            )

    _require_int_min(party["shared_gold"], 0, "party.shared_gold")
    _validate_item_stacks(party["shared_items"], "party.shared_items")
    if require_carried_supplies:
        _validate_item_stacks(party["carried_items"], "party.carried_items")
        if any(
            (spec := get_supply_item(item_id)) is None or not spec.carryable
            for item_id in party["carried_items"]
        ):
            raise SaveStateValidationError(
                "party.carried_items contains an invalid carried item"
            )
        if sum(party["carried_items"].values()) > 6:
            raise SaveStateValidationError(
                "party.carried_items exceed the six-unit capacity"
            )
    _require_int_range(
        party["crafting_experience"],
        0,
        MAX_CRAFTING_EXPERIENCE,
        "party.crafting_experience",
    )
    if not isinstance(party["tutorial_complete"], bool):
        raise SaveStateValidationError(
            "party.tutorial_complete must be a boolean"
        )
    try:
        phase = DungeonPhase(party["phase"])
    except (TypeError, ValueError) as error:
        raise SaveStateValidationError("party.phase is invalid") from error
    if phase is DungeonPhase.COMPLETE:
        raise SaveStateValidationError(
            "complete party phase is not supported by this save schema"
        )

    rewards = party["outing_rewards"]
    _require_mapping(rewards, "party.outing_rewards")
    _require_exact_keys(
        rewards,
        {"experience", "gold", "items"},
        "party.outing_rewards",
    )
    _require_int_min(rewards["experience"], 0, "party.outing_rewards.experience")
    _require_int_min(rewards["gold"], 0, "party.outing_rewards.gold")
    _validate_item_stacks(rewards["items"], "party.outing_rewards.items")
    has_pending_rewards = bool(
        rewards["experience"] or rewards["gold"] or rewards["items"]
    )
    has_companion = bool(companions)
    if phase is DungeonPhase.OUTSIDE and (
        has_companion
        or party["shared_gold"]
        or party["tutorial_complete"]
        or has_pending_rewards
    ):
        raise SaveStateValidationError(
            "outside party state contains dungeon progress"
        )
    if phase in {
        DungeonPhase.PARTY_READY,
        DungeonPhase.OUTING,
        DungeonPhase.EXTRACTION,
    } and not has_companion:
        raise SaveStateValidationError(
            "active dungeon phase requires a companion"
        )
    if phase in {DungeonPhase.HUB, DungeonPhase.PARTY_READY} and has_pending_rewards:
        raise SaveStateValidationError(
            "pending rewards require an outing or extraction phase"
        )
    if phase is DungeonPhase.HUB and (
        has_companion != party["tutorial_complete"]
    ):
        raise SaveStateValidationError(
            "hub party membership must match tutorial completion"
        )
    reward_party_size = (
        len(active_ids) if active_ids is not None else 1 + len(companions)
    )
    if phase is DungeonPhase.EXTRACTION and rewards["experience"] % reward_party_size:
        raise SaveStateValidationError(
            "outing experience must divide evenly across the party"
        )

    cleared = party["floor_one_cleared"]
    if not isinstance(cleared, bool):
        raise SaveStateValidationError("party.floor_one_cleared must be a boolean")
    if cleared and not party["tutorial_complete"]:
        raise SaveStateValidationError(
            "Floor 1 cannot be cleared before the tutorial is complete"
        )
    _require_int_min(
        party["floor_one_runs_started_after_clear"],
        0,
        "party.floor_one_runs_started_after_clear",
    )
    runs_started = party["floor_one_runs_started_after_clear"]
    if runs_started and not cleared:
        raise SaveStateValidationError(
            "Floor 1 replay runs require a cleared floor"
        )
    _require_int_min(
        party["outing_xp_multiplier_percent"],
        0,
        "party.outing_xp_multiplier_percent",
    )
    multiplier = party["outing_xp_multiplier_percent"]
    if multiplier not in {20, 30, 40, 50, 100}:
        raise SaveStateValidationError(
            "party outing XP multiplier is not an authored rate"
        )
    active_floor_one = (
        party["tutorial_complete"]
        and phase is DungeonPhase.OUTING
        and (
            not require_floor_two_state
            or party["floor_two_run_id"] is None
        )
        and (
            not require_floor_three_state
            or party["floor_three_run_id"] is None
        )
        and (
            not require_floor_four_run_state
            or party["floor_four_run_id"] is None
        )
        and (
            not require_floor_five_approach_run_state
            or party["floor_five_approach_run_id"] is None
        )
        and (
            not require_floor_five_reunion_run_state
            or party["floor_five_reunion_run_id"] is None
        )
    )
    if active_floor_one:
        expected_rate = 100
        if cleared:
            if runs_started < 1:
                raise SaveStateValidationError(
                    "a Floor 1 replay requires a started replay count"
                )
            expected_rate = (50, 40, 30, 20)[min(runs_started - 1, 3)]
        if multiplier != expected_rate:
            raise SaveStateValidationError(
                "active Floor 1 run has an inconsistent XP rate"
            )
    elif multiplier != 100:
        raise SaveStateValidationError(
            "inactive Floor 1 runs must use the default XP rate"
        )

    if require_floor_two_state:
        floor_two_cleared = party["floor_two_cleared"]
        if not isinstance(floor_two_cleared, bool):
            raise SaveStateValidationError(
                "party.floor_two_cleared must be a boolean"
            )
        if floor_two_cleared and not cleared:
            raise SaveStateValidationError(
                "Floor 2 cannot be cleared before Floor 1"
            )
        floor_two_runs = party["floor_two_runs_started_after_clear"]
        _require_int_min(
            floor_two_runs,
            0,
            "party.floor_two_runs_started_after_clear",
        )
        if floor_two_runs and not floor_two_cleared:
            raise SaveStateValidationError(
                "Floor 2 replay runs require a cleared floor"
            )

        run_id = party["floor_two_run_id"]
        if run_id is not None and not _valid_persisted_run_id(run_id):
            raise SaveStateValidationError("party.floor_two_run_id is invalid")
        floor_two_multiplier = party[
            "floor_two_outing_xp_multiplier_percent"
        ]
        _require_int_min(
            floor_two_multiplier,
            0,
            "party.floor_two_outing_xp_multiplier_percent",
        )
        if floor_two_multiplier not in {20, 30, 40, 50, 100}:
            raise SaveStateValidationError(
                "Floor 2 outing XP multiplier is not an authored rate"
            )

        events = party["resolved_run_events"]
        if not isinstance(events, list):
            raise SaveStateValidationError(
                "party.resolved_run_events must be a list"
            )
        try:
            active_run_id = None
            active_floor_id = None
            active_route_id = None
            for field, floor_id, route_id in (
                ("floor_five_reunion_run_id", "floor_five", "floor_five_reunion"),
                ("floor_five_approach_run_id", "floor_five", "floor_five_approach"),
                ("floor_four_run_id", "floor_four", "floor_four"),
                ("floor_three_run_id", "floor_three", "floor_three"),
                ("floor_two_run_id", "floor_two", "floor_two"),
            ):
                if field in party and party[field] is not None:
                    active_run_id = party[field]
                    active_floor_id = floor_id
                    active_route_id = route_id
                    break
            validate_run_event_history(
                events,
                active_drifter_ids=active_ids,
                active_run_id=active_run_id,
                active_floor_id=active_floor_id,
                active_route_id=active_route_id,
                require_active_run_scope=require_active_run_scope,
                allow_m8_4_discovery_sources=allow_m8_4_discovery_sources,
                allow_m8_8_reunion=require_floor_five_reunion_run_state,
            )
        except (TypeError, ValueError) as error:
            raise SaveStateValidationError(
                f"party.resolved_run_events is invalid: {error}"
            ) from error

        active_floor_two = run_id is not None
        if active_floor_two:
            if not cleared or not party["tutorial_complete"]:
                raise SaveStateValidationError(
                    "Floor 2 run requires a completed Floor 1"
                )
            if phase not in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}:
                raise SaveStateValidationError(
                    "active Floor 2 run must be an outing or extraction"
                )
            expected_floor_two_rate = 100
            if floor_two_cleared:
                if floor_two_runs < 1:
                    raise SaveStateValidationError(
                        "Floor 2 replay requires a started replay count"
                    )
                expected_floor_two_rate = (50, 40, 30, 20)[
                    min(floor_two_runs - 1, 3)
                ]
            if floor_two_multiplier != expected_floor_two_rate:
                raise SaveStateValidationError(
                    "active Floor 2 run has an inconsistent XP rate"
                )
        elif floor_two_multiplier != 100:
            raise SaveStateValidationError(
                "inactive Floor 2 runs must use the default XP rate"
            )

    if require_floor_three_state:
        floor_three_cleared = party["floor_three_cleared"]
        if not isinstance(floor_three_cleared, bool):
            raise SaveStateValidationError(
                "party.floor_three_cleared must be a boolean"
            )
        if floor_three_cleared and not party["floor_two_cleared"]:
            raise SaveStateValidationError(
                "Floor 3 cannot be cleared before Floor 2"
            )
        floor_three_runs = party["floor_three_runs_started_after_clear"]
        _require_int_min(
            floor_three_runs,
            0,
            "party.floor_three_runs_started_after_clear",
        )
        if floor_three_runs and not floor_three_cleared:
            raise SaveStateValidationError(
                "Floor 3 replay runs require a cleared floor"
            )
        floor_three_run_id = party["floor_three_run_id"]
        if floor_three_run_id is not None and not _valid_persisted_run_id(
            floor_three_run_id
        ):
            raise SaveStateValidationError(
                "party.floor_three_run_id is invalid"
            )
        if floor_three_run_id is not None and party["floor_two_run_id"] is not None:
            raise SaveStateValidationError(
                "only one dungeon floor may be active"
            )
        floor_three_multiplier = party[
            "floor_three_outing_xp_multiplier_percent"
        ]
        _require_int_min(
            floor_three_multiplier,
            0,
            "party.floor_three_outing_xp_multiplier_percent",
        )
        if floor_three_multiplier not in {20, 30, 40, 50, 100}:
            raise SaveStateValidationError(
                "Floor 3 outing XP multiplier is not an authored rate"
            )
        if floor_three_run_id is not None:
            if (
                not party["floor_two_cleared"]
                or not party["tutorial_complete"]
                or len(companions) != 3
            ):
                raise SaveStateValidationError(
                    "Floor 3 run requires a cleared Floor 2 and four recruited Drifters"
                )
            if phase not in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}:
                raise SaveStateValidationError(
                    "active Floor 3 run must be an outing or extraction"
                )
            expected_floor_three_rate = 100
            if floor_three_cleared:
                if floor_three_runs < 1:
                    raise SaveStateValidationError(
                        "Floor 3 replay requires a started replay count"
                    )
                expected_floor_three_rate = (50, 40, 30, 20)[
                    min(floor_three_runs - 1, 3)
                ]
            if floor_three_multiplier != expected_floor_three_rate:
                raise SaveStateValidationError(
                    "active Floor 3 run has an inconsistent XP rate"
                )
        elif floor_three_multiplier != 100:
            raise SaveStateValidationError(
                "inactive Floor 3 runs must use the default XP rate"
            )

    if require_floor_four_run_state:
        floor_four_runs = party["floor_four_runs_started_after_clear"]
        _require_int_min(
            floor_four_runs,
            0,
            "party.floor_four_runs_started_after_clear",
        )
        floor_four_run_id = party["floor_four_run_id"]
        if floor_four_run_id is not None and not _valid_persisted_run_id(
            floor_four_run_id
        ):
            raise SaveStateValidationError("party.floor_four_run_id is invalid")
        if floor_four_run_id is not None and (
            party["floor_two_run_id"] is not None
            or party["floor_three_run_id"] is not None
        ):
            raise SaveStateValidationError("only one dungeon floor may be active")
        floor_four_multiplier = party[
            "floor_four_outing_xp_multiplier_percent"
        ]
        _require_int_min(
            floor_four_multiplier,
            0,
            "party.floor_four_outing_xp_multiplier_percent",
        )
        if floor_four_multiplier not in {20, 30, 40, 50, 100}:
            raise SaveStateValidationError(
                "Floor 4 outing XP multiplier is not an authored rate"
            )
        if floor_four_run_id is not None:
            if (
                not party["floor_three_cleared"]
                or not party["tutorial_complete"]
                or len(companions) != 3
            ):
                raise SaveStateValidationError(
                    "Floor 4 run requires a cleared Floor 3 and four recruited Drifters"
                )
            if phase not in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}:
                raise SaveStateValidationError(
                    "active Floor 4 run must be an outing or extraction"
                )
            expected_floor_four_rate = 100
            if party["floor_four_cleared"]:
                if floor_four_runs < 1:
                    raise SaveStateValidationError(
                        "Floor 4 replay requires a started replay count"
                    )
                expected_floor_four_rate = (50, 40, 30, 20)[
                    min(floor_four_runs - 1, 3)
                ]
            if floor_four_multiplier != expected_floor_four_rate:
                raise SaveStateValidationError(
                    "active Floor 4 run has an inconsistent XP rate"
                )
        elif floor_four_multiplier != 100:
            raise SaveStateValidationError(
                "inactive Floor 4 runs must use the default XP rate"
            )
        if floor_four_runs and not party["floor_four_cleared"]:
            raise SaveStateValidationError(
                "Floor 4 replay runs require a cleared floor"
            )

    if require_floor_five_approach_run_state:
        floor_five_run_id = party["floor_five_approach_run_id"]
        if floor_five_run_id is not None and not _valid_persisted_run_id(
            floor_five_run_id
        ):
            raise SaveStateValidationError(
                "party.floor_five_approach_run_id is invalid"
            )
        active_run_ids = [
            party["floor_two_run_id"],
            party["floor_three_run_id"],
            party["floor_four_run_id"],
            floor_five_run_id,
        ]
        if sum(run_id is not None for run_id in active_run_ids) > 1:
            raise SaveStateValidationError("only one dungeon floor may be active")
        if floor_five_run_id is not None:
            if (
                not party["floor_four_cleared"]
                or not party["tutorial_complete"]
                or len(companions) != 3
                or active_ids is None
                or len(active_ids) != 2
            ):
                raise SaveStateValidationError(
                    "Floor V approach requires Floor IV clear and four permanent Drifters"
                )
            if phase not in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}:
                raise SaveStateValidationError(
                    "active Floor V approach must be an outing or extraction"
                )

    if require_floor_five_reunion_run_state:
        reunion_run_id = party["floor_five_reunion_run_id"]
        if reunion_run_id is not None and not _valid_persisted_run_id(
            reunion_run_id
        ):
            raise SaveStateValidationError(
                "party.floor_five_reunion_run_id is invalid"
            )
        active_run_ids = [
            party["floor_two_run_id"],
            party["floor_three_run_id"],
            party["floor_four_run_id"],
            party["floor_five_approach_run_id"],
            reunion_run_id,
        ]
        if sum(run_id is not None for run_id in active_run_ids) > 1:
            raise SaveStateValidationError("only one dungeon floor may be active")
        if reunion_run_id is not None:
            if (
                not party["floor_four_cleared"]
                or not party["tutorial_complete"]
                or len(companions) != 3
                or active_ids is None
                or len(active_ids) != 2
            ):
                raise SaveStateValidationError(
                    "Floor V reunion requires Floor IV clear and four permanent Drifters"
                )
            if phase is not DungeonPhase.OUTING:
                raise SaveStateValidationError(
                    "active Floor V reunion must be an outing"
                )

    if require_region_progression:
        floor_four_cleared = party["floor_four_cleared"]
        floor_five_cleared = party["floor_five_cleared"]
        region_two_unlocked = party["region_two_unlocked"]
        for name, value in (
            ("floor_four_cleared", floor_four_cleared),
            ("floor_five_cleared", floor_five_cleared),
            ("region_two_unlocked", region_two_unlocked),
        ):
            if not isinstance(value, bool):
                raise SaveStateValidationError(
                    f"party.{name} must be a boolean"
                )
        if floor_four_cleared and (
            not party["floor_three_cleared"]
            or not party["tutorial_complete"]
            or len(party["companions"]) != 3
        ):
            raise SaveStateValidationError(
                "Floor 4 clear requires Floor 3 and four permanent Drifters"
            )
        if floor_five_cleared and not floor_four_cleared:
            raise SaveStateValidationError("Floor 5 cannot be cleared before Floor 4")
        if region_two_unlocked and not floor_five_cleared:
            raise SaveStateValidationError(
                "Region 2 unlock requires the Floor 5 clear"
            )

    return equipment_by_id

def _valid_persisted_run_id(value):
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 80
        and ("a" <= value[0] <= "z" or "0" <= value[0] <= "9")
        and all(
            "a" <= character <= "z"
            or "0" <= character <= "9"
            or character in "-_"
            for character in value
        )
    )

def _validate_item_stacks(items, path):
    _require_mapping(items, path)
    for item_id, quantity in items.items():
        if not isinstance(item_id, str) or not item_id:
            raise SaveStateValidationError(f"{path} contains an invalid item ID")
        _require_int_min(quantity, 1, f"{path}.{item_id}")

def _validate_equipment_references(references, path):
    _require_mapping(references, path)
    expected_slots = set(PlayerState.EQUIPMENT_REFERENCE_SLOTS)
    _require_exact_keys(references, expected_slots, path)
    for slot, instance_id in references.items():
        if instance_id is None:
            continue
        if not isinstance(instance_id, str):
            raise SaveStateValidationError(
                f"{path}.{slot} must be a canonical equipment UUID or null"
            )
        try:
            canonical_id = str(UUID(instance_id))
        except (TypeError, ValueError, AttributeError) as error:
            raise SaveStateValidationError(
                f"{path}.{slot} must be a canonical equipment UUID or null"
            ) from error
        if canonical_id != instance_id:
            raise SaveStateValidationError(
                f"{path}.{slot} must be a canonical equipment UUID or null"
            )

def _validate_equipment_instances(instances, *, require_generation_state=True):
    if not isinstance(instances, list):
        raise SaveStateValidationError("party.equipment_instances must be a list")
    by_id = {}
    for index, snapshot in enumerate(instances):
        try:
            if not require_generation_state and isinstance(snapshot, dict):
                historical_keys = {
                    "instance_id",
                    "definition_id",
                    "source_id",
                    "secured",
                    "stat_bonuses",
                }
                if set(snapshot) != historical_keys:
                    raise ValueError(
                        "schema-19 equipment instance has an invalid shape"
                    )
                snapshot = deepcopy(snapshot)
                template = get_equipment_template(snapshot.get("definition_id"))
                snapshot["rarity"] = "common" if template.is_armor else None
                snapshot["upgrade_rank"] = 0
                snapshot["modifier_slots"] = {}
            instance = EquipmentInstance.from_snapshot(snapshot)
        except (TypeError, ValueError, KeyError) as error:
            raise SaveStateValidationError(
                f"party.equipment_instances[{index}] is invalid: {error}"
            ) from error
        if instance.instance_id in by_id:
            raise SaveStateValidationError(
                "party.equipment_instances IDs must be unique"
            )
        by_id[instance.instance_id] = instance
    return by_id

def _validate_modifier_instances(instances):
    if not isinstance(instances, list):
        raise SaveStateValidationError("party.modifier_instances must be a list")
    by_id = {}
    for index, snapshot in enumerate(instances):
        try:
            instance = ArmorModifierInstance.from_snapshot(snapshot)
        except (TypeError, ValueError, KeyError) as error:
            raise SaveStateValidationError(
                f"party.modifier_instances[{index}] is invalid: {error}"
            ) from error
        if instance.instance_id in by_id:
            raise SaveStateValidationError(
                "party.modifier_instances IDs must be unique"
            )
        by_id[instance.instance_id] = instance
    return by_id

def _validate_legacy_expedition_outcomes(expedition):
    if not isinstance(expedition, dict) or set(expedition) != {
        "energy", "energy_anchor_utc", "active_assignment", "reports"
    }:
        raise SaveStateValidationError("pre-M8.5 expedition state has an invalid shape")
    assignment = expedition["active_assignment"]
    legacy_assignment_keys = {
        "assignment_id", "outing_floor_id", "destination_floor_id", "category",
        "expedition_drifter_ids", "started_at_utc", "last_observed_at_utc",
        "completed_at_utc",
    }
    if assignment is not None:
        if not isinstance(assignment, dict) or set(assignment) != legacy_assignment_keys:
            raise SaveStateValidationError(
                "pre-M8.5 assignment contains post-M8.5 outcome data"
            )
        if (
            assignment.get("category") not in {"training", "material"}
            or assignment.get("outing_floor_id") not in {"floor_one", "floor_two"}
            or assignment.get("destination_floor_id")
            not in {"floor_one", "floor_two", "floor_three"}
        ):
            raise SaveStateValidationError(
                "pre-M8.5 assignment contains post-M8.5 expedition content"
            )
    reports = expedition["reports"]
    if not isinstance(reports, list):
        raise SaveStateValidationError("pre-M8.5 reports must be a list")
    legacy_report_keys = {
        "report_id", "outing_floor_id", "destination_floor_id", "category",
        "expedition_drifter_ids", "started_at_utc", "completed_at_utc",
        "secured_base_xp", "experience_awards", "reward_item_id",
        "reward_quantity", "claimed",
    }
    for report in reports:
        if not isinstance(report, dict) or set(report) != legacy_report_keys:
            raise SaveStateValidationError(
                "pre-M8.5 report contains post-M8.5 outcome data"
            )
        if (
            report.get("category") not in {"training", "material"}
            or report.get("outing_floor_id") not in {"floor_one", "floor_two"}
            or report.get("destination_floor_id")
            not in {"floor_one", "floor_two", "floor_three"}
        ):
            raise SaveStateValidationError(
                "pre-M8.5 report contains post-M8.5 expedition content"
            )
        if report["category"] == "material":
            expected_item = {
                "floor_one": "grade_i_metal",
                "floor_two": "grade_ii_metal",
                "floor_three": "grade_iii_metal",
            }[report["destination_floor_id"]]
            if (
                report.get("reward_item_id") != expected_item
                or report.get("reward_quantity") != 1
            ):
                raise SaveStateValidationError(
                    "pre-M8.5 Material report reward must be exactly one "
                    "floor-eligible Metal"
                )

def _legacy_expedition_outcome(record):
    if record["category"] == "training":
        return None
    destination = record["destination_floor_id"]
    grade = {"floor_one": "i", "floor_two": "ii", "floor_three": "iii"}.get(
        destination
    )
    if grade is None:
        raise SaveStateValidationError(
            "legacy Material report has no historical destination source"
        )
    return {
        "source_id": None,
        "reward_item_id": f"grade_{grade}_metal",
        "reward_quantity": 1,
    }

def _validate_player(
    player,
    *,
    require_signature_weapon=True,
    require_advancement=False,
    require_respec_state=False,
    require_discovery_bonuses=False,
    require_equipment_refs=False,
    equipment_stat_bonuses=None,
):
    _require_mapping(player, "player")
    allowed_keys = {
        "identity",
        "attributes",
        "resources",
        "progression",
        "gold",
        "inventory",
        "run_state",
        "equipment",
    }
    if require_signature_weapon:
        allowed_keys.add("signature_weapon")
    if require_advancement:
        allowed_keys.add("advancement")
    if require_discovery_bonuses:
        allowed_keys.add("permanent_discovery_bonuses")
    if require_equipment_refs:
        allowed_keys.add("equipment_refs")
    _require_exact_keys(
        {key for key in player if key != "combat"},
        allowed_keys,
        "player",
    )
    profile = _canonical_profile(player)
    _validate_stats(player["attributes"])
    progression = player["progression"]
    _require_mapping(progression, "player.progression")
    _require_exact_keys(
        progression,
        {"level", "exp", "growth_points"},
        "player.progression",
    )
    _require_int_range(progression["level"], MINIMUM_LEVEL, MAXIMUM_LEVEL, "player.progression.level")
    threshold = xp_required_for_next_level(progression["level"])
    _require_int(progression["exp"], "player.progression.exp")
    if progression["exp"] < 0 or (threshold is not None and progression["exp"] >= threshold) or (threshold is None and progression["exp"] != 0):
        raise SaveStateValidationError("player progression contains invalid EXP")
    _require_int_min(progression["growth_points"], 0, "player.progression.growth_points")
    discovery_bonuses = (
        player.get("permanent_discovery_bonuses")
        if require_discovery_bonuses
        else {"max_hp": 0, "max_mana": 0, "growth_points_awarded": 0}
    )
    if require_discovery_bonuses:
        _validate_permanent_discovery_bonuses(discovery_bonuses)
    if require_equipment_refs:
        _validate_equipment_references(
            player["equipment_refs"], "player.equipment_refs"
        )
    if progression["growth_points"] > (
        (progression["level"] - 1) * 3
        + discovery_bonuses["growth_points_awarded"]
    ):
        raise SaveStateValidationError("player growth points exceed earned points")
    _validate_resources(
        player["resources"],
        player["attributes"],
        progression,
        discovery_bonuses,
        equipment_stat_bonuses,
    )
    _require_int_min(player["gold"], 0, "player.gold")
    if not isinstance(player["inventory"], list):
        raise SaveStateValidationError("player.inventory must be a list")
    for index, item in enumerate(player["inventory"]):
        _validate_item(item, f"player.inventory[{index}]")
    _validate_run_state(player["run_state"])
    equipment = player["equipment"]
    _require_mapping(equipment, "player.equipment")
    _require_exact_keys(equipment, set(PlayerState.EQUIPMENT_SLOTS), "player.equipment")
    for slot, item in equipment.items():
        if item is not None:
            _validate_weapon(item, f"player.equipment.{slot}")
    if require_signature_weapon:
        _validate_signature_weapon(player["signature_weapon"], equipment)
    if require_advancement:
        _validate_advancement(
            player["advancement"],
            profile,
            progression["level"],
            player["attributes"],
            progression["growth_points"],
            (progression["level"] - 1) * 3
            + discovery_bonuses["growth_points_awarded"],
            require_respec_state=require_respec_state,
        )

def _validate_permanent_discovery_bonuses(bonuses):
    _require_mapping(bonuses, "player.permanent_discovery_bonuses")
    _require_exact_keys(
        bonuses,
        {"max_hp", "max_mana", "growth_points_awarded"},
        "player.permanent_discovery_bonuses",
    )
    for name, value in bonuses.items():
        _require_int_min(value, 0, f"player.permanent_discovery_bonuses.{name}")

def _validate_advancement(
    snapshot,
    profile,
    level,
    attributes,
    growth_points,
    earned_growth_points,
    *,
    require_respec_state,
):
    try:
        normal_move_ids, super_move_ids = move_ids_for_kit(
            profile.drifter_id,
            profile.combat_moves,
        )
        advancement = AdvancementState.from_snapshot(
            profile.drifter_id,
            normal_move_ids,
            super_move_ids,
            snapshot,
            level=level,
            require_respec_state=require_respec_state,
        )
        if require_respec_state:
            for stat_name, purchased in snapshot["purchased_stat_points"].items():
                starting = getattr(profile.stats, stat_name)
                if purchased > attributes[stat_name] - starting:
                    raise ValueError(
                        f"purchased {stat_name} points exceed the Drifter's stats"
                    )
        if growth_points + advancement.purchased_growth_point_cost > earned_growth_points:
            raise ValueError("advancement purchases exceed earned Growth Points")
    except (KeyError, TypeError, ValueError) as error:
        raise SaveStateValidationError(
            f"player advancement is invalid: {error}"
        ) from error

def _validate_signature_weapon(snapshot, equipment):
    _require_mapping(snapshot, "player.signature_weapon")
    _require_exact_keys(
        snapshot,
        {
            "weapon_id",
            "components",
            "slot_progress",
            "learned_technique_ids",
            "tier_v_success",
        },
        "player.signature_weapon",
    )
    weapon_id = snapshot["weapon_id"]
    if not isinstance(weapon_id, str) or not weapon_id:
        raise SaveStateValidationError(
            "player.signature_weapon.weapon_id must be a non-empty string"
        )
    weapon_snapshot = equipment["weapon"]
    if weapon_snapshot is None:
        raise SaveStateValidationError("signature weapon is not equipped")
    try:
        weapon = create_weapon_from_persistence_key(weapon_snapshot["type"])
        progression = get_weapon_spec(weapon.item_id).progression
    except (KeyError, TypeError, ValueError) as error:
        raise SaveStateValidationError("signature weapon is invalid") from error
    if weapon_id != weapon.item_id:
        raise SaveStateValidationError(
            "signature weapon ID does not match equipped weapon"
        )
    if progression is None:
        raise SaveStateValidationError("signature weapon progression is missing")
    components = snapshot["components"]
    _require_mapping(components, "player.signature_weapon.components")
    expected_slots = {slot.slot_id for slot in progression.slots}
    _require_exact_keys(
        components,
        expected_slots,
        "player.signature_weapon.components",
    )
    for slot_id, component_id in components.items():
        if not isinstance(component_id, str) or not component_id:
            raise SaveStateValidationError(
                f"player.signature_weapon.components.{slot_id} must be a non-empty string"
            )
        try:
            component = get_weapon_component_spec(progression, component_id)
        except ValueError as error:
            raise SaveStateValidationError(
                f"player.signature_weapon.components.{slot_id} is unknown"
            ) from error
        if component.slot_id != slot_id:
            raise SaveStateValidationError(
                f"player.signature_weapon.components.{slot_id} is incompatible with its slot"
            )
    slots = snapshot["slot_progress"]
    _require_mapping(slots, "player.signature_weapon.slot_progress")
    _require_exact_keys(
        slots,
        expected_slots,
        "player.signature_weapon.slot_progress",
    )
    for slot_id, value in slots.items():
        _require_int_range(
            value,
            0,
            100,
            f"player.signature_weapon.slot_progress.{slot_id}",
        )
    techniques = snapshot["learned_technique_ids"]
    if not isinstance(techniques, list):
        raise SaveStateValidationError(
            "player.signature_weapon.learned_technique_ids must be a list"
        )
    if any(not isinstance(technique_id, str) or not technique_id for technique_id in techniques):
        raise SaveStateValidationError("learned technique IDs must be non-empty strings")
    if len(techniques) != len(set(techniques)):
        raise SaveStateValidationError("learned technique IDs must be unique")
    if not isinstance(snapshot["tier_v_success"], bool):
        raise SaveStateValidationError(
            "player.signature_weapon.tier_v_success must be a boolean"
        )

def _validate_stats(attributes):
    _require_mapping(attributes, "player.attributes")
    _require_exact_keys(attributes, set(PermanentStats.STAT_NAMES), "player.attributes")
    for name in PermanentStats.STAT_NAMES:
        _require_int_range(attributes[name], 1, 100, f"player.attributes.{name}")

def _validate_resources(
    resources,
    attributes,
    progression,
    discovery_bonuses=None,
    equipment_stat_bonuses=None,
):
    _require_mapping(resources, "player.resources")
    _require_exact_keys(resources, {"health", "mana", "super"}, "player.resources")
    level = progression["level"]
    bonuses = discovery_bonuses or {"max_hp": 0, "max_mana": 0}
    equipment_bonuses = equipment_stat_bonuses or {}
    expected_health = (
        _maximum_hp(
            attributes["constitution"] + equipment_bonuses.get("constitution", 0),
            level,
        )
        + bonuses["max_hp"]
    )
    expected_mana = (
        _maximum_mana(
            attributes["spirit"] + equipment_bonuses.get("spirit", 0),
            level,
        )
        + bonuses["max_mana"]
    )
    for name, expected_maximum in (("health", expected_health), ("mana", expected_mana)):
        resource = resources[name]
        _require_mapping(resource, f"player.resources.{name}")
        _require_exact_keys(resource, {"current", "maximum"}, f"player.resources.{name}")
        if resource["maximum"] != expected_maximum:
            raise SaveStateValidationError(f"{name} maximum does not match canonical scaling")
        _require_int_range(resource["current"], 0, expected_maximum, f"player.resources.{name}.current")
    super_resource = resources["super"]
    _require_mapping(super_resource, "player.resources.super")
    _require_exact_keys(super_resource, {"current", "maximum"}, "player.resources.super")
    if super_resource["maximum"] != Super.MAXIMUM:
        raise SaveStateValidationError("super maximum is not canonical")
    _require_int_range(super_resource["current"], 0, Super.MAXIMUM, "player.resources.super.current")

def _maximum_hp(constitution, level):
    from app.player.scaling import maximum_hp_from_constitution
    return maximum_hp_from_constitution(constitution, level=level)

def _maximum_mana(spirit, level):
    from app.player.scaling import maximum_mana_from_spirit
    return maximum_mana_from_spirit(spirit, level=level)

def _validate_item(item, path):
    if isinstance(item, dict):
        _validate_weapon(item, path)
    elif not (item is None or isinstance(item, (str, bool, int, float))):
        raise SaveStateValidationError(f"{path} is not a serializable item")

def _validate_weapon(item, path):
    _require_mapping(item, path)
    _reconstruct_weapon(item, path)

def _validate_run_state(run_state):
    _require_mapping(run_state, "player.run_state")
    _require_exact_keys(run_state, {"inventory", "prepared_payloads"}, "player.run_state")
    inventory = run_state["inventory"]
    _require_mapping(inventory, "player.run_state.inventory")
    for item_id, quantity in inventory.items():
        try:
            RunItemId(item_id)
        except (TypeError, ValueError) as error:
            raise SaveStateValidationError("unknown run item identifier") from error
        _require_int_min(quantity, 0, f"player.run_state.inventory.{item_id}")
    payloads = run_state["prepared_payloads"]
    _require_mapping(payloads, "player.run_state.prepared_payloads")
    for payload_id, infusion in payloads.items():
        try:
            PreparedPayloadId(payload_id)
        except (TypeError, ValueError) as error:
            raise SaveStateValidationError("unknown prepared payload identifier") from error
        if infusion is not None:
            try:
                InfusionKind(infusion)
            except (TypeError, ValueError) as error:
                raise SaveStateValidationError("unknown infusion kind") from error

def _validate_story(story, *, require_knowledge_facts=False):
    _require_mapping(story, "story")
    expected_keys = {
        "current_chapter",
        "current_scene",
        "current_location",
        "story_flags",
        "completed_events",
        "player_decisions",
    }
    if require_knowledge_facts:
        expected_keys.add("knowledge_facts")
    _require_exact_keys(story, expected_keys, "story")
    for name in ("current_chapter", "current_scene", "current_location"):
        if story[name] is not None and not isinstance(story[name], str):
            raise SaveStateValidationError(f"story.{name} must be a string or null")
    _validate_unique_string_list(story["story_flags"], "story.story_flags")
    _validate_unique_string_list(story["completed_events"], "story.completed_events")
    _require_mapping(story["player_decisions"], "story.player_decisions")
    validate_plain_value(story["player_decisions"], "story.player_decisions")
    if require_knowledge_facts:
        facts = story["knowledge_facts"]
        _require_mapping(facts, "story.knowledge_facts")
        if any(
            not isinstance(fact_id, str) or fact_id not in M8_KNOWLEDGE_FACT_IDS
            for fact_id in facts
        ):
            raise SaveStateValidationError(
                "story.knowledge_facts contains an unknown fact ID"
            )
        if any(
            not isinstance(status, str)
            or status not in {"rumored", "confirmed"}
            for status in facts.values()
        ):
            raise SaveStateValidationError(
                "story.knowledge_facts contains an invalid status"
            )

def _validate_world(
    world,
    *,
    require_permanent_discovery_claims=False,
    require_discovered_permanent_discovery_sources=False,
    require_authored_discovery_sources=False,
    allow_m8_4_discovery_sources=False,
):
    _require_mapping(world, "world")
    expected_keys = {
        "discovered_locations",
        "defeated_encounters",
        "opened_objects",
        "consumed_objects",
        "dungeon_changes",
    }
    if require_permanent_discovery_claims:
        expected_keys.add("permanent_discovery_claims")
    if require_discovered_permanent_discovery_sources:
        expected_keys.add("discovered_permanent_discovery_sources")
    _require_exact_keys(world, expected_keys, "world")
    for name in ("discovered_locations", "defeated_encounters", "opened_objects", "consumed_objects"):
        _validate_unique_string_list(world[name], f"world.{name}")
    if require_permanent_discovery_claims:
        _validate_unique_string_list(
            world["permanent_discovery_claims"],
            "world.permanent_discovery_claims",
        )
        if any(
            not is_valid_permanent_discovery_source_id(value)
            for value in world["permanent_discovery_claims"]
        ):
            raise SaveStateValidationError(
                "world contains a malformed permanent discovery source ID"
            )
        if not allow_m8_4_discovery_sources:
            _validate_m8_4_discovery_source_ids(
                world["permanent_discovery_claims"]
            )
        if require_authored_discovery_sources:
            _validate_authored_discovery_source_ids(
                world["permanent_discovery_claims"]
            )
    if require_discovered_permanent_discovery_sources:
        _validate_unique_string_list(
            world["discovered_permanent_discovery_sources"],
            "world.discovered_permanent_discovery_sources",
        )
        discovered_sources = world["discovered_permanent_discovery_sources"]
        if any(
            not is_valid_permanent_discovery_source_id(value)
            for value in discovered_sources
        ):
            raise SaveStateValidationError(
                "world contains a malformed discovered discovery source ID"
            )
        if not allow_m8_4_discovery_sources:
            _validate_m8_4_discovery_source_ids(discovered_sources)
        if require_authored_discovery_sources:
            _validate_authored_discovery_source_ids(discovered_sources)
        if not set(world["permanent_discovery_claims"]).issubset(
            discovered_sources
        ):
            raise SaveStateValidationError(
                "claimed discovery sources must be recorded as discovered"
            )
    _require_mapping(world["dungeon_changes"], "world.dungeon_changes")
    validate_plain_value(world["dungeon_changes"], "world.dungeon_changes")

def _validate_authored_discovery_source_ids(source_ids):
    for source_id in source_ids:
        try:
            get_known_permanent_discovery_source(source_id)
        except ValueError as error:
            raise SaveStateValidationError(
                f"world contains an unknown permanent discovery source: {source_id}"
            ) from error

def _validate_m8_4_discovery_source_ids(source_ids):
    for source_id in source_ids:
        try:
            get_known_permanent_discovery_source(source_id)
        except ValueError:
            continue
        if get_permanent_discovery_search_floor_id(source_id) in {
            "floor_four",
            "floor_five",
        }:
            raise SaveStateValidationError(
                "world contains M8.4 discovery evidence"
            )

def _validate_legacy_overworld(overworld, world):
    _require_mapping(overworld, "overworld")
    _require_exact_keys(overworld, {"current_route_node_id", "surface_route_begun", "dungeon_entrance_reached", "route_complete", "resolved_rest_node_ids", "current_contextual_route_phase"}, "overworld")
    node_id = overworld["current_route_node_id"]
    try:
        node = get_route_node_spec(node_id)
    except (TypeError, ValueError) as error:
        raise SaveStateValidationError("overworld has an unknown route node") from error
    for name in ("surface_route_begun", "dungeon_entrance_reached", "route_complete"):
        if not isinstance(overworld[name], bool):
            raise SaveStateValidationError(f"overworld.{name} must be a boolean")
    index = _SURFACE_ROUTE_NODE_IDS.index(node_id)
    if index > 0 and not overworld["surface_route_begun"]:
        raise SaveStateValidationError("advanced route must have begun")
    at_dungeon = node_id == _DUNGEON_ENTRANCE_NODE_ID
    if overworld["dungeon_entrance_reached"] != at_dungeon or overworld["route_complete"] != at_dungeon:
        raise SaveStateValidationError("overworld completion flags are inconsistent")
    rests = overworld["resolved_rest_node_ids"]
    required_rests = [
        route_node_id
        for route_node_id in _SURFACE_ROUTE_NODE_IDS[:index]
        if get_route_node_spec(route_node_id).kind is RouteNodeKind.REST
    ]
    if rests != required_rests:
        raise SaveStateValidationError("resolved Rest IDs must use authored order")
    if not isinstance(rests, list) or any(
        rest not in _SURFACE_REST_NODE_IDS for rest in rests
    ):
        raise SaveStateValidationError("overworld contains an unknown Rest ID")
    phase = overworld["current_contextual_route_phase"]
    try:
        phase = ContextualRoutePhase(phase)
    except (TypeError, ValueError) as error:
        raise SaveStateValidationError("overworld has an invalid contextual phase") from error
    if node.kind in {RouteNodeKind.REST, RouteNodeKind.DUNGEON_ENTRANCE} and phase is not ContextualRoutePhase.NONE:
        raise SaveStateValidationError("Rest and dungeon nodes cannot offer combat phases")
    if node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS} and phase not in {
        ContextualRoutePhase.ENTER_ENCOUNTER,
        ContextualRoutePhase.RETRY,
    }:
        raise SaveStateValidationError("combat nodes require an encounter phase")
    route_encounters = set(_SURFACE_ENCOUNTER_NODES)
    required_encounters = {
        node.encounter_id
        for node in _SURFACE_ROUTE.nodes[:index]
        if node.encounter_id is not None
    }
    route_defeated = {
        encounter_id
        for encounter_id in world["defeated_encounters"]
        if encounter_id in route_encounters
    }
    if route_defeated != required_encounters:
        raise SaveStateValidationError("route completion is not a valid authored prefix")
    for encounter_id in world["defeated_encounters"]:
        if encounter_id in route_encounters:
            encounter_node = _SURFACE_ENCOUNTER_NODES[encounter_id]
            route_index = _SURFACE_ROUTE_NODE_IDS.index(encounter_node.node_id)
            if encounter_node.kind not in {
                RouteNodeKind.COMBAT,
                RouteNodeKind.BOSS,
            }:
                raise SaveStateValidationError("non-combat route node is not an encounter")
            if route_index >= index:
                raise SaveStateValidationError("a future route encounter is already defeated")

def _validate_overworld(
    overworld,
    world,
    *,
    allow_floor_three=False,
    allow_floor_four=False,
    allow_floor_five=False,
    allow_floor_five_reunion=False,
):
    _require_mapping(overworld, "overworld")
    _require_exact_keys(
        overworld,
        {
            "active_route_id",
            "current_route_node_id",
            "surface_route_begun",
            "dungeon_entrance_reached",
            "route_complete",
            "resolved_rest_node_ids",
            "current_contextual_route_phase",
        },
        "overworld",
    )
    route_id = overworld["active_route_id"]
    if route_id == "surface":
        _validate_legacy_overworld(
            {
                key: value
                for key, value in overworld.items()
                if key != "active_route_id"
            },
            world,
        )
        return
    if route_id == "floor_three" and not allow_floor_three:
        raise SaveStateValidationError(
            "legacy save cannot contain an active Floor 3 route"
        )
    if route_id == "floor_four" and not allow_floor_four:
        raise SaveStateValidationError(
            "legacy save cannot contain an active Floor 4 route"
        )
    if route_id == "floor_five_approach" and not allow_floor_five:
        raise SaveStateValidationError(
            "legacy save cannot contain an active Floor V approach route"
        )
    if route_id == "floor_five_reunion" and not allow_floor_five_reunion:
        raise SaveStateValidationError(
            "legacy save cannot contain an active Floor V reunion route"
        )
    if route_id not in {
        "floor_one",
        "floor_two",
        "floor_three",
        "floor_four",
        "floor_five_approach",
        "floor_five_reunion",
    }:
        raise SaveStateValidationError("overworld has an unknown active route")
    route = {
        "floor_one": _FLOOR_ONE_ROUTE,
        "floor_two": _FLOOR_TWO_ROUTE,
        "floor_three": _FLOOR_THREE_ROUTE,
        "floor_four": _FLOOR_FOUR_ROUTE,
        "floor_five_approach": _FLOOR_FIVE_APPROACH_ROUTE,
        "floor_five_reunion": _FLOOR_FIVE_REUNION_ROUTE,
    }[route_id]
    route_node_ids = {
        "floor_one": _FLOOR_ONE_ROUTE_NODE_IDS,
        "floor_two": _FLOOR_TWO_ROUTE_NODE_IDS,
        "floor_three": _FLOOR_THREE_ROUTE_NODE_IDS,
        "floor_four": _FLOOR_FOUR_ROUTE_NODE_IDS,
        "floor_five_approach": _FLOOR_FIVE_APPROACH_ROUTE_NODE_IDS,
        "floor_five_reunion": _FLOOR_FIVE_REUNION_ROUTE_NODE_IDS,
    }[route_id]
    floor_label = {
        "floor_one": "Floor 1",
        "floor_two": "Floor 2",
        "floor_three": "Floor 3",
        "floor_four": "Floor 4",
        "floor_five_approach": "Floor 5 approach",
        "floor_five_reunion": "Floor 5 reunion",
    }[route_id]
    node_id = overworld["current_route_node_id"]
    if node_id not in route_node_ids:
        raise SaveStateValidationError(
            f"{floor_label} cursor does not belong to the active route"
        )
    for name in ("surface_route_begun", "dungeon_entrance_reached", "route_complete"):
        if not isinstance(overworld[name], bool):
            raise SaveStateValidationError(f"overworld.{name} must be a boolean")
    if (
        not overworld["surface_route_begun"]
        or not overworld["dungeon_entrance_reached"]
        or overworld["route_complete"]
    ):
        raise SaveStateValidationError(
            f"{floor_label} requires a completed Surface entrance and active route"
        )

    route_index = route_node_ids.index(node_id)
    node = get_route_node_spec(node_id)
    rests = overworld["resolved_rest_node_ids"]
    required_rests = [
        route_node.node_id
        for route_node in route.nodes[:route_index]
        if route_node.kind is RouteNodeKind.REST
    ]
    if not isinstance(rests, list) or rests != required_rests:
        raise SaveStateValidationError(
            f"{floor_label} resolved Rest IDs must match the authored route prefix"
        )
    phase = overworld["current_contextual_route_phase"]
    try:
        phase = ContextualRoutePhase(phase)
    except (TypeError, ValueError) as error:
        raise SaveStateValidationError(
            "overworld has an invalid contextual phase"
        ) from error
    if node.kind is RouteNodeKind.REST and phase is not ContextualRoutePhase.NONE:
        raise SaveStateValidationError("Rest nodes cannot offer combat phases")
    if node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS} and phase not in {
        ContextualRoutePhase.ENTER_ENCOUNTER,
        ContextualRoutePhase.RETRY,
    }:
        raise SaveStateValidationError("combat nodes require an encounter phase")
    if node.kind not in {
        RouteNodeKind.REST,
        RouteNodeKind.COMBAT,
        RouteNodeKind.BOSS,
    }:
        raise SaveStateValidationError(
            f"{floor_label} contains an unsupported route node"
        )

    surface_progress = {
        "current_route_node_id": _DUNGEON_ENTRANCE_NODE_ID,
        "surface_route_begun": True,
        "dungeon_entrance_reached": True,
        "route_complete": True,
        "resolved_rest_node_ids": list(_SURFACE_REST_NODE_IDS),
        "current_contextual_route_phase": ContextualRoutePhase.NONE.value,
    }
    _validate_legacy_overworld(surface_progress, world)
