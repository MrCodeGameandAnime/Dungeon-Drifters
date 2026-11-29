"""Candidate-state route progress and encounter reward settlement."""

from dataclasses import dataclass

from app.content.catalog import (
    get_encounter_item_drop_tables,
    get_route_node_spec,
    get_route_successor_id,
)
from app.content.route_spec import RouteNodeKind
from app.game.overworld_state import ContextualRoutePhase
from app.game.run_events import RunEventService


@dataclass(frozen=True)
class RouteEncounterResolution:
    result: object
    next_node_id: str | None


class RouteSettlementWorkflow:
    """Own the durable domain transaction for a won route encounter."""

    @staticmethod
    def resolve_victory(
        game_state,
        *,
        node_id,
        encounter_id,
        experience,
        gold,
        tier,
        save_port,
        rng=None,
        advance_to_successor=True,
        enemy_drop_tables=None,
    ):
        node = get_route_node_spec(node_id)
        next_node_id = get_route_successor_id(node_id)
        candidate = game_state.clone()
        candidate.party_state._mark_encounter_progress()

        if advance_to_successor and node.kind is not RouteNodeKind.BOSS:
            if next_node_id is None:
                raise RuntimeError("a completed encounter must have an authored successor")
            next_node = get_route_node_spec(next_node_id)
            candidate.overworld_state.advance_to(
                next_node_id,
                contextual_phase=(
                    ContextualRoutePhase.ENTER_ENCOUNTER
                    if next_node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}
                    else ContextualRoutePhase.NONE
                ),
            )
        if not advance_to_successor:
            next_node_id = None

        if enemy_drop_tables is None:
            enemy_drop_tables = get_encounter_item_drop_tables(
                encounter_id,
                tier=tier,
            )
        if rng is None:
            from app import randomness

            rng = randomness
        result = RunEventService(save_port=save_port, rng=rng).resolve_encounter_rewards(
            candidate,
            node_id=node_id,
            experience=experience,
            gold=gold,
            enemy_drop_tables=enemy_drop_tables,
        )
        return RouteEncounterResolution(result, next_node_id)
