"""Authored Floor Three route with B1 encounters."""

from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


ROUTE = RouteSpec(
    route_id='floor_three',
    nodes=(
        RouteNodeSpec('floor_three_battle_01', 'Hollow Skeleton and Varkh Scout', RouteNodeKind.COMBAT, 'b1_floor_three_battle_01', legacy_encounter_id='surface_goblin_pair'),
        RouteNodeSpec('floor_three_battle_02', 'Graveguard and Hollow Skeleton', RouteNodeKind.COMBAT, 'b1_floor_three_battle_02', legacy_encounter_id='surface_warrior_solo'),
        RouteNodeSpec('floor_three_battle_03', 'Crypt Wraith and Hollow Skeleton', RouteNodeKind.COMBAT, 'b1_floor_three_battle_03', legacy_encounter_id='dungeon_goblin_trio'),
        RouteNodeSpec('floor_three_battle_04', 'Varkh Lancer and Varkh Seer', RouteNodeKind.COMBAT, 'b1_floor_three_battle_04', legacy_encounter_id='surface_shaman_solo'),
        RouteNodeSpec('floor_three_battle_05', 'Grave Revenant and Hollow Skeleton', RouteNodeKind.COMBAT, 'b1_floor_three_battle_05', legacy_encounter_id='surface_elite_patrol'),
        RouteNodeSpec('floor_three_midway_rest', 'Midway Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_three_battle_06', 'Varkh Warwarden and Graveguard', RouteNodeKind.COMBAT, 'b1_floor_three_battle_06', legacy_encounter_id='surface_warrior_pair'),
        RouteNodeSpec('floor_three_battle_07', 'Goblin Shaman, Goblin Elite, and Hollow Skeleton', RouteNodeKind.COMBAT, 'b1_floor_three_battle_07', legacy_encounter_id='dungeon_goblin_quad'),
        RouteNodeSpec('floor_three_battle_08', 'Grave Revenant and Crypt Wraith', RouteNodeKind.COMBAT, 'b1_floor_three_battle_08', legacy_encounter_id='surface_elite_patrol'),
        RouteNodeSpec('floor_three_battle_09', 'Graveguard, Crypt Wraith, and Hollow Skeleton', RouteNodeKind.COMBAT, 'b1_floor_three_battle_09', legacy_encounter_id='surface_shaman_pair'),
        RouteNodeSpec('floor_three_pre_boss_rest', 'Pre-Boss Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_three_battle_10', 'Ossuary Sovereign, Graveguard, and Grave Revenant', RouteNodeKind.BOSS, 'b1_floor_three_battle_10', legacy_encounter_id='surface_goblin_lord'),
    ),
)


__all__ = ["ROUTE"]
