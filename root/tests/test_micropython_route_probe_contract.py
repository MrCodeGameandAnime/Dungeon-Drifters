import ast
from runpy import run_path
from types import SimpleNamespace
from pathlib import Path

import pytest


PROBE_PATH = Path(__file__).parents[1] / "tools" / "micropython_probe.py"
HUB_PROBE_PATH = (
    Path(__file__).parents[1] / "tools" / "micropython_hub_probe.py"
)
FLOOR_TWO_PROBE_PATH = (
    Path(__file__).parents[1] / "tools" / "micropython_floor_two_probe.py"
)
FLOOR_THREE_PROBE_PATH = (
    Path(__file__).parents[1] / "tools" / "micropython_floor_three_probe.py"
)
M5_PROBE_PATH = Path(__file__).parents[1] / "tools" / "micropython_m5_probe.py"
M6_PROBE_PATH = Path(__file__).parents[1] / "tools" / "micropython_m6_probe.py"
M7_PROBE_PATH = Path(__file__).parents[1] / "tools" / "micropython_m7_probe.py"

SEALED_STAGE_PREFIX = (
    "SOURCE_PATH",
    "CATALOG_IMPORT",
    "DRIFTER_SPEC",
    "NEW_GAME",
    "FIRST_ENCOUNTER",
    "ENEMY_STATE",
    "BATTLE_CONSTRUCTION",
    "BATTLE_VIEW",
    "BATTLE_INPUT",
    "BATTLE_COMPLETE",
    "SESSION_IMPORT",
    "SESSION_CONSTRUCTION",
    "SESSION_VIEW",
    "SESSION_ENCOUNTER_ENTRY",
    "SESSION_ENCOUNTER_COMPLETE",
)

EXPECTED_ROUTE_NODES = (
    "surface_goblin_solo",
    "surface_goblin_pair",
    "surface_warrior_solo",
    "surface_rest_after_warrior_solo",
    "surface_warrior_pair",
    "surface_shaman_solo",
    "surface_shaman_pair",
    "surface_rest_after_shaman_pair",
    "surface_elite_patrol",
    "surface_rest_before_goblin_lord",
    "surface_goblin_lord",
    "surface_dungeon_entrance",
)


def _probe_source():
    return PROBE_PATH.read_text(encoding="utf-8")


def _probe_tree():
    return ast.parse(_probe_source(), filename=str(PROBE_PATH))


def _hub_probe_source():
    return HUB_PROBE_PATH.read_text(encoding="utf-8")


def _hub_probe_tree():
    return ast.parse(_hub_probe_source(), filename=str(HUB_PROBE_PATH))


def _floor_two_probe_source():
    return FLOOR_TWO_PROBE_PATH.read_text(encoding="utf-8")


def _floor_two_probe_tree():
    return ast.parse(_floor_two_probe_source(), filename=str(FLOOR_TWO_PROBE_PATH))


def _floor_three_probe_source():
    return FLOOR_THREE_PROBE_PATH.read_text(encoding="utf-8")


def _floor_three_probe_tree():
    return ast.parse(
        _floor_three_probe_source(), filename=str(FLOOR_THREE_PROBE_PATH)
    )


def _assigned_literal(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return ast.literal_eval(node.value)
    raise AssertionError(f"probe does not define {name}")


def _stage_calls(tree, function_name="_run_stage"):
    stages = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Name) or node.func.id != function_name:
            continue
        if not node.args or not isinstance(node.args[0], ast.Constant):
            continue
        stages.append(node.args[0].value)
    return stages


