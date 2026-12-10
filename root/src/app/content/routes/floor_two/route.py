"""Authored Floor Two route with B1 encounters."""

from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


ROUTE = RouteSpec(
    route_id='floor_two',
    nodes=(
        RouteNodeSpec('floor_two_battle_01', 'Cave Skitterer and Venomfang Spider', RouteNodeKind.COMBAT, 'b1_floor_two_battle_01', legacy_encounter_id='surface_goblin_pair'),
        RouteNodeSpec('floor_two_battle_02', 'Varkh Scout and Goblin Warrior', RouteNodeKind.COMBAT, 'b1_floor_two_battle_02', legacy_encounter_id='surface_warrior_solo'),
        RouteNodeSpec('floor_two_battle_03', 'Varkh Lancer and Varkh Scout', RouteNodeKind.COMBAT, 'b1_floor_two_battle_03', legacy_encounter_id='dungeon_goblin_trio'),
        RouteNodeSpec('floor_two_battle_04', 'Varkh Seer and Goblin', RouteNodeKind.COMBAT, 'b1_floor_two_battle_04', legacy_encounter_id='surface_shaman_solo'),
        RouteNodeSpec('floor_two_battle_05', 'Cave-In Ambush: Goblin Warrior and Stoneback Lurker', RouteNodeKind.COMBAT, 'b1_floor_two_battle_05', legacy_encounter_id='floor_two_cave_in'),
        RouteNodeSpec('floor_two_midway_rest', 'Midway Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_two_battle_06', 'Gloomfang Ravager and Varkh Lancer', RouteNodeKind.COMBAT, 'b1_floor_two_battle_06', legacy_encounter_id='surface_warrior_pair'),
        RouteNodeSpec('floor_two_battle_07', 'Varkh Scout, Varkh Seer, and Goblin Warrior', RouteNodeKind.COMBAT, 'b1_floor_two_battle_07', legacy_encounter_id='dungeon_goblin_trio'),
        RouteNodeSpec('floor_two_battle_08', 'Varkh Warwarden and Cave Skitterer', RouteNodeKind.COMBAT, 'b1_floor_two_battle_08', legacy_encounter_id='surface_elite_patrol'),
        RouteNodeSpec('floor_two_battle_09', 'Goblin Shaman, Varkh Lancer, and Varkh Seer', RouteNodeKind.COMBAT, 'b1_floor_two_battle_09', legacy_encounter_id='surface_shaman_pair'),
        RouteNodeSpec('floor_two_pre_boss_rest', 'Pre-Boss Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_two_battle_10', 'Varkh Overlord, Varkh Scout, and Varkh Lancer', RouteNodeKind.BOSS, 'b1_floor_two_battle_10', legacy_encounter_id='surface_goblin_lord'),
    ),
)


__all__ = ["ROUTE"]
