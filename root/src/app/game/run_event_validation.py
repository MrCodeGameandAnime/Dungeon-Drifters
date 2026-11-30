"""Validation for persisted run-event evidence."""

from app.content.permanent_discovery_spec import is_valid_permanent_discovery_source_id
from app.game.value_validation import nonnegative_int, positive_int
from app.items.equipment import EquipmentInstance
from app.snapshot import to_plain_value


def valid_run_id(value):
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 80
        and (value[0].islower() or value[0].isdigit())
        and all(character.islower() or character.isdigit() or character in "-_" for character in value)
    )


def _run_event(value):
    if not isinstance(value, dict):
        raise TypeError("run event must be a mapping")
    expected = {
        "event_key",
        "run_id",
        "floor_id",
        "node_id",
        "kind",
        "position",
        "result",
    }
    if set(value) != expected:
        raise ValueError("run event has an invalid shape")
    if not valid_run_id(value["run_id"]):
        raise ValueError("run event ID is invalid")
    if value["floor_id"] not in {
        "floor_two",
        "floor_three",
        "floor_four",
        "floor_five",
    }:
        raise ValueError("run event floor is invalid")
    if not _valid_event_part(value["node_id"]):
        raise ValueError("run event node_id is invalid")
    if value["kind"] not in {
        "enemy_drop",
        "encounter_rewards",
        "discovery_search",
        "armor_reward",
        "fixed_item_reward",
        "boss_helper_selection",
    }:
        raise ValueError("run event kind is invalid")
    position = value["position"]
    if position is not None and (
        isinstance(position, bool) or not isinstance(position, int) or position < 0
    ):
        raise ValueError("run event position is invalid")
    if not isinstance(value["result"], dict):
        raise TypeError("run event result must be a mapping")
    expected_position = value["kind"] == "enemy_drop"
    if expected_position != (position is not None):
        raise ValueError("run event position does not match its kind")
    event_key = run_event_key(
        value["run_id"],
        value["node_id"],
        value["kind"],
        position,
        floor_id=value["floor_id"],
    )
    if value["event_key"] != event_key:
        raise ValueError("run event key is inconsistent with its identity")
    _validate_run_event_result(value["kind"], value["result"], value)
    return to_plain_value(value, "party.run_event")


