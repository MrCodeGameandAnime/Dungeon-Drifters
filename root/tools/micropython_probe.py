"""Progressive raw MicroPython probe for the Dungeon Drifters runtime."""

import gc
import sys


STATE = {}
_M5_PROBE_MODULE = None


_ROUTE_NODE_IDS = (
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
_EXPECTED_ENCOUNTERS = (
    "surface_goblin_solo",
    "surface_goblin_pair",
    "surface_warrior_solo",
    "surface_warrior_pair",
    "surface_shaman_solo",
    "surface_shaman_pair",
    "surface_elite_patrol",
    "surface_goblin_lord",
)
_EXPECTED_RESTS = (
    "surface_rest_after_warrior_solo",
    "surface_rest_after_shaman_pair",
    "surface_rest_before_goblin_lord",
)
_EXPECTED_COMPOSITIONS = (
    ("goblin",),
    ("goblin", "goblin"),
    ("goblin_warrior",),
    ("goblin_warrior", "goblin_warrior"),
    ("goblin_shaman",),
    ("goblin_shaman", "goblin_shaman"),
    ("goblin_elite", "goblin"),
    ("goblin_lord", "goblin", "goblin_warrior"),
)
_EXPECTED_ENEMY_COUNT = 14
_EXPECTED_FINAL_NODE = "surface_dungeon_entrance"
_EXPECTED_PROGRESS = (9, 68, 24, 0)


def _emit_memory(label):
    try:
        gc.collect()
        free = gc.mem_free()
        allocated = gc.mem_alloc()
    except (AttributeError, TypeError):
        print("MYP|MEMORY|UNAVAILABLE")
        return
    print("MYP|MEMORY|%s|FREE|%s|ALLOC|%s" % (label, free, allocated))


def _emit_heap_map_on_memory_error(error):
    if not isinstance(error, MemoryError):
        return
    try:
        import micropython

        micropython.mem_info(1)
    except Exception:
        pass


def _run_stage(name, operation):
    print("MYP|%s|BEGIN" % name)
    _emit_memory("%s|BEFORE" % name)
    try:
        operation()
    except Exception as error:
        _emit_heap_map_on_memory_error(error)
        print(
            "MYP|%s|FAIL|%s|%s"
            % (name, type(error).__name__, str(error))
        )
        _emit_memory("%s|FAIL" % name)
        raise
    _emit_memory("%s|AFTER" % name)
    print("MYP|%s|PASS" % name)


def _version_text():
    implementation = getattr(sys, "implementation", None)
    version = getattr(implementation, "version", None)
    if isinstance(version, tuple):
        return ".".join(str(part) for part in version[:3])
    return str(version)


def _boot():
    implementation = getattr(sys, "implementation", None)
    print("MYP|IMPLEMENTATION|%s" % getattr(implementation, "name", "unknown"))
    print("MYP|VERSION|%s" % _version_text())
    print("MYP|PLATFORM|%s" % getattr(sys, "platform", "unknown"))


def _configure_source_path():
    source_path = sys.argv[1]
    sys.path.append(source_path)
    STATE["source_path"] = source_path


def _import_catalog():
    import app.content.catalog

    STATE["catalog"] = app.content.catalog


def _resolve_branoc():
    spec = STATE["catalog"].get_drifter_spec("branoc")
    if spec.drifter_id != "branoc":
        raise AssertionError("catalog resolved the wrong Drifter")
    STATE["drifter_spec"] = spec


def _create_game():
    from app.game.new_game import create_new_game

    STATE["game"] = create_new_game("branoc")


def _resolve_first_encounter():
    encounter = STATE["catalog"].get_encounter_spec("surface_goblin_solo")
    if encounter.enemy_archetype_ids != ("goblin",):
        raise AssertionError("unexpected first encounter composition")
    STATE["encounter"] = encounter


def _construct_enemies():
    STATE["enemies"] = tuple(
        STATE["catalog"].create_enemy_state(archetype_id, tier=0)
        for archetype_id in STATE["encounter"].enemy_archetype_ids
    )


class _DeterministicRng:
    def randint(self, start, _end):
        return start

    def choice(self, options):
        return tuple(options)[0]


class _RouteDeterministicResolver:
    def resolve_move(
        self,
        actor,
        target,
        move_name,
        *,
        combat_state=None,
        character_run_state=None,
    ):
        del actor, combat_state, character_run_state
        damage = 0
        if hasattr(target, "archetype_id") and target.is_alive():
            damage = target.health.current
            target.health.take_damage(damage)
        from app.combat.result import MoveResult

        return MoveResult(
            accepted=True,
            hit=True,
            move_name=move_name,
            resource_spent=0,
            damage=damage,
            healing=0,
            statuses_applied=(),
            reason=None,
        )


class _RouteBattleFactory:
    def __init__(self):
        self.battle_compositions = []
        self.battle_configurations = []
        self.completed_count = 0
        self.floor_two_boss_pending_event_counts = None
        self.floor_three_boss_pending_event_counts = None
        self.saved_game_state = None
        self.capture_saved_game_state = False

    def __call__(
        self,
        player_state,
        enemies,
        *,
        ui,
        encounter_label,
        party=(),
        party_state=None,
        smoke_escape_allowed=False,
        cave_in_power=None,
        enemy_damage_retained_percent=100,
        momentum_enabled=True,
    ):
        from app.combat.battle import Battle

        self.battle_compositions.append(
            tuple(enemy.archetype_id for enemy in enemies)
        )
        battle = Battle(
            player_state,
            enemies,
            ui=ui,
            resolver=_RouteDeterministicResolver(),
            rng=_DeterministicRng(),
            encounter_label=encounter_label,
            party=party,
            party_state=party_state,
            smoke_escape_allowed=smoke_escape_allowed,
            cave_in_power=cave_in_power,
            enemy_damage_retained_percent=enemy_damage_retained_percent,
            momentum_enabled=momentum_enabled,
        )
        self.battle_configurations.append(
            (
                battle.combat_state.enemy_damage_retained_percent,
                battle.combat_state.momentum.enabled,
            )
        )
        return battle

    def mark_completed(self):
        self.completed_count += 1

    def inspect(self):
        from app.persistence.save_port_contract import SaveLoadStatus

        self.status = SaveLoadStatus.MISSING
        return self

    def save(self, game_state):
        from app.persistence.save_port_contract import SaveLoadStatus

        if game_state.floor_two_boss_settlement_pending:
            events = game_state.party_state.resolved_run_events
            self.floor_two_boss_pending_event_counts = (
                sum(
                    event["kind"] == "encounter_rewards"
                    and event["node_id"] == "floor_two_battle_10"
                    for event in events
                ),
                sum(
                    event["kind"] == "enemy_drop"
                    and event["node_id"] == "floor_two_battle_10"
                    for event in events
                ),
            )
        if game_state.floor_three_boss_settlement_pending:
            events = game_state.party_state.resolved_run_events
            self.floor_three_boss_pending_event_counts = (
                sum(
                    event["kind"] == "encounter_rewards"
                    and event["node_id"] == "floor_three_battle_10"
                    for event in events
                ),
                sum(
                    event["kind"] == "enemy_drop"
                    and event["node_id"] == "floor_three_battle_10"
                    for event in events
                ),
            )
        if self.capture_saved_game_state:
            self.saved_game_state = game_state
        self.status = SaveLoadStatus.SAVED
        return self

    def load(self):
        from app.persistence.save_port_contract import SaveLoadStatus

        self.status = SaveLoadStatus.MISSING
        return self


class _RouteEnemyFactory:
    def __init__(self, factory):
        self._factory = factory
        self.enemies = []
        self.tiers = []

    def __call__(self, archetype_id, *, tier):
        enemy = self._factory(archetype_id, tier=tier)
        self.enemies.append(enemy)
        self.tiers.append(tier)
        return enemy


def _construct_battle():
    from app.combat.battle import Battle

    STATE["battle"] = Battle(
        STATE["game"].player_state,
        STATE["enemies"],
        ui=None,
        rng=_DeterministicRng(),
        encounter_label="MYP0 First Encounter",
    )


def _obtain_first_battle_view():
    view = STATE["battle"].initialize()
    if view is None:
        raise AssertionError("Battle did not produce a view")
    STATE["battle_view"] = view


def _first_enabled(options):
    for option in options:
        if option.enabled:
            return option
    raise AssertionError("no enabled option was offered")


def _submit_semantic_battle_input():
    from app.presentation.battle_models import InteractionPhase
    from app.ui.battle_ui import ChooseAction, ChooseMove, ChooseTarget

    battle = STATE["battle"]
    view = battle.current_view()
    if view.interaction_phase is InteractionPhase.COMPLETE:
        STATE["battle_view"] = view
        return
    if view.interaction_phase is InteractionPhase.ACTIONS:
        next_view = battle.submit(ChooseAction("attack"))
    elif view.interaction_phase is InteractionPhase.REGULAR_MOVES:
        option = _first_enabled(view.move_options)
        next_view = battle.submit(ChooseMove(option.selection_key))
    elif view.interaction_phase is InteractionPhase.TARGETS:
        option = _first_enabled(view.target_options)
        next_view = battle.submit(ChooseTarget(option.target_id))
    else:
        raise AssertionError(
            "unexpected first-encounter battle phase: %s"
            % view.interaction_phase
        )
    STATE["battle_view"] = next_view


def _complete_first_battle():
    from app.presentation.battle_models import InteractionPhase

    for _ in range(100):
        if STATE["battle"].is_complete:
            break
        _submit_semantic_battle_input()
    if not STATE["battle"].is_complete:
        raise AssertionError("first Battle did not complete within 100 inputs")
    if STATE["battle"].winner != "player":
        raise AssertionError("first Battle did not produce player victory")
    if STATE["battle_view"].interaction_phase is not InteractionPhase.COMPLETE:
        raise AssertionError("completed Battle did not produce an inactive view")


def _release_first_battle_evidence():
    STATE["battle_factory_type"] = STATE["battle"].__class__
    del STATE["battle_view"]
    del STATE["enemies"]
    del STATE["battle"]
    del STATE["game"]
    gc.collect()


def _import_overworld_session():
    from app.game.overworld_session import OverworldSession

    STATE["overworld_session_type"] = OverworldSession


def _construct_headless_session():
    from app.game.new_game import create_new_game

    game = create_new_game("branoc")
    session = STATE["overworld_session_type"](
        game,
        battle_factory=STATE["battle_factory_type"],
        enemy_factory=STATE["catalog"].create_enemy_state,
        ui=None,
        battle_ui_factory=None,
    )
    STATE["session_game"] = game
    STATE["session"] = session


def _obtain_session_view():
    view = STATE["session"].current_view()
    if view is None:
        raise AssertionError("session did not produce a view")
    STATE["session_view"] = view


def _enter_first_session_encounter():
    from app.presentation.overworld_models import OverworldAction
    from app.ui.overworld_ui import ChooseOverworldAction

    view = STATE["session"].current_view()
    if view.contextual_route_option.action is not OverworldAction.ENTER_ENCOUNTER:
        raise AssertionError("first session view did not offer encounter entry")
    STATE["session_battle_view"] = STATE["session"].submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )


def _complete_first_session_encounter():
    from app.presentation.battle_models import InteractionPhase
    from app.presentation.overworld_models import OverworldScreen
    from app.ui.battle_ui import ChooseAction, ChooseMove, ChooseTarget

    session = STATE["session"]
    view = STATE["session_battle_view"]
    for _ in range(100):
        if view.interaction_phase is InteractionPhase.COMPLETE:
            break
        if view.interaction_phase is InteractionPhase.ACTIONS:
            view = session.submit(ChooseAction("attack"))
        elif view.interaction_phase is InteractionPhase.REGULAR_MOVES:
            option = _first_enabled(view.move_options)
            view = session.submit(ChooseMove(option.selection_key))
        elif view.interaction_phase is InteractionPhase.TARGETS:
            option = _first_enabled(view.target_options)
            view = session.submit(ChooseTarget(option.target_id))
        else:
            raise AssertionError(
                "unexpected session battle phase: %s" % view.interaction_phase
            )
    if view.interaction_phase is not InteractionPhase.COMPLETE:
        raise AssertionError("session Battle did not complete")
    next_view = session.current_view()
    if next_view.screen not in (OverworldScreen.MAIN, OverworldScreen.REST):
        raise AssertionError("session did not return to the overworld")
    if STATE["session_game"].world_state.defeated_encounters != (
        "surface_goblin_solo",
    ):
        raise AssertionError("session did not finalize the first encounter")

    # The independent campaign probe does not need the completed smoke session.
    del STATE["session"], STATE["session_game"]
    del STATE["session_view"], STATE["session_battle_view"]