def test_probe_preserves_myp17_stage_prefix_before_route_qualification():
    stages = _stage_calls(_probe_tree())
    assert tuple(stages[: len(SEALED_STAGE_PREFIX)]) == SEALED_STAGE_PREFIX

    route_stage_index = stages.index("ROUTE_CONSTRUCTION")
    assert route_stage_index >= len(SEALED_STAGE_PREFIX)
    assert tuple(stages[route_stage_index : route_stage_index + 13]) == (
        "ROUTE_CONSTRUCTION",
        "ROUTE_INITIAL_VIEW",
        "SURFACE_ROUTE_COMPLETE",
        "ROUTE_FINAL_STATE",
        "ROUTE_EVIDENCE_RELEASE",
        "B2_3G_RUNTIME_COMBAT_CONFIGURATION",
        "M4_FLOOR_TWO_PROBE",
        "M4_FLOOR_THREE_PROBE",
        "M5_EQUIPMENT_PROBE",
        "M6_EXPEDITION_PROBE",
        "M65_PROFESSION_PROBE",
        "M7_MOMENTUM_PROBE",
        "ROUTE_SESSION_TEARDOWN",
    )

    assert stages.index("ROUTE_EVIDENCE_RELEASE") > stages.index(
        "ROUTE_FINAL_STATE"
    )
    assert stages.index("B2_3G_RUNTIME_COMBAT_CONFIGURATION") > stages.index(
        "ROUTE_EVIDENCE_RELEASE"
    )
    assert stages.index("ROUTE_SESSION_TEARDOWN") > stages.index("M6_EXPEDITION_PROBE")
    assert stages.index("ROUTE_SESSION_TEARDOWN") > stages.index("M65_PROFESSION_PROBE")


def test_m5_probe_helper_is_loaded_before_heap_fragmentation():
    tree = _probe_tree()
    preload = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_preload_m5_probe"
    )
    assert any(
        isinstance(node, ast.Import)
        and any(alias.name == "micropython_m5_probe" for alias in node.names)
        for node in ast.walk(preload)
    )

    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    preload_index = next(
        index
        for index, node in enumerate(main.body)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "_preload_m5_probe"
    )
    source_path_index = next(
        index
        for index, node in enumerate(main.body)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "_run_stage"
        and node.value.args
        and isinstance(node.value.args[0], ast.Constant)
        and node.value.args[0].value == "SOURCE_PATH"
    )
    assert preload_index < source_path_index

    runner = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_run_m5_probe"
    )
    assert not any(
        isinstance(node, ast.Import)
        and any(alias.name == "micropython_m5_probe" for alias in node.names)
        for node in ast.walk(runner)
    )


def test_floor_three_probe_covers_tier_two_recruitment_full_boss_and_teardown():
    source = _floor_three_probe_source()
    tree = _floor_three_probe_tree()
    stages = _assigned_literal(tree, "_M4B_STAGE_NAMES")
    assert stages == (
        "M4B_TIER_TWO_CONTENT",
        "M4B_D3_RECRUITMENT",
        "M4B_D4_RECRUITMENT",
        "M4B_FLOOR_THREE_START",
        "M4B_FLOOR_THREE_BATTLE_01",
        "M4B_FLOOR_THREE_BATTLE_02",
        "M4B_FLOOR_THREE_BATTLE_03",
        "M4B_FLOOR_THREE_BATTLE_04",
        "M4B_FLOOR_THREE_BATTLE_05",
        "M4B_MIDWAY_REST",
        "M4B_FLOOR_THREE_BATTLE_06",
        "M4B_FLOOR_THREE_BATTLE_07",
        "M4B_FLOOR_THREE_BATTLE_08",
        "M4B_FLOOR_THREE_BATTLE_09",
        "M4B_PRE_BOSS_REST",
        "M4B_FLOOR_THREE_BATTLE_10_BOSS",
        "M4B_FLOOR_THREE_FINAL_STATE",
        "M4B_PROBE_TEARDOWN",
    )

    for required in (
        'get_route_spec("floor_three")',
        'if 2 not in enemy.supported_tiers',
        '"grade_iii_metal"',
        '"grade_iii_fiber"',
        '"grade_iii_timber"',
        '"grade_iii_cores"',
        'ChooseCompanion(drifter_id, event.event_id)',
        '_recruit_drifter(state, "zhaivra")',
        '_recruit_drifter(state, "joruun")',
        'OverworldAction.START_FLOOR_THREE',
        'len(battle_view.party_members) != expected_party_size',
        'expected_party_size = 4 if battle_number == 10 else 2',
        'floor_three_boss_pending_event_counts',
        'party.floor_three_cleared',
        'gc.collect()',
    ):
        assert required in source

    main_source = _probe_source()
    assert '_run_stage("M4_FLOOR_THREE_PROBE", _run_floor_three_probe)' in main_source
    assert 'import micropython_floor_three_probe' in main_source

    runtime = Path(__file__).parents[1] / "tools" / "runtime_qualification_matrix.py"
    runtime_tree = ast.parse(runtime.read_text(encoding="utf-8"))
    expected_stages = _assigned_literal(runtime_tree, "EXPECTED_STAGES")
    floor_three_start = expected_stages.index("M4_FLOOR_TWO_PROBE") + 1
    assert tuple(
        expected_stages[floor_three_start : floor_three_start + len(stages) + 1]
    ) == (*stages, "M4_FLOOR_THREE_PROBE")


