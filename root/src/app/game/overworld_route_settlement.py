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
from app.game.route_run_policy import FLOOR_ONE_RUN, route_run_policy_for


@dataclass(frozen=True)
class RouteEncounterResolution:
    result: object
    next_node_id: str | None


class RouteSettlementWorkflow:
    """Own route reward transactions and candidate settlement preparation."""

    @staticmethod
    def prepare_rest_fallback_candidate(game_state, *, extraction):
        """Build the existing Surface fallback for a Rest transition."""
        if not isinstance(extraction, bool):
            raise TypeError("extraction must be a boolean")
        route_id = game_state.overworld_state.active_route_id
        policy = route_run_policy_for(route_id)
        if policy is None or (extraction and not policy.supports_extraction):
            return None

        has_active_assignment = (
            game_state.expedition_state.active_assignment is not None
        )
        candidate = game_state.clone()
        party_state = candidate.party_state
        party_members = candidate.active_party_members
        secured_base_xp = 0
        if extraction:
            if not party_state.begin_route_extraction(policy, partial=True):
                return None
            secured_base_xp = party_state.outing_rewards.experience
            complete = (
                party_state.complete_extraction(party_members)
                if policy is FLOOR_ONE_RUN
                else party_state.complete_route_extraction(
                    policy,
                    party_members,
                )
            )
            if not complete:
                return None
        elif not party_state.fail_route_run(
            policy,
            party_members,
            recruited_members=candidate.recruited_members,
        ):
            return None

        _restore_members(candidate.recruited_members)
        candidate.refresh_equipment_projection()
        candidate.overworld_state.return_to_surface_entrance()
        return candidate, secured_base_xp, (), has_active_assignment

    @staticmethod
    def prepare_hub_return_candidate(game_state):
        """Build the candidate for tutorial or authored-route extraction return."""
        route_id = game_state.overworld_state.active_route_id
        if route_id == "floor_five_reunion":
            return None

        candidate = game_state.clone()
        party_state = candidate.party_state
        secured_items = tuple(sorted(party_state.outing_rewards.items.items()))
        secured_base_xp = party_state.outing_rewards.experience
        dungeon_routes = {
            "floor_one",
            "floor_two",
            "floor_three",
            "floor_four",
            "floor_five_approach",
        }
        if route_id in dungeon_routes:
            policy = route_run_policy_for(route_id)
            if policy is None:
                return None
            complete = (
                party_state.complete_extraction(candidate.active_party_members)
                if policy is FLOOR_ONE_RUN
                else party_state.complete_route_extraction(
                    policy,
                    candidate.active_party_members,
                )
            )
        else:
            complete = party_state.complete_extraction(
                candidate.active_party_members
            )
        if not complete:
            return None

        _restore_members(candidate.recruited_members)
        candidate.refresh_equipment_projection()
        if route_id in dungeon_routes:
            candidate.overworld_state.return_to_surface_entrance()
        return candidate, secured_base_xp, secured_items, False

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


def _restore_members(members):
    for member in members:
        member.health.heal(member.health.maximum)
        member.mana_resource.restore(member.mana_resource.maximum)
