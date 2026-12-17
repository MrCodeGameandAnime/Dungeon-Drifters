"""Cross-domain consistency checks for persisted save state."""

from app.content.catalog import get_route_node_spec
from app.content.route_spec import RouteNodeKind
from app.game.overworld_state import ContextualRoutePhase
from app.game.party_state import DungeonPhase
from app.persistence.save_document_primitives import SaveStateValidationError
from app.persistence.save_document_schema import *
from app.persistence.save_document_validation import _validate_equipment_references
from app.persistence.save_reconstruction import _canonical_profile


def _validate_route_hub_economy_relationship(overworld, party):
    route_id = overworld["active_route_id"]
    active_outing = party["hub_economy"]["active_outing"]
    if route_id == "surface":
        if active_outing is not None:
            raise SaveStateValidationError(
                "an active outing cannot be saved on the Surface route"
            )
        return

    if active_outing is None or active_outing["floor_id"] != route_id:
        raise SaveStateValidationError(
            "the active outing must match the active dungeon route"
        )

    route_nodes = {
        "floor_one": _FLOOR_ONE_ROUTE_NODE_IDS,
        "floor_two": _FLOOR_TWO_ROUTE_NODE_IDS,
        "floor_three": _FLOOR_THREE_ROUTE_NODE_IDS,
        "floor_four": _FLOOR_FOUR_ROUTE_NODE_IDS,
        "floor_five_approach": _FLOOR_FIVE_APPROACH_ROUTE_NODE_IDS,
        "floor_five_reunion": _FLOOR_FIVE_REUNION_ROUTE_NODE_IDS,
    }[route_id]
    current_node_id = overworld["current_route_node_id"]
    if current_node_id not in route_nodes:
        raise SaveStateValidationError(
            "the active outing route cursor is invalid"
        )
    if not active_outing["has_encounter_progress"]:
        progressed = route_nodes.index(current_node_id) > 0 or any(
            event["kind"] == "encounter_rewards"
            for event in party.get("resolved_run_events", [])
        )
        if progressed:
            raise SaveStateValidationError(
                "outing progress is missing from the active outing ledger"
            )

def _validate_equipment_relationships(player, party, equipment_by_id):
    companions = party.get("companions")
    if not isinstance(companions, list):
        raise SaveStateValidationError("party.companions must be a list")
    members = [player] + companions
    referenced_ids = set()
    member_bonuses = []
    for member_index, member in enumerate(members):
        if not isinstance(member, dict):
            raise SaveStateValidationError("party contains an invalid Drifter")
        path = "player.equipment_refs" if member_index == 0 else (
            f"party.companions[{member_index - 1}].equipment_refs"
        )
        references = member.get("equipment_refs")
        _validate_equipment_references(references, path)
        bonuses = {}
        for slot, instance_id in references.items():
            if instance_id is None:
                continue
            instance = equipment_by_id.get(instance_id)
            if instance is None:
                raise SaveStateValidationError(
                    f"{path}.{slot} refers to an unowned equipment instance"
                )
            if instance_id in referenced_ids:
                raise SaveStateValidationError(
                    "equipment instance cannot be referenced more than once"
                )
            if instance.slot_id != slot:
                raise SaveStateValidationError(
                    f"{path}.{slot} references equipment for another slot"
                )
            referenced_ids.add(instance_id)
            for stat, value in instance.stat_bonuses.items():
                bonuses[stat] = bonuses.get(stat, 0) + value
        member_bonuses.append(bonuses)
    return tuple(member_bonuses)

def _validate_armor_reward_event_relationship(party, equipment_by_id):
    events = party.get("resolved_run_events")
    if not isinstance(events, list):
        return
    rewarded_instances = set()
    for event in events:
        if event.get("kind") != "armor_reward":
            continue
        snapshot = event["result"]["instance"]
        instance_id = snapshot["instance_id"]
        if instance_id in rewarded_instances:
            raise SaveStateValidationError(
                "armor reward events cannot award the same instance twice"
            )
        rewarded_instances.add(instance_id)
        instance = equipment_by_id.get(instance_id)
        if instance is None:
            raise SaveStateValidationError(
                "armor reward event instance is not owned by the party"
            )
        current_snapshot = instance.snapshot()
        expected_snapshot = dict(snapshot)
        # Reward evidence records acquisition-time security; Rest can later secure it.
        expected_snapshot["secured"] = current_snapshot["secured"]
        if current_snapshot != expected_snapshot:
            raise SaveStateValidationError(
                "armor reward event outcome disagrees with its owned instance"
            )

