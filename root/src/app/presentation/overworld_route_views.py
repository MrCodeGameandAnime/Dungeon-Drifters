"""Renderer-neutral routeview view projections."""

from app.content.catalog import get_encounter_spec, get_enemy_spec, get_inspectable_route_node_spec, get_route_spec
from app.content.route_spec import RouteNodeKind
from app.presentation.overworld_models import MapEncounterInspectionView, MapNodeState, MapNodeView, MapView

from app.presentation.overworld_view_support import (
    _adjacent_run_counts,
)


class RouteViewBuilder:
    @staticmethod
    def _map_view(game_state):
        overworld = game_state.overworld_state
        current_id = overworld.current_route_node_id
        route = get_route_spec(overworld.active_route_id)
        route_nodes = route.nodes
        defeated_encounters = set(game_state.world_state.defeated_encounters)
        resolved_rest_nodes = set(
            overworld.resolved_rest_node_ids
        )
        dungeon_route_cursor = (
            tuple(node.node_id for node in route_nodes).index(current_id)
            if overworld.active_route_id in {
                "floor_one",
                "floor_two",
                "floor_three",
                "floor_four",
                "floor_five_approach",
                "floor_five_reunion",
            }
            else None
        )
        dungeon_route_node_indexes = (
            {node.node_id: index for index, node in enumerate(route_nodes)}
            if dungeon_route_cursor is not None
            else None
        )

        def is_completed(node):
            if node.kind in {RouteNodeKind.COMBAT, RouteNodeKind.BOSS}:
                return node.encounter_id in defeated_encounters
            if node.kind is RouteNodeKind.REST:
                return node.node_id in resolved_rest_nodes
            return False

        return MapView(
            nodes=tuple(
                MapNodeView(
                    display_label=node.display_label,
                    kind_label={
                        RouteNodeKind.COMBAT: "Encounter",
                        RouteNodeKind.REST: "Rest",
                        RouteNodeKind.BOSS: "Boss",
                        RouteNodeKind.DUNGEON_ENTRANCE: "Dungeon",
                    }[node.kind],
                    state=(
                        MapNodeState.CURRENT
                        if node.node_id == current_id
                        else (
                            MapNodeState.COMPLETED
                            if (
                                dungeon_route_node_indexes[node.node_id]
                                < dungeon_route_cursor
                                if dungeon_route_cursor is not None
                                else is_completed(node)
                            )
                            else MapNodeState.REMAINING
                        )
                    ),
                )
                for node in route_nodes
            )
        )

    @staticmethod
    def _map_encounter_inspection_view(game_state):
        inspection_node = get_inspectable_route_node_spec(
            game_state.overworld_state.current_route_node_id
        )
        if inspection_node is None:
            return None
        encounter = get_encounter_spec(inspection_node.encounter_id)

        composition = []
        for archetype_id, count in _adjacent_run_counts(
            encounter.enemy_archetype_ids
        ):
            enemy_spec = get_enemy_spec(archetype_id)
            composition.append(
                enemy_spec.name
                if count == 1
                else f"{count} {enemy_spec.name}s"
            )

        return MapEncounterInspectionView(
            encounter_label=inspection_node.display_label,
            composition=tuple(composition),
            boss=inspection_node.kind is RouteNodeKind.BOSS,
        )