def _construct_route_qualification():
    from app.game.new_game import create_new_game
    from app.game.overworld_session import OverworldSession

    game = create_new_game("branoc")
    battle_factory = _RouteBattleFactory()
    enemy_factory = _RouteEnemyFactory(STATE["catalog"].create_enemy_state)
    session = OverworldSession(
        game,
        battle_factory=battle_factory,
        enemy_factory=enemy_factory,
        ui=None,
        battle_ui_factory=None,
        save_port=battle_factory,
        run_event_rng=_DeterministicRng(),
    )
    STATE["route_game"] = game
    STATE["route_session"] = session
    STATE["route_battle_factory"] = battle_factory
    STATE["route_enemy_factory"] = enemy_factory


def _obtain_route_initial_view():
    from app.presentation.overworld_models import OverworldAction, OverworldScreen

    view = STATE["route_session"].current_view()
    if view.screen is not OverworldScreen.MAIN:
        raise AssertionError("route did not begin on the overworld main screen")
    if STATE["route_game"].overworld_state.current_route_node_id != _ROUTE_NODE_IDS[0]:
        raise AssertionError("route did not begin at the authored first node")
    if view.contextual_route_option.action is not OverworldAction.ENTER_ENCOUNTER:
        raise AssertionError("route did not offer its first encounter")
    STATE["route_initial_view"] = view