def _validate_run_event_result(kind, result, event):
    if kind == "enemy_drop":
        if set(result) != {"entries", "items"}:
            raise ValueError("enemy-drop event result has an invalid shape")
        if not isinstance(result["entries"], list):
            raise TypeError("enemy-drop entries must be a list")
        item_totals = {}
        for entry in result["entries"]:
            if not isinstance(entry, dict) or set(entry) not in (
                {"item_id", "quantity", "chance_bps", "roll", "awarded"},
                {
                    "item_id", "quantity", "chance_bps", "roll", "awarded",
                    "source_id",
                },
            ):
                raise ValueError("enemy-drop entry has an invalid shape")
            if not _valid_event_part(entry["item_id"]):
                raise ValueError("enemy-drop item ID is invalid")
            if "source_id" in entry and not _valid_event_part(entry["source_id"]):
                raise ValueError("enemy-drop source ID is invalid")
            positive_int("enemy-drop quantity", entry["quantity"])
            chance = nonnegative_int("enemy-drop chance", entry["chance_bps"])
            roll = nonnegative_int("enemy-drop roll", entry["roll"])
            if chance > 10000 or not 1 <= roll <= 10000:
                raise ValueError("enemy-drop chance or roll is outside its range")
            if not isinstance(entry["awarded"], bool):
                raise TypeError("enemy-drop awarded must be a boolean")
            awarded = roll <= chance
            if entry["awarded"] is not awarded:
                raise ValueError("enemy-drop result disagrees with its roll")
            if awarded:
                item_totals[entry["item_id"]] = (
                    item_totals.get(entry["item_id"], 0) + entry["quantity"]
                )
        if _event_item_stacks(result["items"]) != item_totals:
            raise ValueError("enemy-drop item totals disagree with entry outcomes")
        return

    if kind == "armor_reward":
        if set(result) != {"template_id", "floor", "source_id", "instance"}:
            raise ValueError("armor reward result has an invalid shape")
        if not _valid_event_part(result["template_id"]):
            raise ValueError("armor reward template ID is invalid")
        expected_floor = {"floor_two": 2, "floor_four": 4}.get(
            event["floor_id"]
        )
        if type(result["floor"]) is not int or result["floor"] != expected_floor:
            raise ValueError("armor reward floor is invalid")
        if not _valid_event_part(result["source_id"]):
            raise ValueError("armor reward source ID is invalid")
        try:
            instance = EquipmentInstance.from_snapshot(result["instance"])
        except (TypeError, ValueError, KeyError) as error:
            raise ValueError("armor reward instance is invalid") from error
        if (
            instance.definition_id != result["template_id"]
            or instance.source_id != result["source_id"]
            or instance.secured
            or instance.category != "armor"
        ):
            raise ValueError("armor reward instance disagrees with its authored outcome")
        if event["floor_id"] == "floor_four":
            from app.content.catalog import get_armor_reward_source

            try:
                source = get_armor_reward_source(result["source_id"])
            except ValueError as error:
                raise ValueError("Floor 4 armor source is unknown") from error
            if (
                source.floor_id != event["floor_id"]
                or source.node_id != event["node_id"]
                or source.floor != result["floor"]
                or source.template_id != result["template_id"]
            ):
                raise ValueError("Floor 4 armor reward disagrees with its authored source")
        return

    if kind == "fixed_item_reward":
        if set(result) != {"source_id", "item_id", "quantity"}:
            raise ValueError("fixed item reward result has an invalid shape")
        from app.content.catalog import get_fixed_item_reward_source

        try:
            source = get_fixed_item_reward_source(result["source_id"])
        except ValueError as error:
            raise ValueError("fixed item reward source is unknown") from error
        if (
            source.floor_id != event["floor_id"]
            or source.node_id != event["node_id"]
            or source.item_id != result["item_id"]
            or source.quantity != result["quantity"]
        ):
            raise ValueError("fixed item reward disagrees with its authored source")
        if not _valid_event_part(result["item_id"]):
            raise ValueError("fixed item reward item ID is invalid")
        positive_int("fixed item reward quantity", result["quantity"])
        return

    if kind == "boss_helper_selection":
        if event["floor_id"] != "floor_two" or set(result) != {"drifter_id"}:
            raise ValueError("boss-helper result has an invalid shape")
        if result["drifter_id"] not in {"zhaivra", "joruun"}:
            raise ValueError("boss-helper Drifter ID is invalid")
        return

    if kind == "encounter_rewards":
        expected_result_keys = {
            "experience", "gold", "items", "enemy_count", "drop_event_keys"
        }
        if set(result) not in (expected_result_keys, expected_result_keys | {"reward_source_ids"}):
            raise ValueError("encounter reward result has an invalid shape")
        nonnegative_int("encounter experience", result["experience"])
        nonnegative_int("encounter gold", result["gold"])
        positive_int("encounter enemy count", result["enemy_count"])
        items = _event_item_stacks(result["items"])
        keys = result["drop_event_keys"]
        if not isinstance(keys, list) or len(keys) != result["enemy_count"]:
            raise ValueError("encounter reward event keys do not match enemy count")
        expected_keys = [
            run_event_key(
                event["run_id"],
                event["node_id"],
                "enemy_drop",
                index,
                floor_id=event["floor_id"],
            )
            for index in range(result["enemy_count"])
        ]
        if keys != expected_keys:
            raise ValueError("encounter reward event keys are invalid")
        if any(not _valid_event_part(item_id) for item_id in items):
            raise ValueError("encounter reward item ID is invalid")
        if "reward_source_ids" in result:
            reward_source_ids = result["reward_source_ids"]
            if (
                not isinstance(reward_source_ids, list)
                or any(not _valid_event_part(source_id) for source_id in reward_source_ids)
                or len(reward_source_ids) != len(set(reward_source_ids))
            ):
                raise ValueError("encounter reward source IDs are invalid")
            from app.content.catalog import (
                get_armor_reward_sources_for_event,
                get_fixed_item_reward_sources_for_event,
            )

            expected_source_ids = tuple(
                source.source_id
                for source in get_armor_reward_sources_for_event(
                    event["floor_id"], event["node_id"]
                )
                + get_fixed_item_reward_sources_for_event(
                    event["floor_id"], event["node_id"]
                )
            )
            if tuple(reward_source_ids) != expected_source_ids:
                raise ValueError("encounter rewards disagree with authored reward sources")
        return

    if set(result) != {
        "source_id",
        "searcher_drifter_id",
        "effective_chance_bps",
        "roll",
        "found",
    }:
        raise ValueError("discovery search result has an invalid shape")
    if not is_valid_permanent_discovery_source_id(result["source_id"]):
        raise ValueError("discovery source ID is invalid")
    if not _valid_event_part(result["searcher_drifter_id"]):
        raise ValueError("discovery searcher ID is invalid")
    chance = nonnegative_int("discovery chance", result["effective_chance_bps"])
    roll = nonnegative_int("discovery roll", result["roll"])
    if chance > 10000 or not 1 <= roll <= 10000:
        raise ValueError("discovery chance or roll is outside its range")
    if not isinstance(result["found"], bool):
        raise TypeError("discovery found must be a boolean")
    if result["found"] is not (roll <= chance):
        raise ValueError("discovery outcome disagrees with its roll")