def test_m5_probe_covers_generated_equipment_upgrade_modifier_and_snapshot():
    source = M5_PROBE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(M5_PROBE_PATH))
    stages = _assigned_literal(tree, "_M5_STAGE_NAMES")
    assert stages == (
        "M5_ARMOR_GENERATION",
        "M5_ARMOR_UPGRADE",
        "M5_MODIFIER_REPLACEMENT",
        "M5_EQUIPMENT_RECONSTRUCTION",
        "M5_STATIC_ACCESSORY_BOUNDARY",
        "M5_PROBE_TEARDOWN",
    )
    for required in (
        "ArmorGenerationService",
        "ArmorProgressionService",
        "AlchemistService",
        "EquipmentInstance.from_snapshot",
        "game.clone()",
        "preview.displaced_modifiers",
        "AlchemistStatus.NOT_ARMOR",
        "get_equipment_template(\"iron_ring\")",
    ):
        assert required in source


def test_m6_probe_covers_energy_timer_settlement_claim_and_snapshot():
    source = M6_PROBE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(M6_PROBE_PATH))
    stages = _assigned_literal(tree, "_M6_STAGE_NAMES")
    assert stages == (
        "M6_ENERGY_CLOCK_AND_OVERFLOW",
        "M6_FLOOR_THREE_LAUNCH_REJECTION",
        "M6_PASSIVE_TRAINING_LIFECYCLE",
        "M6_SNAPSHOT_RECONSTRUCTION",
        "M6_PROBE_TEARDOWN",
    )
    for required in (
        "ExpeditionState.from_snapshot",
        "EXPEDITION_REGENERATION_SECONDS",
        "spend_energy",
        "ExpeditionService",
        "FLOOR_THREE_BLOCKED",
        "EXPEDITION_DURATION_SECONDS",
        "settle_outing",
        "claim_report",
        "game.clone()",
        "expedition_state.reports",
    ):
        assert required in source

    probe_source = _probe_source()
    assert 'import micropython_m6_probe' in probe_source
    assert '_run_stage("M6_EXPEDITION_PROBE", _run_m6_probe)' in probe_source

    runtime = Path(__file__).parents[1] / "tools" / "runtime_qualification_matrix.py"
    runtime_tree = ast.parse(runtime.read_text(encoding="utf-8"))
    expected_stages = _assigned_literal(runtime_tree, "EXPECTED_STAGES")
    start = expected_stages.index("M5_EQUIPMENT_PROBE") + 1
    assert tuple(expected_stages[start : start + len(stages) + 1]) == (
        *stages,
        "M6_EXPEDITION_PROBE",
    )


def test_m7_probe_covers_shared_momentum_directions_projection_and_reset():
    source = M7_PROBE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(M7_PROBE_PATH))
    assert _assigned_literal(tree, "_M7_STAGE_NAMES") == (
        "M7_SHARED_MOMENTUM",
    )
    for required in (
        "CombatState",
        "momentum.shift(3)",
        "momentum.shift(-8)",
        "critical_bonus_percent_points",
        "outgoing_damage_bonus_percent",
        "incoming_mitigation_percent",
        "momentum.reset()",
    ):
        assert required in source

    probe_source = _probe_source()
    assert "import micropython_m7_probe" in probe_source
    assert '_run_stage("M7_MOMENTUM_PROBE", _run_m7_probe)' in probe_source

    runtime = Path(__file__).parents[1] / "tools" / "runtime_qualification_matrix.py"
    runtime_tree = ast.parse(runtime.read_text(encoding="utf-8"))
    expected_stages = _assigned_literal(runtime_tree, "EXPECTED_STAGES")
    start = expected_stages.index("M65_PROFESSION_PROBE")
    assert expected_stages[start : start + 4] == (
        "M65_PROFESSION_PROBE",
        "M7_SHARED_MOMENTUM",
        "M7_MOMENTUM_PROBE",
        "ROUTE_SESSION_TEARDOWN",
    )