def _first_enabled_option(options):
    for option in options:
        if option.enabled:
            return option
    raise AssertionError("route Battle offered no enabled option")


def _complete_route_battle(first_view):
    from app.presentation.battle_models import InteractionPhase
    from app.ui.battle_ui import ChooseAction, ChooseMove, ChooseTarget

    view = first_view
    for _ in range(100):
        if view.interaction_phase is InteractionPhase.COMPLETE:
            break
        if view.interaction_phase is InteractionPhase.ACTIONS:
            view = STATE["route_session"].submit(ChooseAction("attack"))
        elif view.interaction_phase is InteractionPhase.REGULAR_MOVES:
            option = _first_enabled_option(view.move_options)
            view = STATE["route_session"].submit(
                ChooseMove(option.selection_key)
            )
        elif view.interaction_phase is InteractionPhase.TARGETS:
            option = _first_enabled_option(view.target_options)
            view = STATE["route_session"].submit(
                ChooseTarget(option.target_id)
            )
        else:
            raise AssertionError(
                "unexpected route Battle phase: %s" % view.interaction_phase
            )
    if view.interaction_phase is not InteractionPhase.COMPLETE:
        raise AssertionError("route Battle did not complete within 100 inputs")
    STATE["route_battle_factory"].mark_completed()
    return STATE["route_session"].current_view()


def _assert_enemy_identity_is_fresh(enemies):
    for index, enemy in enumerate(enemies):
        for previous in enemies[:index]:
            if enemy is previous:
                raise AssertionError("route reused an EnemyState instance")


def _run_route_node(node_id, operation):
    print("MYP|ROUTE|%s|BEGIN" % node_id)
    _emit_memory("ROUTE|%s|BEFORE" % node_id)
    try:
        operation()
    except Exception as error:
        print(
            "MYP|ROUTE|%s|FAIL|%s|%s"
            % (node_id, type(error).__name__, str(error))
        )
        _emit_memory("ROUTE|%s|FAIL" % node_id)
        raise
    _emit_memory("ROUTE|%s|AFTER" % node_id)
    print("MYP|ROUTE|%s|PASS" % node_id)


def _drive_route_encounter(node_id, encounter_index):
    from app.presentation.overworld_models import OverworldAction, OverworldScreen
    from app.ui.overworld_ui import ChooseOverworldAction

    session = STATE["route_session"]
    game = STATE["route_game"]
    view = session.current_view()
    if view.screen is not OverworldScreen.MAIN:
        raise AssertionError("encounter node did not present the MAIN screen")
    if game.overworld_state.current_route_node_id != node_id:
        raise AssertionError("route node did not match expected encounter")
    if view.contextual_route_option.action is not OverworldAction.ENTER_ENCOUNTER:
        raise AssertionError("encounter node did not offer encounter entry")

    before_defeated = game.world_state.defeated_encounters
    battle_view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    final_view = _complete_route_battle(battle_view)
    if session.active_battle is not None:
        raise AssertionError("completed route Battle remained active")
    expected_defeated = _EXPECTED_ENCOUNTERS[: encounter_index + 1]
    if game.world_state.defeated_encounters != expected_defeated:
        raise AssertionError("encounter prefix was not preserved")
    if len(game.world_state.defeated_encounters) != len(before_defeated) + 1:
        raise AssertionError("encounter was not finalized exactly once")
    expected_next = _ROUTE_NODE_IDS[_ROUTE_NODE_IDS.index(node_id) + 1]
    if game.overworld_state.current_route_node_id != expected_next:
        raise AssertionError("route did not advance to its immediate successor")
    if node_id == _EXPECTED_ENCOUNTERS[-1]:
        if final_view.screen is not OverworldScreen.HUB:
            raise AssertionError("the completed route did not return to the Hub")
    elif final_view.screen not in (OverworldScreen.MAIN, OverworldScreen.REST):
        raise AssertionError("completed encounter returned an invalid screen")


