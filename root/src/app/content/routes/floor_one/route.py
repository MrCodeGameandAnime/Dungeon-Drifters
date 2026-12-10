"""Authored Floor One route with B1 encounters."""

from app.content.route_spec import RouteNodeKind, RouteNodeSpec, RouteSpec


ROUTE = RouteSpec(
    route_id='floor_one',
    nodes=(
        RouteNodeSpec('floor_one_battle_01', 'Goblin and Cave Skitterer', RouteNodeKind.COMBAT, 'b1_floor_one_battle_01', legacy_encounter_id='dungeon_goblin_quad'),
        RouteNodeSpec('floor_one_battle_02', 'Goblin Warrior and Goblin', RouteNodeKind.COMBAT, 'b1_floor_one_battle_02', legacy_encounter_id='dungeon_goblin_trio'),
        RouteNodeSpec('floor_one_battle_03', 'Venomfang Spider and Cave Skitterer', RouteNodeKind.COMBAT, 'b1_floor_one_battle_03', legacy_encounter_id='surface_goblin_pair'),
        RouteNodeSpec('floor_one_battle_04', 'Goblin Shaman and Goblin', RouteNodeKind.COMBAT, 'b1_floor_one_battle_04', legacy_encounter_id='surface_goblin_solo'),
        RouteNodeSpec('floor_one_battle_05', 'Stoneback Lurker, Goblin, and Cave Skitterer', RouteNodeKind.COMBAT, 'b1_floor_one_battle_05', legacy_encounter_id='dungeon_goblin_quad'),
        RouteNodeSpec('floor_one_midway_rest', 'Midway Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_one_battle_06', 'Goblin Warrior and Venomfang Spider', RouteNodeKind.COMBAT, 'b1_floor_one_battle_06', legacy_encounter_id='surface_goblin_pair'),
        RouteNodeSpec('floor_one_battle_07', 'Goblin Elite and Goblin', RouteNodeKind.COMBAT, 'b1_floor_one_battle_07', legacy_encounter_id='dungeon_goblin_trio'),
        RouteNodeSpec('floor_one_battle_08', 'Gloomfang Ravager and Cave Skitterer', RouteNodeKind.COMBAT, 'b1_floor_one_battle_08', legacy_encounter_id='dungeon_goblin_quad'),
        RouteNodeSpec('floor_one_battle_09', 'Goblin Warrior, Goblin Shaman, and Venomfang Spider', RouteNodeKind.COMBAT, 'b1_floor_one_battle_09', legacy_encounter_id='dungeon_goblin_trio'),
        RouteNodeSpec('floor_one_pre_boss_rest', 'Pre-Boss Rest', RouteNodeKind.REST),
        RouteNodeSpec('floor_one_battle_10', 'Burrowmaw and Cave Skitterer', RouteNodeKind.BOSS, 'b1_floor_one_battle_10', legacy_encounter_id='surface_goblin_lord'),
    ),
)


__all__ = ["ROUTE"]