def test_probe_route_contract_contains_the_authored_surface_route():
    tree = _probe_tree()
    assert _assigned_literal(tree, "_ROUTE_NODE_IDS") == EXPECTED_ROUTE_NODES
    assert len(_assigned_literal(tree, "_EXPECTED_ENCOUNTERS")) == 8
    assert len(_assigned_literal(tree, "_EXPECTED_RESTS")) == 3
    assert len(_assigned_literal(tree, "_EXPECTED_COMPOSITIONS")) == 8
    assert _assigned_literal(tree, "_EXPECTED_ENEMY_COUNT") == 14
    assert _assigned_literal(tree, "_EXPECTED_FINAL_NODE") == (
        "surface_dungeon_entrance"
    )
    assert _assigned_literal(tree, "_EXPECTED_PROGRESS") == (9, 68, 24, 0)


def test_probe_runs_the_full_hub_tutorial_after_surface_route():
    hub_stages = _stage_calls(_hub_probe_tree(), "run_stage")
    assert tuple(hub_stages[:8]) == (
        "M1_INITIAL_ROSTER",
        "HUB_RECRUITMENT",
        "HUB_READY",
        "HUB_TUTORIAL_BATTLE",
        "HUB_EXTRACTION",
        "HUB_RETURN",
        "HUB_FINAL_STATE",
        "M1_ACTIVE_PAIR_ROUNDTRIP",
    )

    source = _probe_source()
    route_final = source.index('_run_stage("ROUTE_FINAL_STATE"')
    hub_run = source.index("_run_hub_tutorial()", route_final)
    evidence_release = source.index('_run_stage("ROUTE_EVIDENCE_RELEASE"')
    assert route_final < evidence_release < hub_run
    live_state_assert = source.index("_assert_route_live_state()", hub_run)
    assert hub_run < live_state_assert


def test_m1_probe_covers_roster_identity_pair_selection_and_round_trip():
    source = _hub_probe_source()
    for required in (
        '("branoc",)',
        '"Drifter was recruited before its authored event"',
        '"branoc", "azhvielle"',
        '"zhaivra", "azhvielle"',
        "ChooseActivePair",
        "game.clone()",
        "clone.snapshot() != snapshot",
        "clone.member_for_drifter_id(",
        '"M1_ACTIVE_PAIR_ROUNDTRIP"',
        '"M1_INITIAL_ROSTER"',
    ):
        assert required in source