def _drive_route_rest(node_id, rest_index):
    from app.presentation.overworld_models import OverworldScreen, OverworldAction
    from app.ui.overworld_ui import ChooseOverworldAction

    session = STATE["route_session"]
    game = STATE["route_game"]
    view = session.current_view()
    if view.screen is not OverworldScreen.REST:
        raise AssertionError("Rest node did not present the REST screen")
    if game.overworld_state.current_route_node_id != node_id:
        raise AssertionError("route node did not match expected Rest")
    session.submit(ChooseOverworldAction(OverworldAction.REST))
    view = session.current_view()
    if view.screen is not OverworldScreen.MAIN:
        raise AssertionError("resolved Rest did not return to MAIN")
    if game.overworld_state.resolved_rest_node_ids != _EXPECTED_RESTS[: rest_index + 1]:
        raise AssertionError("Rest prefix was not preserved")
    expected_next = _ROUTE_NODE_IDS[_ROUTE_NODE_IDS.index(node_id) + 1]
    if game.overworld_state.current_route_node_id != expected_next:
        raise AssertionError("Rest did not advance to its immediate successor")


def _complete_surface_route():
    encounter_index = 0
    rest_index = 0
    for node_id in _ROUTE_NODE_IDS:
        if node_id == _EXPECTED_FINAL_NODE:
            def verify_final_node():
                from app.presentation.overworld_models import OverworldScreen

                view = STATE["route_session"].current_view()
                if view.screen is not OverworldScreen.HUB:
                    raise AssertionError("Dungeon Entrance did not present the Hub")
                if STATE["route_game"].overworld_state.current_route_node_id != node_id:
                    raise AssertionError("route ended at the wrong node")
                if not STATE["route_game"].overworld_state.route_complete:
                    raise AssertionError("route did not complete at Dungeon Entrance")
                if view.contextual_route_option is not None:
                    raise AssertionError("Dungeon Entrance offered another action")
                if STATE["route_game"].party_state.shared_gold != 75:
                    raise AssertionError("route gold was not transferred to the Hub")

            _run_route_node(node_id, verify_final_node)
            continue

        if node_id in _EXPECTED_RESTS:
            _run_route_node(
                node_id,
                lambda node_id=node_id, rest_index=rest_index: _drive_route_rest(
                    node_id,
                    rest_index,
                ),
            )
            rest_index += 1
        else:
            _run_route_node(
                node_id,
                lambda node_id=node_id, encounter_index=encounter_index: _drive_route_encounter(
                    node_id,
                    encounter_index,
                ),
            )
            encounter_index += 1


def _assert_route_final_state():
    from app.presentation.overworld_models import OverworldScreen

    game = STATE["route_game"]
    session = STATE["route_session"]
    battle_factory = STATE["route_battle_factory"]
    enemies = STATE["route_enemy_factory"].enemies
    if len(battle_factory.battle_compositions) != len(_EXPECTED_ENCOUNTERS):
        raise AssertionError("unexpected route Battle count")
    if battle_factory.completed_count != len(_EXPECTED_ENCOUNTERS):
        raise AssertionError("a route Battle did not complete")
    if len(enemies) != _EXPECTED_ENEMY_COUNT:
        raise AssertionError("unexpected route EnemyState count")
    _assert_enemy_identity_is_fresh(enemies)
    if tuple(battle_factory.battle_compositions) != _EXPECTED_COMPOSITIONS:
        raise AssertionError("route Battle compositions changed")
    if tuple(battle_factory.battle_configurations) != ((65, False),) * 7 + ((50, False),):
        raise AssertionError("authored Surface combat configuration changed")
    if session.active_battle is not None:
        raise AssertionError("route session retained an active Battle")
    if game.world_state.defeated_encounters != _EXPECTED_ENCOUNTERS:
        raise AssertionError("final defeated encounter state changed")
    if game.overworld_state.resolved_rest_node_ids != _EXPECTED_RESTS:
        raise AssertionError("final Rest state changed")
    if game.overworld_state.current_route_node_id != _EXPECTED_FINAL_NODE:
        raise AssertionError("final route node changed")
    if not game.overworld_state.route_complete:
        raise AssertionError("final route state is incomplete")
    if not game.overworld_state.dungeon_entrance_reached:
        raise AssertionError("Dungeon Entrance was not reached")
    player = game.player_state
    if (
        player.level_state.current,
        player.exp_state.current,
        player.growth_points,
        player.gold,
    ) != _EXPECTED_PROGRESS:
        raise AssertionError("final player progression changed")
    if game.party_state.shared_gold != 75:
        raise AssertionError("Hub shared gold changed after route completion")
    final_view = session.current_view()
    if final_view.screen is not OverworldScreen.HUB:
        raise AssertionError("final route view did not return to the Hub")
    if final_view.contextual_route_option is not None:
        raise AssertionError("final route view offered another action")
    if session._save_port is not battle_factory:
        raise AssertionError("route qualification replaced its in-memory save port")


