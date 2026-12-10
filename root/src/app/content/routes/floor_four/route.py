"""Authored Floor Four route with B1 encounters."""

from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


ROUTE = RouteSpec(
    route_id='floor_four',
    nodes=(
        RouteNodeSpec('floor_four_battle_01', 'Reliquary Servitor and Reliquary Sentinel', RouteNodeKind.COMBAT, 'b1_floor_four_battle_01', legacy_encounter_id='m8_floor_four_encounter_01'),
        RouteNodeSpec('floor_four_battle_02', 'Brine Oracle and Drowned Stalker', RouteNodeKind.COMBAT, 'b1_floor_four_battle_02', legacy_encounter_id='m8_floor_four_encounter_02'),
        RouteNodeSpec('floor_four_battle_03', 'Reliquary Bulwark and Reliquary Servitor', RouteNodeKind.COMBAT, 'b1_floor_four_battle_03', legacy_encounter_id='m8_floor_four_encounter_03'),
        RouteNodeSpec('floor_four_battle_04', 'Reliquary Scribe and Reliquary Sentinel', RouteNodeKind.COMBAT, 'b1_floor_four_battle_04', legacy_encounter_id='m8_floor_four_encounter_04'),
        RouteNodeSpec('floor_four_battle_05', 'Ashbound Hound and Drowned Stalker', RouteNodeKind.COMBAT, 'b1_floor_four_battle_05', legacy_encounter_id='m8_floor_four_encounter_05'),
        RouteNodeSpec('floor_four_rest_midpoint', 'Midpoint Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_four_battle_06', 'Reliquary Sentinel and Brine Oracle', RouteNodeKind.COMBAT, 'b1_floor_four_battle_06', legacy_encounter_id='m8_floor_four_encounter_06'),
        RouteNodeSpec('floor_four_battle_07', 'Graveguard, Drowned Stalker, and Reliquary Servitor', RouteNodeKind.COMBAT, 'b1_floor_four_battle_07', legacy_encounter_id='m8_floor_four_encounter_07'),
        RouteNodeSpec('floor_four_battle_08', 'Reliquary Sentinel, Ashbound Hound, and Reliquary Scribe', RouteNodeKind.COMBAT, 'b1_floor_four_battle_08', legacy_encounter_id='m8_floor_four_encounter_08'),
        RouteNodeSpec('floor_four_battle_09', 'Brine Oracle, Reliquary Scribe, and Cinder Wretch', RouteNodeKind.COMBAT, 'b1_floor_four_battle_09', legacy_encounter_id='m8_floor_four_encounter_09'),
        RouteNodeSpec('floor_four_rest_pre_boss', 'Pre-Boss Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_four_battle_10', 'Tidebound Curator and Reliquary Sentinel', RouteNodeKind.BOSS, 'b1_floor_four_battle_10', legacy_encounter_id='m8_tidebound_curator_boss'),
    ),
)


__all__ = ["ROUTE"]