def test_probe_continues_through_all_floor_one_battles_and_both_rests():
    stages = tuple(_stage_calls(_hub_probe_tree(), "run_stage"))
    expected_floor_one = (
        "FLOOR_ONE_WARNING",
        "FLOOR_ONE_SET_OUT",
        "FLOOR_ONE_BATTLE_01",
        "FLOOR_ONE_BATTLE_02",
        "FLOOR_ONE_BATTLE_03",
        "FLOOR_ONE_BATTLE_04",
        "FLOOR_ONE_BATTLE_05",
        "FLOOR_ONE_MIDWAY_REST",
        "FLOOR_ONE_BATTLE_06",
        "FLOOR_ONE_BATTLE_07",
        "FLOOR_ONE_BATTLE_08",
        "FLOOR_ONE_BATTLE_09",
        "FLOOR_ONE_PRE_BOSS_REST",
        "FLOOR_ONE_BATTLE_10",
        "FLOOR_ONE_FINAL_STATE",
        "WEAPON_PROGRESSION_DISMANTLE",
        "WEAPON_PROGRESSION_CRAFT",
        "WEAPON_PROGRESSION_IMPROVE",
        "WEAPON_PROGRESSION_SAVE_ROUNDTRIP",
        "WEAPON_PROGRESSION_FINAL_STATE",
        "M2_PREP_ALCHEMY",
        "M2_HEALING_POTION",
        "M2_SMOKE_RETRY",
        "M2_TALISMAN_RETURN",
    )
    floor_one_start = stages.index("FLOOR_ONE_WARNING")
    assert stages[
        floor_one_start : floor_one_start + len(expected_floor_one)
    ] == expected_floor_one

    runtime = Path(__file__).parents[1] / "tools" / "runtime_qualification_matrix.py"
    runtime_tree = ast.parse(runtime.read_text(encoding="utf-8"))
    expected_stages = _assigned_literal(runtime_tree, "EXPECTED_STAGES")
    floor_one_start = expected_stages.index("FLOOR_ONE_WARNING")
    assert tuple(
        expected_stages[floor_one_start : floor_one_start + len(expected_floor_one)]
    ) == expected_floor_one

    m3_stages = (
        "M3_ADVANCEMENT_PURCHASE",
        "M3_ADVANCEMENT_ROUNDTRIP",
        "M3_ADVANCEMENT_MOVE_EFFECT",
        "M3_ADVANCEMENT_FINAL_STATE",
    )
    talisman_index = stages.index("M2_TALISMAN_RETURN")
    assert stages[talisman_index + 1 : talisman_index + 1 + len(m3_stages)] == m3_stages
    assert expected_stages[expected_stages.index("M2_TALISMAN_RETURN") + 1 :][:4] == m3_stages

    source = _hub_probe_source()
    for required in (
        'get_route_spec("floor_one")',
        'OverworldAction.START_FLOOR_ONE',
        'OverworldAction.SET_OUT',
        'OverworldAction.SKIP_REST',
        'OverworldAction.REST',
        'OverworldAction.ENTER_ENCOUNTER',
        'party.floor_one_cleared',
        'party.shared_gold',
        'member.health.maximum',
        'member.mana_resource.maximum',
        'WeaponProgressionService(game, rng=ProbeRng())',
        'service.dismantle(',
        'state["weapon_progression_service"].craft_component(',
        'state["weapon_progression_service"].improve_slot(',
        'component crafting did not install the crafted part',
        'crafted component was added to shared inventory',
        'target_drifter_id="branoc"',
        'item_id="goblin_scrap"',
        'snapshot = game.snapshot()',
        'restored = game.clone()',
        'restored.snapshot() != snapshot',
        'HubEconomyService(game)',
        'ChooseHealingTarget',
        'ActionIntent.ESCAPE',
        'RETURN_WITH_TALISMAN',
        'del state["route_enemy_factory"].enemies[:]',
    ):
        assert required in source


def test_m3_probe_purchases_roundtrips_and_uses_an_authored_move():
    source = _hub_probe_source()
    for required in (
        '"azhvielle_p01"',
        '"azhvielle_a01"',
        "ChooseAdvancementPurchase",
        "ChooseAdvancementEquip",
        "game.snapshot()",
        "game.clone()",
        'option.name == "Witchlight Bolt"',
        "enemy.health.current >= enemy_hp_before",
        '"M3_ADVANCEMENT_PURCHASE"',
        '"M3_ADVANCEMENT_ROUNDTRIP"',
        '"M3_ADVANCEMENT_MOVE_EFFECT"',
    ):
        assert required in source