def _run_hub_tutorial():
    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_hub_probe

        micropython_hub_probe.run(STATE, _complete_route_battle, _run_stage)
    finally:
        sys.path.remove(tools_path)
        sys.modules.pop("micropython_hub_probe", None)
    _emit_memory("HUB_PROBE_RELEASED")


def _run_floor_two_probe():
    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_floor_two_probe

        micropython_floor_two_probe.run(STATE, _complete_route_battle, _run_stage)
    finally:
        sys.path.remove(tools_path)
        sys.modules.pop("micropython_floor_two_probe", None)
    _emit_memory("FLOOR_TWO_PROBE_RELEASED")


def _run_floor_three_probe():
    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_floor_three_probe

        micropython_floor_three_probe.run(
            STATE,
            _complete_route_battle,
            _run_stage,
        )
    finally:
        sys.path.remove(tools_path)
        sys.modules.pop("micropython_floor_three_probe", None)
    _emit_memory("FLOOR_THREE_PROBE_RELEASED")


def _preload_m5_probe():
    global _M5_PROBE_MODULE

    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_m5_probe

        _M5_PROBE_MODULE = micropython_m5_probe
    finally:
        sys.path.remove(tools_path)


def _run_m5_probe():
    global _M5_PROBE_MODULE

    try:
        if _M5_PROBE_MODULE is None:
            raise RuntimeError("M5 qualification helper was not preloaded")
        _M5_PROBE_MODULE.run(STATE, _run_stage)
    finally:
        sys.modules.pop("micropython_m5_probe", None)
        _M5_PROBE_MODULE = None
    _emit_memory("M5_PROBE_RELEASED")


def _run_m6_probe():
    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_m6_probe

        micropython_m6_probe.run(STATE, _run_stage)
    finally:
        sys.path.remove(tools_path)
        sys.modules.pop("micropython_m6_probe", None)
    _emit_memory("M6_PROBE_RELEASED")


def _run_m65_probe():
    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_m65_probe

        micropython_m65_probe.run(STATE, _run_stage)
    finally:
        sys.path.remove(tools_path)
        sys.modules.pop("micropython_m65_probe", None)
    _emit_memory("M65_PROBE_RELEASED")


def _run_m7_probe():
    tools_path = sys.argv[0].replace("\\", "/").rsplit("/", 1)[0]
    sys.path.insert(0, tools_path)
    try:
        import micropython_m7_probe

        micropython_m7_probe.run(_run_stage)
    finally:
        sys.path.remove(tools_path)
        sys.modules.pop("micropython_m7_probe", None)
    _emit_memory("M7_PROBE_RELEASED")


def _assert_route_live_state():
    from app.presentation.overworld_models import OverworldScreen

    game = STATE["route_game"]
    session = STATE["route_session"]
    party = game.party_state
    if session.active_battle is not None:
        raise AssertionError("route session retained an active Battle")
    if game.overworld_state.active_route_id != "surface":
        raise AssertionError("Floor 1 clear did not return to the Surface route")
    if game.overworld_state.current_route_node_id != _EXPECTED_FINAL_NODE:
        raise AssertionError("Floor 1 clear returned to the wrong route node")
    if not game.overworld_state.route_complete:
        raise AssertionError("live route became incomplete after Floor 1")
    if not game.overworld_state.dungeon_entrance_reached:
        raise AssertionError("Dungeon Entrance state changed after Floor 1")
    if game.world_state.defeated_encounters != _EXPECTED_ENCOUNTERS:
        raise AssertionError("Floor 1 changed Surface defeat history")
    expected_shared_gold = STATE.get("m2_expected_shared_gold", 115)
    if party.shared_gold != expected_shared_gold:
        raise AssertionError("Hub shared gold changed after qualification setup")
    STATE.pop("m2_expected_shared_gold", None)
    if not party.tutorial_complete or not party.floor_one_cleared:
        raise AssertionError("Hub progression was incomplete after Floor 1")
    if party.outing_rewards.experience or party.outing_rewards.gold:
        raise AssertionError("Floor 1 rewards remained unsecured after the boss")
    for member in (game.player_state,) + party.companions:
        if member.health.current != member.health.maximum:
            raise AssertionError("HP was not restored after Floor 1")
        if member.mana_resource.current != member.mana_resource.maximum:
            raise AssertionError("Mana was not restored after Floor 1")
    view = session.current_view()
    if view.screen is not OverworldScreen.HUB:
        raise AssertionError("live route view changed during evidence cleanup")
    if view.contextual_route_option is not None:
        raise AssertionError("live route offered another action after cleanup")
    if session._save_port is not STATE["route_battle_factory"]:
        raise AssertionError("route qualification replaced its in-memory save port")


