"""Authored Floor Five Reunion route with B1 encounters."""

from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


ROUTE = RouteSpec(
    route_id='floor_five_reunion',
    nodes=(
        RouteNodeSpec('floor_five_reunion_battle_01', 'Ashen Regent, Brine Oracle, and Ashbound Hound', RouteNodeKind.BOSS, 'b1_floor_five_reunion_battle_01', legacy_encounter_id='m8_ashen_regent_boss'),
    ),
)


__all__ = ["ROUTE"]