def _event_item_stacks(items):
    if not isinstance(items, dict):
        raise TypeError("event item totals must be a mapping")
    normalized = {}
    for item_id, quantity in items.items():
        if not isinstance(item_id, str) or not item_id:
            raise ValueError("event item ID must be a non-empty string")
        normalized[item_id] = positive_int("event item quantity", quantity)
    return normalized


def _valid_event_part(value):
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 80
        and "a" <= value[0] <= "z"
        and all("a" <= char <= "z" or "0" <= char <= "9" or char == "_" for char in value)
    )


def run_event_key(run_id, node_id, kind, position=None, *, floor_id="floor_two"):
    key = f"{floor_id}:{run_id}:{node_id}:{kind}"
    if position is not None:
        key += f":{position}"
    return key


def validate_run_event(value):
    return _run_event(value)


def _encounters_for_route_node(node, get_encounter_spec):
    encounter_ids = (node.encounter_id, node.legacy_encounter_id)
    return tuple(
        get_encounter_spec(encounter_id)
        for encounter_id in encounter_ids
        if encounter_id is not None
    )


def _matches_tier_three_drop_table(event, archetype_id, get_enemy_spec):
    expected = tuple(
        (drop.item_id, drop.quantity, drop.chance_bps, drop.source_id)
        for drop in get_enemy_spec(archetype_id).item_drop_table_for_tier(3)
    )
    actual = tuple(
        (
            entry["item_id"],
            entry["quantity"],
            entry["chance_bps"],
            entry.get("source_id"),
        )
        for entry in event["result"]["entries"]
    )
    return actual == expected


def _matches_authored_encounter_evidence(
    encounter, result, drop_events, get_enemy_spec
):
    if len(encounter.enemy_archetype_ids) != result["enemy_count"]:
        return False
    return all(
        drop["position"] == position
        and _matches_tier_three_drop_table(drop, archetype_id, get_enemy_spec)
        for position, (archetype_id, drop) in enumerate(
            zip(encounter.enemy_archetype_ids, drop_events)
        )
    )