def _validate_m8_5_expedition_destination_clears(expedition, party):
    cleared = {
        "floor_one": party["floor_one_cleared"],
        "floor_two": party["floor_two_cleared"],
        "floor_three": party["floor_three_cleared"],
        "floor_four": party["floor_four_cleared"],
        "floor_five": party["floor_five_cleared"],
    }
    records = []
    assignment = expedition["active_assignment"]
    if assignment is not None:
        records.append(assignment)
    records.extend(expedition["reports"])
    for record in records:
        destination = record["destination_floor_id"]
        is_m8_5_evidence = (
            destination in {"floor_four", "floor_five"}
            or record["report_content_id"] is not None
        )
        if is_m8_5_evidence and not cleared[destination]:
            raise SaveStateValidationError(
                "expedition evidence references an uncleared expedition destination"
            )

def _validate_expedition_equipment_identity(expedition, owned_instance_ids):
    records = []
    assignment = expedition["active_assignment"]
    if assignment is not None and assignment["category"] == "equipment":
        records.append((assignment["frozen_outcome"], False))
    records.extend(
        (report["frozen_outcome"], report["claimed"])
        for report in expedition["reports"]
        if report["category"] == "equipment"
    )

    seen_ids = set()
    for outcome, claimed in records:
        instance_id = outcome["equipment_instance"]["instance_id"]
        if instance_id in seen_ids:
            raise SaveStateValidationError(
                "expedition equipment instance IDs must be unique"
            )
        seen_ids.add(instance_id)
        if not claimed and instance_id in owned_instance_ids:
            raise SaveStateValidationError(
                "unclaimed expedition equipment is already owned"
            )

def _validate_discovery_event_world_relationship(world, party):
    discovered = set(world["discovered_permanent_discovery_sources"])
    found = {
        event["result"]["source_id"]
        for event in party["resolved_run_events"]
        if event["kind"] == "discovery_search" and event["result"]["found"]
    }
    if not found.issubset(discovered):
        raise SaveStateValidationError(
            "successful discovery events must be recorded as discovered sources"
        )