def _release_route_evidence():
    battle_factory = STATE["route_battle_factory"]
    del battle_factory.battle_compositions[:]
    del battle_factory.battle_configurations[:]
    battle_factory.completed_count = 0
    del STATE["route_enemy_factory"].enemies[:]
    del STATE["route_enemy_factory"].tiers[:]
    del STATE["route_initial_view"]


def _verify_local_combat_configuration_runtime():
    from app.combat.battle import Battle
    from app.combat.combat_state import CombatState
    from app.combat.damage_scaling import scale_resolved_damage
    from app.combat.move import MoveKind
    from app.combat.resolver import CombatResolver
    from app.combat.status_state import StatusState
    from app.content.catalog import create_drifter, create_enemy_state
    from app.player.player_state import PlayerState

    source = create_enemy_state("goblin", tier=0)
    target = PlayerState(create_drifter("branoc"))
    move = None
    for candidate in source.combat_moves:
        if candidate.kind is MoveKind.DAMAGE:
            move = candidate
            break
    if move is None:
        raise AssertionError("Goblin has no damaging move for scaling qualification")

    canonical_source = create_enemy_state("goblin", tier=0)
    canonical_target = PlayerState(create_drifter("branoc"))
    canonical_move = None
    for candidate in canonical_source.combat_moves:
        if candidate.kind is MoveKind.DAMAGE:
            canonical_move = candidate
            break
    if canonical_move is None:
        raise AssertionError("canonical Goblin has no damaging move")
    canonical_result = CombatResolver(rng=_DeterministicRng()).resolve_move(
        canonical_source,
        canonical_target,
        canonical_move.name,
        combat_state=CombatState(),
    )
    configured_state = CombatState(
        enemy_damage_retained_percent=65,
        momentum_enabled=False,
    )
    configured_result = CombatResolver(rng=_DeterministicRng()).resolve_move(
        source,
        target,
        move.name,
        combat_state=configured_state,
    )
    expected_damage = max(1, canonical_result.damage * 65 // 100)
    if not canonical_result.accepted or not configured_result.accepted:
        raise AssertionError("real resolver rejected the runtime qualification attack")
    if configured_result.damage != expected_damage:
        raise AssertionError("real resolver did not scale final enemy damage once")
    if target.health.current != target.health.maximum - expected_damage:
        raise AssertionError("scaled resolver damage did not match actual HP removal")
    if scale_resolved_damage(target, source, 10, 65) != 10:
        raise AssertionError("Drifter-originated damage was scaled")
    if scale_resolved_damage(source, target, 0, 65) != 0:
        raise AssertionError("zero damage was changed by the scaler")
    if scale_resolved_damage(source, target, 1, 50) != 1:
        raise AssertionError("positive damage lost the minimum-one rule")

    momentum = configured_state.momentum
    if momentum.shift(-4) != 5 or momentum.reset() != 5:
        raise AssertionError("disabled Momentum did not remain neutral")
    for enemy_faction in (False, True):
        if (
            momentum.critical_bonus_percent_points(enemy_faction)
            or momentum.outgoing_damage_bonus_percent(enemy_faction)
            or momentum.incoming_mitigation_percent(enemy_faction)
        ):
            raise AssertionError("disabled Momentum supplied a combat advantage")

    for status_kind in ("burn", "poison", "frostbite"):
        dot_source = create_enemy_state("goblin", tier=0)
        dot_target = PlayerState(create_drifter("branoc"))
        status = StatusState()
        if status_kind == "burn":
            status.apply_burn(dot_source, dot_target)
            potency = status.burn_status(dot_target).damage_per_tick
        elif status_kind == "poison":
            status.apply_poison(dot_source, dot_target)
            potency = status.poison_status(dot_target).damage_per_tick
        else:
            status.apply_frostbite(
                dot_source,
                dot_target,
                damage_per_tick=10,
                ticks=3,
            )
            potency = status.frostbite_status(dot_target).damage_per_tick
        before = dot_target.health.current
        outcomes, opposing_damage = status.advance_turn_start(
            dot_target,
            opposing_sources=(dot_source,),
            damage_retained_percent=65,
        )
        expected_tick = max(1, potency * 65 // 100)
        if (
            not outcomes
            or outcomes[0].amount != expected_tick
            or opposing_damage != expected_tick
            or dot_target.health.current != before - expected_tick
        ):
            raise AssertionError("enemy status damage did not use the shared scaler")

    configured_battle = Battle(
        PlayerState(create_drifter("branoc")),
        create_enemy_state("goblin", tier=0),
        rng=_DeterministicRng(),
        defer_start=True,
        enemy_damage_retained_percent=65,
        momentum_enabled=False,
    )
    if (
        configured_battle.combat_state.enemy_damage_retained_percent != 65
        or configured_battle.combat_state.momentum.enabled
    ):
        raise AssertionError("configured Battle did not own its encounter settings")
    del configured_battle
    gc.collect()

    canonical_battle = Battle(
        PlayerState(create_drifter("branoc")),
        create_enemy_state("goblin", tier=0),
        rng=_DeterministicRng(),
        defer_start=True,
    )
    if (
        canonical_battle.combat_state.enemy_damage_retained_percent != 100
        or not canonical_battle.combat_state.momentum.enabled
    ):
        raise AssertionError("encounter configuration leaked into a later Battle")
    del canonical_battle
    gc.collect()


def _teardown_route_session():
    del STATE["route_game"]
    del STATE["route_battle_factory"]
    del STATE["route_enemy_factory"]
    for key in (
        "floor_one_route",
        "floor_one_battle_compositions",
        "floor_one_world_history",
        "floor_one_xp_before",
        "floor_one_gold_before",
        "floor_one_route_rewards",
        "floor_one_pending_xp",
        "floor_one_pending_gold",
    ):
        STATE.pop(key, None)
    gc.collect()
    if any(
        key in STATE
        for key in ("route_game", "route_session", "route_battle_factory")
    ):
        raise AssertionError("route teardown retained roster/session state")


def main():
    if len(sys.argv) != 2:
        print("MYP|USAGE|FAIL|expected exactly one DD source directory")
        raise SystemExit(2)

    print("MYP|BOOT|PASS")
    _boot()
    _emit_memory("BOOT")

    _preload_m5_probe()
    _run_stage("SOURCE_PATH", _configure_source_path)
    _run_stage("CATALOG_IMPORT", _import_catalog)
    _run_stage("DRIFTER_SPEC", _resolve_branoc)
    _run_stage("NEW_GAME", _create_game)
    _run_stage("FIRST_ENCOUNTER", _resolve_first_encounter)
    _run_stage("ENEMY_STATE", _construct_enemies)
    _run_stage("BATTLE_CONSTRUCTION", _construct_battle)
    _run_stage("BATTLE_VIEW", _obtain_first_battle_view)
    _run_stage("BATTLE_INPUT", _submit_semantic_battle_input)
    _run_stage("BATTLE_COMPLETE", _complete_first_battle)
    _release_first_battle_evidence()
    _run_stage("SESSION_IMPORT", _import_overworld_session)
    _run_stage("SESSION_CONSTRUCTION", _construct_headless_session)
    _run_stage("SESSION_VIEW", _obtain_session_view)
    _run_stage("SESSION_ENCOUNTER_ENTRY", _enter_first_session_encounter)
    _run_stage("SESSION_ENCOUNTER_COMPLETE", _complete_first_session_encounter)
    _run_stage("ROUTE_CONSTRUCTION", _construct_route_qualification)
    _run_stage("ROUTE_INITIAL_VIEW", _obtain_route_initial_view)
    _run_stage("SURFACE_ROUTE_COMPLETE", _complete_surface_route)
    _run_stage("ROUTE_FINAL_STATE", _assert_route_final_state)
    _run_stage("ROUTE_EVIDENCE_RELEASE", _release_route_evidence)
    _run_stage(
        "B2_3G_RUNTIME_COMBAT_CONFIGURATION",
        _verify_local_combat_configuration_runtime,
    )
    try:
        _run_hub_tutorial()
    except MemoryError as error:
        _emit_heap_map_on_memory_error(error)
        raise
    _assert_route_live_state()
    _run_stage("M4_FLOOR_TWO_PROBE", _run_floor_two_probe)
    _run_stage("M4_FLOOR_THREE_PROBE", _run_floor_three_probe)
    del STATE["route_session"]
    _run_stage("M5_EQUIPMENT_PROBE", _run_m5_probe)
    _run_stage("M6_EXPEDITION_PROBE", _run_m6_probe)
    _run_stage("M65_PROFESSION_PROBE", _run_m65_probe)
    _run_stage("M7_MOMENTUM_PROBE", _run_m7_probe)
    _run_stage("ROUTE_SESSION_TEARDOWN", _teardown_route_session)

    print("MYP|RESULT|RAW_PROBE_STAGES_COMPLETE")


main()