def test_m4_probe_covers_tier_one_floor_two_events_recruitment_and_roundtrip():
    source = _floor_two_probe_source()
    tree = _floor_two_probe_tree()
    stages = _assigned_literal(tree, "_M4_STAGE_NAMES")
    assert stages == (
        "M4_TIER_ONE_CONTENT",
        "M4_FLOOR_TWO_START",
        "M4_FLOOR_TWO_BATTLE_01",
        "M4_FLOOR_TWO_BATTLE_02",
        "M4_FLOOR_TWO_BATTLE_03",
        "M4_FLOOR_TWO_BATTLE_04",
        "M4_FLOOR_TWO_BATTLE_05",
        "M4_MIDWAY_REST",
        "M4_FLOOR_TWO_BATTLE_06",
        "M4_FLOOR_TWO_BATTLE_07",
        "M4_FLOOR_TWO_BATTLE_08",
        "M4_FLOOR_TWO_BATTLE_09",
        "M4_DISCOVERY_SEARCH_ROUNDTRIP",
        "M4_BOSS_HELPER_SELECTION",
        "M4_FLOOR_TWO_BATTLE_10_BOSS",
        "M4_FLOOR_TWO_FINAL_STATE",
        "M4_PROBE_TEARDOWN",
    )

    for required in (
        'get_route_spec("floor_two")',
        'tier=1',
        'OverworldAction.START_FLOOR_TWO',
        'state["floor_two_battle_view"] = view',
        'state["m4_first_tier_start"] = tier_start',
        'battle_view = state.pop("floor_two_battle_view")',
        'ChooseFloorTwoBossHelper("zhaivra")',
        "OverworldAction.CHOOSE_FLOOR_TWO_HELPER",
        '"midway Rest offered permanent recruitment"',
        'OverworldAction.SEARCH_SITE',
        'OverworldAction.SKIP_REST',
        'ChooseDiscoverySearcher("branoc")',
        'ChooseDiscoveryTarget("azhvielle")',
        'OverworldAction.CONFIRM',
        'RunEventService',
        '"encounter_rewards"',
        'game.clone()',
        'restored.snapshot() != snapshot',
        'floor_two_cleared',
        'gc.collect()',
    ):
        assert required in source

    runtime = Path(__file__).parents[1] / "tools" / "runtime_qualification_matrix.py"
    runtime_tree = ast.parse(runtime.read_text(encoding="utf-8"))
    expected_stages = _assigned_literal(runtime_tree, "EXPECTED_STAGES")
    start = expected_stages.index("M3_ADVANCEMENT_FINAL_STATE") + 1
    assert tuple(expected_stages[start : start + len(stages) + 1]) == (
        *stages,
        "M4_FLOOR_TWO_PROBE",
    )


@pytest.mark.parametrize(
    "retained_evidence",
    ("compositions", "enemies", "initial_view", "completion_count"),
)
def test_hub_probe_rejects_retained_surface_route_evidence(retained_evidence):
    recruit_companion = run_path(str(HUB_PROBE_PATH))[
        "_recruit_companion"
    ]
    state = {
        "route_battle_factory": SimpleNamespace(
            battle_compositions=[],
            completed_count=0,
        ),
        "route_enemy_factory": SimpleNamespace(enemies=[]),
    }
    if retained_evidence == "compositions":
        state["route_battle_factory"].battle_compositions.append(("goblin",))
    elif retained_evidence == "enemies":
        state["route_enemy_factory"].enemies.append(object())
    elif retained_evidence == "initial_view":
        state["route_initial_view"] = object()
    else:
        state["route_battle_factory"].completed_count = 8

    with pytest.raises(AssertionError, match="route evidence.*retained"):
        recruit_companion(state)


def test_probe_records_battle_summaries_without_retaining_completed_battles():
    source = _probe_source()
    factory = source[
        source.index("class _RouteBattleFactory:") : source.index(
            "class _RouteEnemyFactory:"
        )
    ]

    assert "self.battle_compositions = []" in factory
    assert "self.completed_count = 0" in factory
    assert "self.battles.append(battle)" not in factory
    assert "party=()" in factory
    assert "party=party" in factory
    assert "cave_in_power=None" in factory
    assert "cave_in_power=cave_in_power" in factory


def test_floor_two_probe_reads_readonly_bonus_mapping_portably():
    from app.readonly_mapping import _ReadonlyMapping

    probe = run_path(str(FLOOR_TWO_PROBE_PATH))
    member = SimpleNamespace(
        permanent_discovery_bonuses=_ReadonlyMapping({"max_hp": 5})
    )

    assert probe["_has_bonus_at_least"](member, "max_hp", 5)
    assert not probe["_has_bonus_at_least"](member, "max_mana", 5)


def test_probe_releases_route_evidence_only_after_final_state():
    source = _probe_source()

    assert source.index("def _assert_route_final_state") < source.index(
        "def _release_route_evidence"
    )
    assert source.index("def _release_route_evidence") < source.index(
        '"ROUTE_EVIDENCE_RELEASE"'
    )