def _validate_route_party_relationship(
    overworld,
    party,
    *,
    require_floor_three_state=False,
    require_floor_four_run_state=False,
    require_floor_five_approach_run_state=False,
    require_floor_five_reunion_run_state=False,
    allow_floor_one_expedition_launch=False,
    allow_floor_one_progress_checkpoint=False,
):
    route_id = overworld["active_route_id"]
    phase = DungeonPhase(party["phase"])
    if route_id == "surface":
        at_entrance = (
            overworld["current_route_node_id"] == _DUNGEON_ENTRANCE_NODE_ID
        )
        if at_entrance != (phase is not DungeonPhase.OUTSIDE):
            raise SaveStateValidationError(
                "dungeon entrance and party phase are inconsistent"
            )
        if phase is DungeonPhase.OUTING:
            raise SaveStateValidationError(
                "outing cannot be saved without a battle snapshot"
            )
        return

    if route_id == "floor_two":
        if (
            phase is not DungeonPhase.OUTING
            or not party["tutorial_complete"]
            or not party["companions"]
            or not party["floor_one_cleared"]
            or party["floor_two_run_id"] is None
        ):
            raise SaveStateValidationError(
                "Floor 2 requires an unlocked active outing with the recruited party"
            )
        return

    if route_id == "floor_three":
        if not require_floor_three_state:
            raise SaveStateValidationError(
                "legacy save cannot contain an active Floor 3 route"
            )
        if (
            phase is not DungeonPhase.OUTING
            or not party["tutorial_complete"]
            or len(party["companions"]) != 3
            or not party["floor_two_cleared"]
            or party["floor_three_run_id"] is None
        ):
            raise SaveStateValidationError(
                "Floor 3 requires an unlocked active outing with four recruited Drifters"
            )
        return

    if route_id == "floor_four":
        if not require_floor_four_run_state:
            raise SaveStateValidationError(
                "legacy save cannot contain an active Floor 4 route"
            )
        if (
            phase is not DungeonPhase.OUTING
            or not party["tutorial_complete"]
            or len(party["companions"]) != 3
            or not party["floor_three_cleared"]
            or party["floor_four_run_id"] is None
        ):
            raise SaveStateValidationError(
                "Floor 4 requires an unlocked active outing with four recruited Drifters"
            )
        return

    if route_id == "floor_five_approach":
        if not require_floor_five_approach_run_state:
            raise SaveStateValidationError(
                "legacy save cannot contain an active Floor V approach route"
            )
        if (
            phase is not DungeonPhase.OUTING
            or not party["tutorial_complete"]
            or len(party["companions"]) != 3
            or not party["floor_four_cleared"]
            or party["floor_five_approach_run_id"] is None
            or len(party["active_drifter_ids"]) != 2
        ):
            raise SaveStateValidationError(
                "Floor V approach requires an unlocked active two-Drifter outing"
            )
        return

    if route_id == "floor_five_reunion":
        if not require_floor_five_reunion_run_state:
            raise SaveStateValidationError(
                "legacy save cannot contain an active Floor V reunion route"
            )
        if (
            phase is not DungeonPhase.OUTING
            or not party["tutorial_complete"]
            or len(party["companions"]) != 3
            or not party["floor_four_cleared"]
            or party["floor_five_reunion_run_id"] is None
            or len(party["active_drifter_ids"]) != 2
        ):
            raise SaveStateValidationError(
                "Floor V reunion requires its unlocked active two-Drifter outing"
            )
        return

    if (
        phase is not DungeonPhase.OUTING
        or not party["tutorial_complete"]
        or not party["companions"]
    ):
        raise SaveStateValidationError(
            "Floor 1 requires an active outing with the recruited party"
        )
    current_node = get_route_node_spec(overworld["current_route_node_id"])
    if (
        allow_floor_one_expedition_launch
        and current_node.node_id == _FLOOR_ONE_ROUTE_NODE_IDS[0]
        and overworld["current_contextual_route_phase"]
        == ContextualRoutePhase.ENTER_ENCOUNTER.value
    ):
        return
    if allow_floor_one_progress_checkpoint:
        route_node_index = _FLOOR_ONE_ROUTE_NODE_IDS.index(current_node.node_id)
        previous_node = (
            get_route_node_spec(_FLOOR_ONE_ROUTE_NODE_IDS[route_node_index - 1])
            if route_node_index > 0
            else None
        )
        if (
            current_node.kind is RouteNodeKind.COMBAT
            and previous_node is not None
            and previous_node.kind is RouteNodeKind.COMBAT
            and overworld["current_contextual_route_phase"]
            == ContextualRoutePhase.ENTER_ENCOUNTER.value
        ):
            return
    if current_node.kind is not RouteNodeKind.REST:
        raise SaveStateValidationError(
            "only a Floor 1 Rest can be saved during an outing"
        )
    if current_node.node_id in overworld["resolved_rest_node_ids"]:
        raise SaveStateValidationError(
            "only an unresolved Floor 1 Rest can be saved"
        )

def _validate_expedition_relationships(expedition, player, party, overworld):
    assignment = expedition["active_assignment"]
    roster = [player]
    roster.extend(party["companions"])
    roster_ids = tuple(_canonical_profile(member).drifter_id for member in roster)
    roster_set = set(roster_ids)
    for report in expedition["reports"]:
        if any(
            drifter_id not in roster_set
            for drifter_id in report["expedition_drifter_ids"]
        ):
            raise SaveStateValidationError(
                "expedition report references an unrecruited Drifter"
            )
    if assignment is None:
        return
    if (
        len(roster_ids) != 4
        or not party["tutorial_complete"]
        or not party["floor_three_cleared"]
        or party["phase"] != DungeonPhase.OUTING.value
        or overworld["active_route_id"] != assignment["outing_floor_id"]
        or assignment["outing_floor_id"] == "floor_three"
    ):
        raise SaveStateValidationError(
            "active expedition must belong to a compatible four-Drifter outing"
        )
    active_ids = party["active_drifter_ids"]
    if len(active_ids) != 2 or any(
        drifter_id not in roster_set for drifter_id in active_ids
    ):
        raise SaveStateValidationError(
            "active expedition outing has an invalid active pair"
        )
    expected = [drifter_id for drifter_id in roster_ids if drifter_id not in active_ids]
    if assignment["expedition_drifter_ids"] != expected:
        raise SaveStateValidationError(
            "expedition Drifters must be the permanent-roster complement of the active pair"
        )
