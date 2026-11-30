from app.content.catalog import (
    get_enemy_spec,
    get_encounter_rewards,
    get_encounter_spec,
    get_route_node_spec,
)
from app.game.run_event_validation import run_event_key, validate_run_event_history


def _encounter_history(*, floor_id, node_id, encounter_id, run_id="b1_history"):
    encounter = get_encounter_spec(encounter_id)
    events = []
    aggregate = {}
    for position, archetype_id in enumerate(encounter.enemy_archetype_ids):
        drops = get_enemy_spec(archetype_id).item_drop_table_for_tier(3)
        entries = []
        items = {}
        for drop in drops:
            roll = 10000
            awarded = roll <= drop.chance_bps
            entry = {
                "item_id": drop.item_id,
                "quantity": drop.quantity,
                "chance_bps": drop.chance_bps,
                "roll": roll,
                "awarded": awarded,
            }
            if drop.source_id is not None:
                entry["source_id"] = drop.source_id
            entries.append(entry)
            if awarded:
                items[drop.item_id] = items.get(drop.item_id, 0) + drop.quantity
                aggregate[drop.item_id] = aggregate.get(drop.item_id, 0) + drop.quantity
        events.append(
            {
                "event_key": run_event_key(
                    run_id, node_id, "enemy_drop", position, floor_id=floor_id
                ),
                "run_id": run_id,
                "floor_id": floor_id,
                "node_id": node_id,
                "kind": "enemy_drop",
                "position": position,
                "result": {"entries": entries, "items": items},
            }
        )
    experience, gold = get_encounter_rewards(encounter_id)
    events.append(
        {
            "event_key": run_event_key(
                run_id, node_id, "encounter_rewards", floor_id=floor_id
            ),
            "run_id": run_id,
            "floor_id": floor_id,
            "node_id": node_id,
            "kind": "encounter_rewards",
            "position": None,
            "result": {
                "experience": experience,
                "gold": gold,
                "items": aggregate,
                "enemy_count": len(encounter.enemy_archetype_ids),
                "drop_event_keys": [event["event_key"] for event in events],
            },
        }
    )
    return events


def _encounter_for_node(node_id, *, legacy):
    node = get_route_node_spec(node_id)
    encounter_id = node.legacy_encounter_id if legacy else node.encounter_id
    return get_encounter_spec(encounter_id)


def test_historical_and_current_floor_four_drop_evidence_remain_valid():
    node_id = "floor_four_battle_01"

    for legacy in (True, False):
        encounter = _encounter_for_node(node_id, legacy=legacy)
        history = _encounter_history(
            floor_id="floor_four",
            node_id=node_id,
            encounter_id=encounter.encounter_id,
            run_id=f"floor4_{'legacy' if legacy else 'current'}",
        )
        assert validate_run_event_history(history, require_complete=True) == tuple(history)


def test_floor_four_rejects_drop_evidence_mixed_across_old_and_new_compositions():
    node_id = "floor_four_battle_01"
    current = _encounter_for_node(node_id, legacy=False)
    legacy = _encounter_for_node(node_id, legacy=True)
    history = _encounter_history(
        floor_id="floor_four",
        node_id=node_id,
        encounter_id=legacy.encounter_id,
        run_id="floor4_mixed",
    )
    # Position 0 is valid for the old composition; position 1 is replaced with
    # a drop table belonging to the new composition, creating no valid package.
    replacement = get_enemy_spec(current.enemy_archetype_ids[1]).item_drop_table_for_tier(3)
    entries = []
    items = {}
    for drop in replacement:
        roll = 10000
        awarded = roll <= drop.chance_bps
        entry = {
            "item_id": drop.item_id,
            "quantity": drop.quantity,
            "chance_bps": drop.chance_bps,
            "roll": roll,
            "awarded": awarded,
        }
        if drop.source_id is not None:
            entry["source_id"] = drop.source_id
        entries.append(entry)
        if awarded:
            items[drop.item_id] = items.get(drop.item_id, 0) + drop.quantity
    history[1]["result"] = {"entries": entries, "items": items}
    aggregate = {}
    for event in history[:2]:
        for item_id, quantity in event["result"]["items"].items():
            aggregate[item_id] = aggregate.get(item_id, 0) + quantity
    history[2]["result"]["items"] = aggregate

    try:
        validate_run_event_history(history, require_complete=True)
    except ValueError as error:
        assert "authored" in str(error) or "composition" in str(error)
    else:
        raise AssertionError("mixed historical/current drop evidence was accepted")


def test_floor_five_historical_and_current_routes_accept_only_their_compositions():
    for node_id in (
        "floor_five_battle_01",
        "floor_five_reunion_battle_01",
    ):
        for legacy in (True, False):
            encounter = _encounter_for_node(node_id, legacy=legacy)
            history = _encounter_history(
                floor_id="floor_five",
                node_id=node_id,
                encounter_id=encounter.encounter_id,
                run_id=f"floor5_{'legacy' if legacy else 'current'}",
            )
            if node_id == "floor_five_battle_01":
                for event in history:
                    if event["kind"] == "enemy_drop":
                        event["result"] = {"entries": [], "items": {}}
                history[-1]["result"]["items"] = {}
            validate_run_event_history(history, require_complete=True)