def test_memory_error_dumps_heap_map_before_logging_or_collection():
    tree = _probe_tree()
    runner = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_run_stage"
    )
    error_handler = next(
        handler
        for node in ast.walk(runner)
        if isinstance(node, ast.Try)
        for handler in node.handlers
    )
    first_statement = error_handler.body[0]

    assert isinstance(first_statement, ast.Expr)
    assert isinstance(first_statement.value, ast.Call)
    assert isinstance(first_statement.value.func, ast.Name)
    assert first_statement.value.func.id == "_emit_heap_map_on_memory_error"
    assert isinstance(first_statement.value.args[0], ast.Name)
    assert first_statement.value.args[0].id == "error"

    helper = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_emit_heap_map_on_memory_error"
    )
    heap_map_call = next(
        node
        for node in ast.walk(helper)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "mem_info"
    )
    assert ast.literal_eval(heap_map_call.args[0]) == 1


def test_hub_probe_boundary_dumps_heap_map_for_pre_stage_memory_error():
    tree = _probe_tree()
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    boundary = next(
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Try)
        and any(
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Call)
            and isinstance(statement.value.func, ast.Name)
            and statement.value.func.id == "_run_hub_tutorial"
            for statement in node.body
        )
    )
    handler = next(
        handler
        for handler in boundary.handlers
        if isinstance(handler.type, ast.Name)
        and handler.type.id == "MemoryError"
    )
    first_statement = handler.body[0]
    assert isinstance(first_statement, ast.Expr)
    assert isinstance(first_statement.value, ast.Call)
    assert isinstance(first_statement.value.func, ast.Name)
    assert first_statement.value.func.id == "_emit_heap_map_on_memory_error"


def test_completed_first_battle_evidence_is_released_before_session_import():
    source = _probe_source()
    main_body = source[source.index("def main():") : source.rindex("main()")]
    helper_start = source.index("def _release_first_battle_evidence():")
    helper_end = source.index("\ndef _import_overworld_session():", helper_start)
    helper = source[helper_start:helper_end]
    session_constructor_start = source.index("def _construct_headless_session():")
    session_constructor_end = source.index(
        "\ndef _obtain_session_view():", session_constructor_start
    )
    session_constructor = source[session_constructor_start:session_constructor_end]
    session_completion_start = source.index(
        "def _complete_first_session_encounter():"
    )
    session_completion_end = source.index(
        "\ndef _construct_route_qualification():", session_completion_start
    )
    session_completion = source[session_completion_start:session_completion_end]

    assert main_body.index('"BATTLE_COMPLETE"') < main_body.index(
        "_release_first_battle_evidence()"
    ) < main_body.index('"SESSION_IMPORT"')
    assert 'STATE["battle_factory_type"] = STATE["battle"].__class__' in helper
    assert 'del STATE["battle_view"]' in helper
    assert 'del STATE["enemies"]' in helper
    assert 'del STATE["battle"]' in helper
    assert 'del STATE["game"]' in helper
    assert "gc.collect()" in helper
    assert 'STATE["battle_factory_type"]' in session_constructor
    assert 'from app.game.new_game import create_new_game' in session_constructor
    assert 'game = create_new_game("branoc")' in session_constructor
    assert 'STATE["session_game"] = game' in session_constructor
    assert 'STATE["battle"]' not in session_constructor
    assert 'STATE["session_game"].world_state.defeated_encounters' in (
        session_completion
    )


def test_probe_excludes_host_persistence_and_test_dependencies():
    source = _probe_source() + _hub_probe_source() + _floor_three_probe_source()
    tree = ast.parse(source)
    imported_modules = {
        alias.name.split(".", 1)[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_from = {
        node.module.split(".", 1)[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }

    assert imported_modules.isdisjoint(
        {"pytest", "tempfile", "pathlib", "shutil"}
    )
    assert imported_from.isdisjoint(
        {"pytest", "tempfile", "pathlib", "shutil"}
    )
    assert "SaveCoordinator" not in source
    assert "build_default_save_port" not in source
    assert "os.walk" not in source
    assert "os.listdir" not in source
    assert "os.scandir" not in source
    assert "glob(" not in source
    assert "open(" not in source
    assert "Path(" not in source
