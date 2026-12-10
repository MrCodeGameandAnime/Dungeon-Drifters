"""Authored Floor Five Approach route with B1 encounters."""

from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


ROUTE = RouteSpec(
    route_id='floor_five_approach',
    nodes=(
        RouteNodeSpec('floor_five_battle_01', 'Ashbound Hound and Drowned Stalker', RouteNodeKind.COMBAT, 'b1_floor_five_approach_battle_01', legacy_encounter_id='m8_floor_five_encounter_01'),
        RouteNodeSpec('floor_five_battle_02', 'Brine Oracle and Cinder Wretch', RouteNodeKind.COMBAT, 'b1_floor_five_approach_battle_02', legacy_encounter_id='m8_floor_five_encounter_02'),
        RouteNodeSpec('floor_five_battle_03', 'Reliquary Bulwark and Reliquary Sentinel', RouteNodeKind.COMBAT, 'b1_floor_five_approach_battle_03', legacy_encounter_id='m8_floor_five_encounter_03'),
        RouteNodeSpec('floor_five_rest_midpoint', 'Midpoint Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_five_battle_04', 'Ashbound Hound and Cinder Wretch', RouteNodeKind.COMBAT, 'b1_floor_five_approach_battle_04', legacy_encounter_id='m8_floor_five_encounter_04'),
        RouteNodeSpec('floor_five_battle_05', 'Reliquary Sentinel, Brine Oracle, and Drowned Stalker', RouteNodeKind.COMBAT, 'b1_floor_five_approach_battle_05', legacy_encounter_id='m8_floor_five_encounter_05'),
        RouteNodeSpec('floor_five_battle_06', 'Brine Oracle, Ashbound Hound, and Reliquary Scribe', RouteNodeKind.COMBAT, 'b1_floor_five_approach_battle_06', legacy_encounter_id='m8_floor_five_encounter_06'),
    ),
)


__all__ = ["ROUTE"]