def validate_run_event_history(
    events,
    *,
    active_drifter_ids=None,
    active_run_id=None,
    active_floor_id=None,
    active_route_id=None,
    require_active_run_scope=False,
    require_complete=True,
    allow_m8_4_discovery_sources=True,
    allow_m8_8_reunion=True,
):
    if not isinstance(events, (tuple, list)):
        raise TypeError("resolved run events must be a sequence")
    normalized = tuple(_run_event(event) for event in events)
    by_key = {event["event_key"]: event for event in normalized}
    if len(by_key) != len(normalized):
        raise ValueError("resolved run event keys must be unique")
    if require_active_run_scope and normalized:
        if active_run_id is None or active_floor_id is None:
            raise ValueError("resolved run events require an active run and floor")
        for event in normalized:
            if event["run_id"] != active_run_id:
                raise ValueError("run event does not belong to the active run")
            if event["floor_id"] != active_floor_id:
                raise ValueError("run event does not belong to the active floor")

    from app.content.catalog import (
        get_armor_reward_sources_for_event,
        get_enemy_spec,
        get_encounter_spec,
        get_fixed_item_reward_sources_for_event,
        get_known_permanent_discovery_source,
        get_permanent_discovery_search_floor_id,
        get_permanent_discovery_search_node_id,
        get_route_node_spec,
        get_route_spec,
        is_known_route_node_id,
    )
    from app.content.route_spec import RouteNodeKind

    for event in normalized:
        node_id = event["node_id"]
        if not is_known_route_node_id(event["floor_id"], node_id):
            raise ValueError("run event references an unknown floor route node")
        if (
            event["floor_id"] == "floor_five"
            and node_id == "floor_five_reunion_battle_01"
            and not allow_m8_8_reunion
        ):
            raise ValueError("legacy run history cannot contain M8.8 reunion evidence")
        if event["floor_id"] == "floor_five" and event["run_id"] == active_run_id:
            if active_route_id not in {
                "floor_five_approach",
                "floor_five_reunion",
            }:
                raise ValueError("active Floor V run has no authored route identity")
            route_node_ids = tuple(
                route_node.node_id
                for route_node in get_route_spec(active_route_id).nodes
            )
            if node_id not in route_node_ids:
                raise ValueError("Floor V run event belongs to the other route")
        node = get_route_node_spec(node_id)
        route_encounters = _encounters_for_route_node(node, get_encounter_spec)
        if event["kind"] == "enemy_drop" and event["floor_id"] == "floor_four":
            if node.encounter_id is None:
                raise ValueError("Floor 4 drop evidence requires an encounter node")
            position = event["position"]
            if not any(
                position < len(encounter.enemy_archetype_ids)
                and _matches_tier_three_drop_table(
                    event,
                    encounter.enemy_archetype_ids[position],
                    get_enemy_spec,
                )
                for encounter in route_encounters
            ):
                raise ValueError("Floor 4 drop evidence disagrees with authored content")
        elif event["kind"] == "enemy_drop" and event["floor_id"] == "floor_five":
            if node.encounter_id is None:
                raise ValueError("Floor 5 drop evidence requires an encounter node")
            if node_id == "floor_five_reunion_battle_01":
                position = event["position"]
                if not any(
                    position < len(encounter.enemy_archetype_ids)
                    and _matches_tier_three_drop_table(
                        event,
                        encounter.enemy_archetype_ids[position],
                        get_enemy_spec,
                    )
                    for encounter in route_encounters
                ):
                    raise ValueError(
                        "Floor 5 reunion drop evidence disagrees with authored content"
                    )
            elif event["result"]["entries"] or event["result"]["items"]:
                raise ValueError("Floor 5 approach has no authored item drops")
        elif event["kind"] == "enemy_drop" and any(
            "source_id" in entry for entry in event["result"]["entries"]
        ):
            raise ValueError("authored Grade-IV drop evidence is restricted to Floor 4")
        if event["kind"] in {
            "enemy_drop",
            "encounter_rewards",
            "armor_reward",
            "fixed_item_reward",
        }:
            if (
                node.kind not in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}
                or node.encounter_id is None
            ):
                raise ValueError("combat event references a non-encounter route node")
            if event["floor_id"] == "floor_five" and event["kind"] == "encounter_rewards":
                encounter_counts = tuple(
                    len(encounter.enemy_archetype_ids)
                    for encounter in route_encounters
                )
                if (
                    event["result"]["enemy_count"] not in encounter_counts
                    or (
                        node_id != "floor_five_reunion_battle_01"
                        and event["result"]["items"]
                    )
                ):
                    raise ValueError(
                        "Floor 5 reward evidence disagrees with authored encounter"
                    )
        elif event["kind"] == "discovery_search":
            result = event["result"]
            try:
                source = get_known_permanent_discovery_source(result["source_id"])
            except ValueError as error:
                raise ValueError("discovery event references an unknown source") from error
            source_floor_id = get_permanent_discovery_search_floor_id(
                result["source_id"]
            )
            if (
                not allow_m8_4_discovery_sources
                and source_floor_id in {"floor_four", "floor_five"}
            ):
                raise ValueError(
                    "legacy run history cannot contain M8.4 discovery evidence"
                )
            if (
                get_permanent_discovery_search_node_id(result["source_id"]) != node_id
                or source_floor_id != event["floor_id"]
            ):
                raise ValueError("discovery source does not belong to this route node")
            if (
                event["run_id"] == active_run_id
                and (active_floor_id is None or event["floor_id"] == active_floor_id)
                and active_drifter_ids is not None
                and result["searcher_drifter_id"] not in active_drifter_ids
            ):
                raise ValueError("discovery searcher is not in the active party")
        elif event["kind"] == "boss_helper_selection":
            if (
                event["floor_id"] != "floor_two"
                or node_id != "floor_two_pre_boss_rest"
            ):
                raise ValueError("boss-helper selection is outside its route checkpoint")
            helper_id = event["result"]["drifter_id"]
            if (
                event["run_id"] == active_run_id
                and (active_floor_id is None or event["floor_id"] == active_floor_id)
                and active_drifter_ids is not None
                and helper_id in active_drifter_ids
            ):
                raise ValueError("boss helper duplicates an active Drifter")

    referenced_drop_keys = set()
    for event in normalized:
        if event["kind"] == "fixed_item_reward":
            encounter_event = by_key.get(
                run_event_key(
                    event["run_id"],
                    event["node_id"],
                    "encounter_rewards",
                    floor_id=event["floor_id"],
                )
            )
            if encounter_event is None:
                raise ValueError("fixed item reward is not tied to encounter victory")
            source_ids = encounter_event["result"].get("reward_source_ids", ())
            if event["result"]["source_id"] not in source_ids:
                raise ValueError("fixed item reward is absent from encounter evidence")
            continue
        if event["kind"] == "armor_reward" and event["floor_id"] == "floor_four":
            encounter_event = by_key.get(
                run_event_key(
                    event["run_id"],
                    event["node_id"],
                    "encounter_rewards",
                    floor_id=event["floor_id"],
                )
            )
            if encounter_event is None or event["result"]["source_id"] not in (
                encounter_event["result"].get("reward_source_ids", ())
            ):
                raise ValueError("Floor 4 armor is not tied to encounter victory")
        if event["kind"] != "encounter_rewards":
            continue
        node = get_route_node_spec(event["node_id"])
        route_encounters = _encounters_for_route_node(node, get_encounter_spec)
        result = event["result"]
        if "reward_source_ids" in result and require_complete:
            for source_id in result["reward_source_ids"]:
                armor_source_ids = tuple(
                    source.source_id
                    for source in get_armor_reward_sources_for_event(
                        event["floor_id"], event["node_id"]
                    )
                )
                source_kind = (
                    "armor_reward"
                    if source_id in armor_source_ids
                    else "fixed_item_reward"
                )
                reward_event = by_key.get(
                    run_event_key(
                        event["run_id"],
                        event["node_id"],
                        source_kind,
                        floor_id=event["floor_id"],
                    )
                )
                if (
                    reward_event is None
                    or reward_event["result"]["source_id"] != source_id
                ):
                    raise ValueError("encounter reward source evidence is missing")
        drop_events = [by_key.get(key) for key in result["drop_event_keys"]]
        if any(drop is None for drop in drop_events):
            raise ValueError("encounter reward evidence is missing an enemy drop")
        aggregate = {}
        for drop in drop_events:
            if (
                drop["kind"] != "enemy_drop"
                or drop["run_id"] != event["run_id"]
                or drop["node_id"] != event["node_id"]
            ):
                raise ValueError("encounter reward references unrelated drop evidence")
            referenced_drop_keys.add(drop["event_key"])
            for item_id, quantity in drop["result"]["items"].items():
                aggregate[item_id] = aggregate.get(item_id, 0) + quantity
        if aggregate != result["items"]:
            raise ValueError("encounter rewards disagree with enemy drop evidence")
        if event["floor_id"] == "floor_four" and not any(
            _matches_authored_encounter_evidence(
                encounter, result, drop_events, get_enemy_spec
            )
            for encounter in route_encounters
        ):
            raise ValueError(
                "Floor 4 reward evidence disagrees with authored composition"
            )
        if (
            event["floor_id"] == "floor_five"
            and event["node_id"] == "floor_five_reunion_battle_01"
            and not any(
                _matches_authored_encounter_evidence(
                    encounter, result, drop_events, get_enemy_spec
                )
                for encounter in route_encounters
            )
        ):
            raise ValueError("Floor 5 reunion evidence disagrees with authored composition")

    actual_drop_keys = {
        event["event_key"] for event in normalized if event["kind"] == "enemy_drop"
    }
    if require_complete and actual_drop_keys != referenced_drop_keys:
        raise ValueError("enemy drop evidence must belong to a resolved encounter")
    return normalized


__all__ = [
    "nonnegative_int",
    "run_event_key",
    "valid_run_id",
    "validate_run_event",
    "validate_run_event_history",
]
