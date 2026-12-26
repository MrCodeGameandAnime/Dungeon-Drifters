import importlib.util
import json
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import app.randomness as randomness
from app.combat.result import CombatOutcome, CombatOutcomeType
from app.browser.commands import command_to_input
from app.presentation.battle_models import (
    BattleEventType,
    BattleLogEntry,
    InteractionPhase,
)
from app.presentation.overworld_models import OverworldAction, OverworldScreen
from app.presentation.overworld_presenter import OverworldPresenter
from app.combat.battle import Battle
from app.content.catalog import (
    ROUTE_SPECS,
    create_drifter,
    create_enemy_state,
    get_encounter_spec,
    get_route_spec,
    get_route_successor_id,
)
from app.game.overworld_session import OverworldSession
from app.game.expedition_state import ExpeditionState
from app.game.game_state import GameState
from app.game.overworld_state import OverworldState
from app.game.party_state import DungeonPhase
from app.items.equipment import EquipmentInstance
from app.persistence.ports import SaveLoadResult
from app.persistence.save_port_contract import SaveLoadStatus
from app.player.player_state import PlayerState
from app.ui.battle_ui import ChooseAction, ChooseHealingTarget, ChooseMove, ChooseTarget
from app.ui.terminal_overworld_input import TerminalOverworldInputTranslator
from app.ui.overworld_ui import (
    ChooseActivePair,
    ChooseDestination,
    ChooseBlacksmithInstallComponent,
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseCompanion,
    ChooseFloorTwoBossHelper,
    ChooseRegion,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseMerchantCraftComponent,
    ChooseMerchantDismantle,
    ChooseMerchantImprove,
    ChooseMerchantTarget,
    ChooseHubBuyback,
    ChooseHubSupplyAction,
    ChooseOverworldAction,
    ChooseOverworldHealingTarget,
    ChooseOverworldItem,
    ChoosePermanentStatIncrease,
    ChooseWeaponTarget,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
    ChooseEquipmentInstance,
    ChooseExpeditionPlan,
    ChooseExpeditionReport,
    EquipmentOperation,
)
from tests.game_test_support import (
    completed_hub_game,
    hub_game,
    enter_floor_one_rest,
    three_member_hub_game,
)


ROOT = Path(__file__).parents[1]
BRIDGE_PATH = ROOT / "web" / "python" / "dd_bridge.py"
SPEC = importlib.util.spec_from_file_location("dd_bridge_contract", BRIDGE_PATH)
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


class QualificationSavePort:
    def __init__(self):
        self.saved_states = []

    def inspect(self):
        return SaveLoadResult(SaveLoadStatus.MISSING)

    def save(self, game_state):
        self.saved_states.append(game_state)
        return SaveLoadResult(SaveLoadStatus.SAVED)

    def load(self):
        return SaveLoadResult(SaveLoadStatus.MISSING)


class MemoryBrowserStorage:
    def __init__(self):
        self.values = {}

    def getItem(self, key):
        return self.values.get(key)

    def setItem(self, key, value):
        self.values[key] = value


class FirstRollRng:
    def randint(self, _minimum, _maximum):
        return 1


def test_acknowledged_actions_use_real_session_admission_and_state_identity():
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    initial = runtime.start_game("branoc")

    def submit(action, token):
        return runtime.submit_acknowledged(
            {"kind": "overworld_action", "action": action}, token
        )

    rejected = submit("rest", initial["ui_state_token"])
    assert not rejected["accepted"]
    assert rejected["reason"] == "not_offered"
    assert rejected["view"]["ui_state_token"] == initial["ui_state_token"]
    runtime.submit({"kind": "overworld_action", "action": "options"})
    runtime.submit({"kind": "overworld_action", "action": "save"})
    runtime.submit({"kind": "overworld_action", "action": "back"})
    before = runtime.current_view()
    runtime._session._load_saved_session()
    after = runtime.current_view()
    assert before["screen"] == after["screen"]
    assert before["route_node_id"] == after["route_node_id"]
    assert before["ui_state_token"] != after["ui_state_token"]
    stale = submit("options", before["ui_state_token"])
    assert not stale["accepted"]
    assert stale["reason"] == "stale_state"
    assert stale["view"]["screen"] == after["screen"]
    assert submit("options", after["ui_state_token"])["accepted"]


def test_acknowledged_overlay_actions_use_the_latest_view_and_session_generation():
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    first = runtime.start_game("branoc")["ui_state_token"]
    tokens = {first}
    for _ in range(5):
        view = runtime.start_game("branoc")
        assert view["ui_state_token"] not in tokens
        tokens.add(view["ui_state_token"])

    def submit(action, token):
        return runtime.submit_acknowledged(
            {"kind": "overworld_action", "action": action}, token
        )

    stale = submit("map", first)
    assert not stale["accepted"] and stale["reason"] == "stale_state"
    opened = submit("map", stale["view"]["ui_state_token"])
    assert opened["accepted"] and opened["view"]["screen"] == "map"
    closed = submit("back", opened["view"]["ui_state_token"])
    assert closed["accepted"] and closed["view"]["screen"] == "main"
    stale = submit("options", view["ui_state_token"])
    assert not stale["accepted"]
    assert submit("options", stale["view"]["ui_state_token"])["accepted"]


def test_terminal_and_browser_adapters_translate_to_the_same_python_command():
    game = GameState(PlayerState(create_drifter("branoc")))
    view = OverworldPresenter().build(game, screen=OverworldScreen.MAIN)
    before = game.snapshot()

    terminal_command = TerminalOverworldInputTranslator().translate_choice(
        view,
        "e",
    )
    browser_command = command_to_input(
        {"kind": "overworld_action", "action": "enter_encounter"}
    )

    assert terminal_command == browser_command
    assert game.snapshot() == before


def test_browser_store_treats_pyodide_jsnull_as_a_missing_profile(monkeypatch):
    class JsNull:
        def __str__(self):
            return "null"

    jsnull = JsNull()
    ffi = types.ModuleType("pyodide.ffi")
    ffi.jsnull = jsnull
    pyodide = types.ModuleType("pyodide")
    pyodide.ffi = ffi
    monkeypatch.setitem(sys.modules, "pyodide", pyodide)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi)

    class EmptyStorage:
        def getItem(self, key):
            return jsnull

    result = bridge.BrowserLocalProfileStore(EmptyStorage()).load(
        bridge._BROWSER_PROFILE_ID
    )

    assert result.status is bridge.ProfileStoreStatus.MISSING


def test_browser_save_survives_runtime_reload_and_restores_weapon_progression():
    storage = MemoryBrowserStorage()
    first_runtime = bridge.BrowserRuntime(storage=storage)
    first_runtime.start_game("branoc")
    first_runtime._game.player_state.signature_weapon_state.set_slot_progress(
        "blade_guard", 25
    )
    first_runtime._game.party_state.add_shared_items({"scrap_metal": 3})

    options = first_runtime.submit(
        {"kind": "overworld_action", "action": "options"}
    )
    assert any(
        item["action"] == "save" and item["enabled"]
        for item in options["options"]
    )
    saved = first_runtime.submit(
        {"kind": "overworld_action", "action": "save"}
    )
    assert saved["notice"] == "Game saved."
    saved_sequence = bridge.parse_profile_envelope(
        storage.values[bridge._BROWSER_PROFILE_KEY].encode("utf-8")
    ).local_sequence

    reloaded_runtime = bridge.BrowserRuntime(storage=storage)
    assert reloaded_runtime.startup_status()["status"] == "valid"
    assert reloaded_runtime._session is None
    continued = reloaded_runtime.continue_game()
    assert continued["status"] == "loaded"
    restored = continued["view"]

    assert restored["screen"] == OverworldScreen.MAIN.value
    restored_game = reloaded_runtime._session.game_state
    assert restored_game.player_state.character.profile.drifter_id == "branoc"
    assert restored_game.player_state.signature_weapon_state.slot_progress[
        "blade_guard"
    ] == 25
    assert restored_game.party_state.shared_items == {"scrap_metal": 3}
    reloaded_runtime.submit({"kind": "overworld_action", "action": "options"})
    assert reloaded_runtime.submit(
        {"kind": "overworld_action", "action": "save"}
    )["notice"] == "Game saved."
    assert bridge.parse_profile_envelope(
        storage.values[bridge._BROWSER_PROFILE_KEY].encode("utf-8")
    ).local_sequence == saved_sequence + 1


def _settle_tutorial_using_browser_store(runtime):
    game = hub_game()
    bridge._activate_session(runtime, game, "branoc")
    runtime.submit({"kind": "overworld_action", "action": "recruit_companion"})
    runtime.submit(
        {
            "kind": "companion",
            "drifter_id": "azhvielle",
            "event_id": "floor_one_d2_recruitment",
        }
    )
    runtime.submit({"kind": "overworld_action", "action": "ready"})
    for enemy in runtime._session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    runtime.submit({"kind": "action", "intent": "defend"})
    return game, runtime.submit(
        {"kind": "overworld_action", "action": "return_to_hub"}
    )


def test_unconfirmed_new_game_cannot_replace_profile_at_manual_or_tutorial_save():
    storage = MemoryBrowserStorage()
    original_runtime = bridge.BrowserRuntime(storage=storage)
    original_runtime.start_game("branoc")
    original_runtime._game.player_state.add_gold(41)
    original_runtime.submit({"kind": "overworld_action", "action": "options"})
    original_runtime.submit({"kind": "overworld_action", "action": "save"})
    original_profile = storage.values[bridge._BROWSER_PROFILE_KEY]

    reloaded_runtime = bridge.BrowserRuntime(storage=storage)
    assert reloaded_runtime.request_new_game()["status"] == "confirmation"
    with pytest.raises(bridge.ProfileStoreError):
        reloaded_runtime.start_game("joruun")
    with pytest.raises(bridge.ProfileStoreError):
        reloaded_runtime.load_scenario("H01B")

    # Exercise the session boundary too, as an automatic tutorial settlement
    # must remain protected even if a caller bypasses the startup presentation.
    game, failed_return = _settle_tutorial_using_browser_store(reloaded_runtime)

    assert failed_return["screen"] == OverworldScreen.EXTRACTION.value
    assert "could not be saved" in failed_return["notice"].lower()
    assert storage.values[bridge._BROWSER_PROFILE_KEY] == original_profile
    assert game.party_state.tutorial_complete is False


def test_confirmed_new_game_can_persist_automatic_tutorial_settlement():
    storage = MemoryBrowserStorage()
    original_runtime = bridge.BrowserRuntime(storage=storage)
    original_runtime.start_game("branoc")
    original_runtime.submit({"kind": "overworld_action", "action": "options"})
    original_runtime.submit({"kind": "overworld_action", "action": "save"})
    original_profile = storage.values[bridge._BROWSER_PROFILE_KEY]

    replacement_runtime = bridge.BrowserRuntime(storage=storage)
    replacement_runtime.request_new_game()
    assert replacement_runtime.confirm_new_game(True)["status"] == "selection"
    game, returned = _settle_tutorial_using_browser_store(replacement_runtime)

    assert returned["screen"] == OverworldScreen.HUB.value
    assert game.party_state.tutorial_complete is True
    assert storage.values[bridge._BROWSER_PROFILE_KEY] != original_profile
    persisted = bridge.BrowserLocalProfileStore(storage).load(
        bridge._BROWSER_PROFILE_ID
    )
    assert persisted.status is bridge.ProfileStoreStatus.VALID
    assert persisted.envelope.payload["party"]["tutorial_complete"] is True


def test_confirmed_replacement_and_cancel_have_safe_profile_boundaries():
    storage = MemoryBrowserStorage()
    original_runtime = bridge.BrowserRuntime(storage=storage)
    original_runtime.start_game("branoc")
    original_runtime.submit({"kind": "overworld_action", "action": "options"})
    original_runtime.submit({"kind": "overworld_action", "action": "save"})
    original_profile = storage.values[bridge._BROWSER_PROFILE_KEY]
    original_sequence = bridge.parse_profile_envelope(
        original_profile.encode("utf-8")
    ).local_sequence

    canceled_runtime = bridge.BrowserRuntime(storage=storage)
    assert canceled_runtime.request_new_game()["status"] == "confirmation"
    assert canceled_runtime.confirm_new_game(False)["status"] == "valid"
    assert storage.values[bridge._BROWSER_PROFILE_KEY] == original_profile

    replacement_runtime = bridge.BrowserRuntime(storage=storage)
    assert replacement_runtime.confirm_new_game(True)["status"] == "selection"
    replacement_runtime.start_game("joruun")
    replacement_runtime.submit({"kind": "overworld_action", "action": "options"})
    saved = replacement_runtime.submit(
        {"kind": "overworld_action", "action": "save"}
    )
    assert saved["notice"] == "Game saved."

    replacement_profile = bridge.parse_profile_envelope(
        storage.values[bridge._BROWSER_PROFILE_KEY].encode("utf-8")
    )
    assert replacement_profile.local_sequence == original_sequence + 1
    assert (
        replacement_profile.payload["player"]["identity"]["profile"]["choice"]
        == "4"
    )


def test_cancelling_confirmed_replacement_revokes_start_and_write_authority():
    storage = MemoryBrowserStorage()
    original = bridge.BrowserRuntime(storage=storage)
    original.start_game("branoc")
    original.submit({"kind": "overworld_action", "action": "options"})
    original.submit({"kind": "overworld_action", "action": "save"})
    saved = storage.values[bridge._BROWSER_PROFILE_KEY]

    runtime = bridge.BrowserRuntime(storage=storage)
    assert runtime.request_new_game()["status"] == "confirmation"
    assert runtime.confirm_new_game(True)["status"] == "selection"
    assert runtime.confirm_new_game(False)["status"] == "valid"
    with pytest.raises(bridge.ProfileStoreError):
        runtime.start_game("joruun")
    assert runtime._session is None

    # A caller bypassing startup must not retain permission to overwrite either.
    game, failed_return = _settle_tutorial_using_browser_store(runtime)
    assert failed_return["screen"] == OverworldScreen.EXTRACTION.value
    assert game.party_state.tutorial_complete is False
    assert storage.values[bridge._BROWSER_PROFILE_KEY] == saved


@pytest.mark.parametrize("changed, expected", [(None, "missing"), ("invalid", "invalid")])
def test_startup_rechecks_deleted_or_changed_profile(changed, expected):
    storage = MemoryBrowserStorage()
    original = bridge.BrowserRuntime(storage=storage)
    original.start_game("branoc")
    original.submit({"kind": "overworld_action", "action": "options"})
    original.submit({"kind": "overworld_action", "action": "save"})
    saved = storage.values[bridge._BROWSER_PROFILE_KEY]

    runtime = bridge.BrowserRuntime(storage=storage)
    assert runtime.startup_status()["status"] == "valid"
    assert runtime.request_new_game()["status"] == "confirmation"
    if changed is None:
        storage.values.pop(bridge._BROWSER_PROFILE_KEY)
    else:
        storage.setItem(bridge._BROWSER_PROFILE_KEY, changed)
    assert runtime.continue_game()["status"] == expected
    assert runtime.confirm_new_game(True)["status"] == (
        "missing" if expected == "missing" else "blocked"
    )
    assert runtime._session is None
    assert storage.getItem(bridge._BROWSER_PROFILE_KEY) == changed

    # A save appearing after the missing-profile check needs a fresh confirmation.
    storage.setItem(bridge._BROWSER_PROFILE_KEY, saved)
    with pytest.raises(bridge.ProfileStoreError):
        runtime.start_game("joruun")
    assert storage.values[bridge._BROWSER_PROFILE_KEY] == saved


def test_invalid_browser_profile_cannot_be_replaced_through_new_game():
    storage = MemoryBrowserStorage()
    storage.setItem(bridge._BROWSER_PROFILE_KEY, "not a profile envelope")
    runtime = bridge.BrowserRuntime(storage=storage)

    assert runtime.startup_status()["status"] == "invalid"
    assert runtime.request_new_game()["status"] == "blocked"
    assert runtime.confirm_new_game(True)["status"] == "blocked"
    with pytest.raises(bridge.ProfileStoreError):
        runtime.start_game("azhvielle")
    assert storage.values[bridge._BROWSER_PROFILE_KEY] == "not a profile envelope"


def test_bridge_starts_the_canonical_headless_runtime():
    runtime = bridge.BrowserRuntime()

    view = runtime.start_game()

    assert view["screen"] == OverworldScreen.MAIN.value
    assert view["contextual_route_option"]["action"] == "enter_encounter"
    assert runtime._session.game_state is runtime._game
    assert runtime._session._save_port is None


def test_browser_items_menu_is_available_with_empty_inventory():
    runtime = bridge.BrowserRuntime()
    main = runtime.start_game("branoc")
    items_option = next(
        option for option in main["options"]
        if option["action"] == OverworldAction.ITEMS.value
    )

    assert items_option["enabled"] is True
    assert main["inventory"] is None

    terminal_action = TerminalOverworldInputTranslator().translate_choice(
        runtime._session.current_view(),
        "i",
    )
    items = runtime.submit(
        {"kind": "overworld_action", "action": OverworldAction.ITEMS.value}
    )

    assert terminal_action == ChooseOverworldAction(OverworldAction.ITEMS)
    assert items["screen"] == OverworldScreen.ITEMS.value
    assert items["inventory"]["items"] == []
    assert any(
        option["action"] == OverworldAction.USE.value
        and option["enabled"] is False
        for option in items["options"]
    )


def test_browser_items_menu_stays_available_without_usable_items():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    runtime._game.party_state.add_shared_items({"grade_i_metal": 1})

    main = runtime.current_view()
    items_option = next(
        option for option in main["options"]
        if option["action"] == OverworldAction.ITEMS.value
    )
    items = runtime.submit(
        {"kind": "overworld_action", "action": OverworldAction.ITEMS.value}
    )
    selected = runtime.submit(
        {
            "kind": "overworld_item",
            "selection_key": "shared-item:grade_i_metal",
        }
    )

    assert items_option["enabled"] is True
    assert items["screen"] == OverworldScreen.ITEMS.value
    assert selected["inventory"]["items"][0]["overworld_use_enabled"] is False
    assert not next(
        option for option in selected["options"]
        if option["action"] == OverworldAction.USE.value
    )["enabled"]


def test_browser_shortcut_h01b_starts_branoc_at_the_floor_one_hub():
    runtime = bridge.BrowserRuntime()

    view = runtime.load_scenario("  h01b  ")

    assert view["screen"] == OverworldScreen.HUB.value
    assert runtime._game.player_state.character.profile.drifter_id == "branoc"
    assert runtime._game.party_state.phase is DungeonPhase.HUB
    assert runtime._game.party_state.tutorial_complete is False
    assert runtime._game.party_state.shared_gold == 75
    assert runtime._game.party_state.companions == ()


def test_browser_shortcut_f01ba_starts_after_branoc_and_azhvielle_clear_floor_one():
    runtime = bridge.BrowserRuntime()

    view = runtime.load_scenario("F01BA")

    assert view["screen"] == OverworldScreen.HUB.value
    assert runtime._game.player_state.character.profile.drifter_id == "branoc"
    assert tuple(
        member.character.profile.drifter_id
        for member in runtime._game.party_state.companions
    ) == ("azhvielle",)
    assert runtime._game.party_state.phase is DungeonPhase.HUB
    assert runtime._game.party_state.tutorial_complete is True
    assert runtime._game.party_state.floor_one_cleared is True
    assert runtime._game.party_state.shared_gold == 114
    assert runtime._game.party_state.shared_items
    assert runtime._game.party_state.outing_rewards.snapshot() == {
        "experience": 0,
        "gold": 0,
        "items": {},
    }
    assert "Floor 1 is cleared" in view["adventure_text"]


def test_browser_shortcut_rejects_unknown_codes_without_replacing_the_game():
    runtime = bridge.BrowserRuntime()
    current = runtime.start_game("joruun")
    game = runtime._game

    with pytest.raises(ValueError, match="invalid shortcut code"):
        runtime.load_scenario("not-a-code")

    assert runtime._game is game
    assert runtime.current_view() == current


def test_bridge_exposes_authored_roster_and_starts_each_drifter():
    runtime = bridge.BrowserRuntime()
    roster = bridge.drifter_roster()

    assert [profile["drifter_id"] for profile in roster] == [
        "branoc",
        "azhvielle",
        "zhaivra",
        "joruun",
    ]
    assert [profile["sprite_url"] for profile in roster] == [
        "assets/drifters/branoc.png",
        "assets/drifters/azhvielle.png",
        "assets/drifters/zhaivra.png",
        "assets/drifters/joruun.png",
    ]
    assert all(profile["short_name"] and profile["combat_role"] for profile in roster)

    for profile in roster:
        view = runtime.start_game(profile["drifter_id"])
        assert view["screen"] == OverworldScreen.MAIN.value
        assert view["contextual_route_option"]["action"] == "enter_encounter"
        assert view["route_id"] == "surface"
        assert view["route_node_id"] == "surface_goblin_solo"
        assert view["lead_drifter_id"] == profile["drifter_id"]
        assert runtime._game.player_state.character.profile.drifter_id == profile["drifter_id"]
        battle = runtime.submit({"kind": "overworld_action", "action": "enter_encounter"})
        assert battle["interaction_phase"] in {
            InteractionPhase.ACTIONS.value,
            InteractionPhase.COMPLETE.value,
        }


def test_bridge_projects_and_submits_existing_semantic_inputs():
    runtime = bridge.BrowserRuntime()
    initial = runtime.start_game()

    assert json.loads(runtime.current_view_json()) == initial
    battle = runtime.submit({"kind": "overworld_action", "action": "enter_encounter"})

    assert battle["interaction_phase"] in {
        InteractionPhase.ACTIONS.value,
        InteractionPhase.COMPLETE.value,
    }
    assert runtime._session.active_battle is not None


def test_browser_battle_projection_exposes_canonical_route_actor_and_action_ids(
    monkeypatch,
):
    monkeypatch.setattr(randomness, "randint", lambda start, _end: start)
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    runtime.start_game("branoc")

    runtime.submit({"kind": "overworld_action", "action": "enter_encounter"})
    eligibility = runtime.combat_eligibility()

    assert eligibility["route_id"] == "surface"
    assert eligibility["route_node_id"] == "surface_goblin_solo"
    assert eligibility["encounter_id"] == "surface_goblin_solo"

    drifter = next(
        item for item in eligibility["combatants"] if item["side"] == "drifter"
    )
    enemy = next(
        item for item in eligibility["combatants"] if item["side"] == "enemy"
    )
    assert drifter["content_id"] == "branoc"
    assert drifter["instance_id"] == f'{eligibility["battle_id"]}:drifter:1'
    assert enemy["content_id"] == "goblin"
    assert enemy["instance_id"] == f'{eligibility["battle_id"]}:enemy:1'

    offer = next(
        item
        for item in eligibility["offers"]
        if item["enabled"]
        and item["intent"]["action"] == "move"
        and item["intent"]["move_key"] == "Crestgrave Reaping"
        and item["intent"]["target_instance_id"] == enemy["instance_id"]
    )
    assert offer["move_content_id"] == "branoc_starting_crestgrave_reaping"
    move_offers = [
        item for item in eligibility["offers"]
        if item["intent"]["action"] == "move"
    ]
    assert move_offers
    assert all("resource_type" in item for item in move_offers)
    assert {item["resource_type"] for item in move_offers} >= {"none", "super"}

    submitted = runtime.submit_battle_intent(
        dict(offer["intent"], kind="battle_intent")
    )
    assert submitted["accepted"] is True
    action = next(
        event
        for event in submitted["result_batch"]["events"]
        if event["action_key"] == "Crestgrave Reaping"
    )
    assert action["actor_instance_id"] == drifter["instance_id"]
    assert action["action_content_id"] == "branoc_starting_crestgrave_reaping"


def test_browser_bridge_exposes_automatic_opening_batch_without_read_side_effects(
    monkeypatch,
):
    randint_calls = []

    def enemy_first_randint(start, end):
        randint_calls.append((start, end))
        return 2 if len(randint_calls) == 1 and (start, end) == (1, 2) else start

    monkeypatch.setattr(randomness, "randint", enemy_first_randint)
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    runtime.start_game("branoc")
    runtime.submit({"kind": "overworld_action", "action": "enter_encounter"})
    battle = runtime._session.active_battle
    session = runtime._session
    rng_calls_before_reads = tuple(randint_calls)

    def capture_state_fingerprint():
        return tuple(
            None
            if state is None
            else (state[0], state[1], tuple(state[2]), state[3])
            for state in (
                battle._result_capture_state,
                getattr(battle, "_opening_result_capture_state", None),
            )
        )

    battle_state_before_reads = (
        battle.player_state.health.current,
        tuple(enemy.health.current for enemy in battle.enemies),
        capture_state_fingerprint(),
        tuple(battle.presentation_session.entries),
        session._battle_settlement_pending,
    )
    settlement_calls = []
    settle = session.settle_completed_battle

    def count_settlement(*args, **kwargs):
        settlement_calls.append((args, kwargs))
        return settle(*args, **kwargs)

    monkeypatch.setattr(session, "settle_completed_battle", count_settlement)

    first = runtime.combat_result_batch()
    second = runtime.combat_result_batch()

    assert first == second
    batch = first
    assert batch["batch_id"].startswith(batch["battle_id"] + ":result:")
    assert batch["action_revision"] == 0
    assert [event["event_type"] for event in batch["events"]] == [
        "encounter_start",
        "initiative",
        "damage",
    ]
    assert batch["events"][2]["actor_instance_id"].endswith(":enemy:1")
    assert batch["events"][2]["target_instance_id"].endswith(":drifter:1")
    assert batch["events"][2]["damage"] > 0
    assert tuple(randint_calls) == rng_calls_before_reads
    assert (
        battle.player_state.health.current,
        tuple(enemy.health.current for enemy in battle.enemies),
        capture_state_fingerprint(),
        tuple(battle.presentation_session.entries),
        session._battle_settlement_pending,
    ) == battle_state_before_reads
    assert settlement_calls == []


def test_bridge_projection_recursively_serializes_combat_outcomes():
    entry = BattleLogEntry(
        BattleEventType.DAMAGE,
        outcomes=(CombatOutcome(CombatOutcomeType.BREAK_APPLIED),),
    )

    assert bridge._project(entry)["outcomes"] == [
        {
            "outcome_type": "break_applied",
            "amount": 0,
            "target": "target",
            "charge_count": None,
        }
    ]


def test_browser_expedition_clock_query_is_read_only_at_completion_boundary():
    now = datetime(2026, 11, 11, 12, 20, tzinfo=timezone.utc)
    started_at = now - timedelta(minutes=20)
    started_at_text = started_at.isoformat().replace("+00:00", "Z")
    game = completed_hub_game()
    expedition = ExpeditionState()
    expedition.install_assignment({
        "assignment_id": "00000000-0000-4000-8000-000000000678",
        "outing_floor_id": "floor_one",
        "destination_floor_id": "floor_three",
        "category": "training",
        "report_content_id": None,
        "frozen_outcome": None,
        "expedition_drifter_ids": ["branoc", "azhvielle"],
        "started_at_utc": started_at_text,
        "last_observed_at_utc": started_at_text,
        "completed_at_utc": None,
    })
    game._expedition_state = expedition
    runtime = bridge.BrowserRuntime()
    runtime._game = game
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
        now_factory=lambda: now,
    )

    class CompletedBattle:
        is_complete = True

    completed_battle = CompletedBattle()
    runtime._session._active_battle = completed_battle
    before = expedition.snapshot()

    clock = runtime.current_expedition_clock_text()

    assert clock == "complete; settles when the outing ends"
    assert expedition.snapshot() == before
    assert runtime._session.active_battle is completed_battle


def test_bridge_maps_floor_two_helper_command_to_exact_drifter():
    command = bridge._command_to_input(
        {"kind": "floor_two_boss_helper", "drifter_id": "joruun"}
    )

    assert command == ChooseFloorTwoBossHelper("joruun")


def test_bridge_keeps_hub_services_on_their_vendor_screens():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    assert game.party_state.arrive_at_hub(game.player_state)
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
    )

    hub = runtime.current_view()
    assert {option["action"] for option in hub["options"]} >= {
        "vendors",
        "hub_inventory",
    }

    vendors = runtime.submit(
        {"kind": "overworld_action", "action": "vendors"}
    )
    assert vendors["screen"] == OverworldScreen.VENDORS.value
    assert {option["action"] for option in vendors["options"]} == {
        "merchant",
        "blacksmith",
        "enchanter",
        "alchemist",
        "back",
    }

    merchant = runtime.submit(
        {"kind": "overworld_action", "action": "merchant"}
    )
    assert merchant["screen"] == OverworldScreen.MERCHANT.value
    assert merchant["merchant"] is None
    assert merchant["hub_economy"]["recipes"] == []
    assert all(not item["carryable"] for item in merchant["hub_economy"]["items"])

    runtime.submit({"kind": "overworld_action", "action": "back"})
    blacksmith = runtime.submit(
        {"kind": "overworld_action", "action": "blacksmith"}
    )
    assert blacksmith["screen"] == OverworldScreen.BLACKSMITH.value
    assert blacksmith["hub_economy"] is not None
    assert blacksmith["merchant"] is not None

    runtime.submit({"kind": "overworld_action", "action": "back"})
    enchanter = runtime.submit(
        {"kind": "overworld_action", "action": "enchanter"}
    )
    assert enchanter["screen"] == OverworldScreen.ENCHANTER.value
    assert enchanter["hub_economy"] is None
    assert enchanter["merchant"] is None
    assert enchanter["equipment"] is not None

    runtime.submit({"kind": "overworld_action", "action": "back"})
    alchemist = runtime.submit(
        {"kind": "overworld_action", "action": "alchemist"}
    )
    assert alchemist["screen"] == OverworldScreen.ALCHEMIST.value
    assert alchemist["merchant"] is None
    assert alchemist["hub_economy"]["items"]
    assert alchemist["hub_economy"]["recipes"]

    runtime.submit({"kind": "overworld_action", "action": "back"})
    runtime.submit({"kind": "overworld_action", "action": "back"})
    inventory = runtime.submit(
        {"kind": "overworld_action", "action": "hub_inventory"}
    )
    assert inventory["screen"] == OverworldScreen.HUB_INVENTORY.value
    assert inventory["hub_economy"]["recipes"] == []
    assert any(item["carryable"] for item in inventory["hub_economy"]["items"])
    assert all(not item["shop_stocked"] for item in inventory["hub_economy"]["items"])

    runtime.submit({"kind": "overworld_action", "action": "back"})
    runtime.submit({"kind": "overworld_action", "action": "character"})
    equipment = runtime.submit(
        {"kind": "overworld_action", "action": "equipment"}
    )
    assert equipment["screen"] == OverworldScreen.EQUIPMENT.value
    assert equipment["equipment"] is not None
    assert equipment["merchant"] is None
    assert equipment["hub_economy"] is None


def test_bridge_preserves_vendor_quantity_buyback_and_component_targeting():
    assert bridge._command_to_input(
        {
            "kind": "hub_supply",
            "operation": "buy",
            "item_id": "medicinal_herb",
            "quantity": 2,
            "expected_transaction_sequence": 7,
        }
    ) == ChooseHubSupplyAction("buy", "medicinal_herb", 7, 2)
    assert bridge._command_to_input(
        {
            "kind": "hub_buyback",
            "sale_id": "sale_8",
            "quantity": 3,
            "expected_transaction_sequence": 9,
        }
    ) == ChooseHubBuyback("sale_8", 3, 9)
    assert bridge._command_to_input(
        {
            "kind": "blacksmith_install_component",
            "target_drifter_id": "azhvielle",
            "component_id": "unbound_spear_head",
            "expected_transaction_sequence": 4,
        }
    ) == ChooseBlacksmithInstallComponent(
        "azhvielle",
        "unbound_spear_head",
        4,
    )


def test_bridge_projects_and_submits_blacksmith_weapon_actions():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    assert game.party_state.arrive_at_hub(game.player_state)
    game.party_state.add_shared_items(
        {"grade_i_metal": 1, "goblin_scrap": 1}
    )
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )

    runtime.submit({"kind": "overworld_action", "action": "vendors"})
    merchant = runtime.submit(
        {"kind": "overworld_action", "action": "blacksmith"}
    )

    assert merchant["screen"] == OverworldScreen.BLACKSMITH.value
    assert merchant["merchant"]["selected_target_id"] == "branoc"
    assert merchant["merchant"]["weapon_name"] == "Sunder-Spire"
    assert len(merchant["merchant"]["slots"]) == 4
    assert merchant["merchant"]["slots"][0]["can_improve"] is True

    improved = runtime.submit(
        {
            "kind": "merchant_improve",
            "target_drifter_id": "branoc",
            "slot_id": "blade_guard",
        }
    )

    assert 1 <= improved["merchant"]["slots"][0]["progress"] <= 5
    assert improved["merchant"]["crafting_experience"] == 20
    dismantled = runtime.submit(
        {
            "kind": "merchant_dismantle",
            "target_drifter_id": "branoc",
            "item_id": "goblin_scrap",
            "expected_transaction_sequence": 1,
        }
    )
    assert all(
        material["quantity"] >= 0
        for material in dismantled["merchant"]["materials"]
    )
    committed = runtime._session.game_state
    assert committed.party_state.shared_items.get("goblin_scrap", 0) == 0
    assert committed.party_state.crafting_experience == 20


def test_bridge_exposes_and_submits_tier_v_for_the_exact_target():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    assert game.party_state.arrive_at_hub(game.player_state)
    game.party_state.add_crafting_experience(990)
    for slot_id in game.player_state.signature_weapon_state.slot_progress:
        game.player_state.signature_weapon_state.set_slot_progress(slot_id, 100)
    costs = {
        "grade_iv_metal": 12,
        "grade_iv_fiber": 12,
        "grade_iv_timber": 12,
        "grade_iv_cores": 12,
    }
    game.party_state.add_shared_items(costs)
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )

    runtime.submit({"kind": "overworld_action", "action": "vendors"})
    merchant = runtime.submit({"kind": "overworld_action", "action": "blacksmith"})
    tier_v_view = merchant["merchant"]["tier_v"]
    assert tier_v_view["can_attempt"] is True
    assert tier_v_view["success_chance_percent"] == 20
    attempted = runtime.submit(
        {"kind": "merchant_tier_v", "target_drifter_id": "branoc"}
    )

    assert attempted["screen"] == OverworldScreen.BLACKSMITH.value
    assert attempted["merchant"]["tier_v"]["completed"] in (True, False)
    assert game.party_state.shared_items == costs
    assert runtime._session.game_state.party_state.shared_items == {}


def test_bridge_crafts_and_installs_component_for_the_selected_drifter():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    assert game.party_state.arrive_at_hub(game.player_state)
    game.party_state.add_shared_items({"grade_i_metal": 1})
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )

    runtime.submit({"kind": "overworld_action", "action": "vendors"})
    merchant = runtime.submit(
        {"kind": "overworld_action", "action": "blacksmith"}
    )
    assert merchant["merchant"]["component_recipes"][0]["can_craft"] is True
    crafted = runtime.submit(
        {
            "kind": "merchant_craft_component",
            "target_drifter_id": "branoc",
            "component_id": "sunder_spire_blade_reinforced",
        }
    )
    assert "Crafted and installed Reinforced Blade and Guard" in crafted["notice"]
    assert all(
        recipe["component_id"] != "sunder_spire_blade_reinforced"
        for recipe in crafted["merchant"]["component_recipes"]
    )
    committed = runtime._session.game_state
    assert committed.player_state.signature_weapon_state.components["blade_guard"] == (
        "sunder_spire_blade_reinforced"
    )
    assert committed.party_state.hub_economy["component_stacks"] == {
        "sunder_spire_blade": 1
    }
    assert committed.party_state.shared_items.get("grade_i_metal", 0) == 0
    assert committed.party_state.crafting_experience == 10

    runtime.submit({"kind": "overworld_action", "action": "back"})
    runtime.submit({"kind": "overworld_action", "action": "back"})
    runtime.submit({"kind": "overworld_action", "action": "character"})
    weapon = runtime.submit(
        {"kind": "overworld_action", "action": "weapon"}
    )
    assert weapon["weapon"]["components"][0]["installed_component_id"] == (
        "sunder_spire_blade_reinforced"
    )
    assert runtime._session.game_state.player_state.combat_moves[0].power == 11
    assert runtime._session.game_state.player_state.combat_moves[0].accuracy == 90


def test_bridge_disables_locked_grade_recipe_and_rejects_direct_submission():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    assert game.party_state.arrive_at_hub(game.player_state)
    game.party_state.add_shared_items({"grade_ii_metal": 2})
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )
    view = runtime.submit({"kind": "overworld_action", "action": "vendors"})
    view = runtime.submit({"kind": "overworld_action", "action": "blacksmith"})
    component_id = "m8_sunder_spire_blade_reinforced_grade_ii"
    recipe = next(
        recipe
        for recipe in view["merchant"]["component_recipes"]
        if recipe["component_id"] == component_id
    )
    before = runtime._session.game_state.snapshot()

    assert recipe["can_craft"] is False
    assert recipe["blocked_reason"] == "requires_floor_two_cleared"
    rejected = runtime.submit(
        {
            "kind": "merchant_craft_component",
            "target_drifter_id": "branoc",
            "component_id": component_id,
        }
    )

    assert "not available" in rejected["notice"].lower()
    assert runtime._session.game_state.snapshot() == before
    assert runtime._session.game_state.party_state.crafting_experience == 0


def test_bridge_rejects_the_removed_inventory_component_install_command():
    with pytest.raises(ValueError, match="unknown browser command"):
        bridge._command_to_input(
            {
                "kind": "weapon_component",
                "target_drifter_id": "branoc",
                "slot_id": "blade_guard",
                "component_id": "sunder_spire_blade_reinforced",
            }
        )


@pytest.mark.parametrize(
    ("command", "expected"),
    (
        (
            {
                "kind": "equipment_instance",
                "instance_id": "00000000-0000-4000-8000-000000000881",
            },
            ChooseEquipmentInstance,
        ),
        (
            {
                "kind": "equipment_action",
                "target_drifter_id": "azhvielle",
                "equipment_instance_id": "00000000-0000-4000-8000-000000000881",
                "operation": "equip",
            },
            ChooseEquipmentAction,
        ),
        (
            {"kind": "equipment_confirmation", "confirmed": False},
            ChooseEquipmentConfirmation,
        ),
    ),
)
def test_equipment_commands_map_to_exact_semantic_inputs(command, expected):
    assert isinstance(bridge._command_to_input(command), expected)


@pytest.mark.parametrize(
    ("command", "expected"),
    (
        (
            {
                "kind": "expedition_plan",
                "destination_floor_id": "floor_three",
                "category": "material",
            },
            ChooseExpeditionPlan("floor_three", "material"),
        ),
        (
            {
                "kind": "expedition_report",
                "report_id": "00000000-0000-4000-8000-000000000666",
            },
            ChooseExpeditionReport("00000000-0000-4000-8000-000000000666"),
        ),
    ),
)
def test_expedition_commands_map_to_exact_semantic_inputs(command, expected):
    assert bridge._command_to_input(command) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    (
        ({"kind": "region", "region_id": "region_1"}, ChooseRegion("region_1")),
        (
            {"kind": "destination", "destination_id": "floor_one"},
            ChooseDestination("floor_one"),
        ),
    ),
)
def test_region_commands_map_to_exact_semantic_inputs(command, expected):
    assert bridge._command_to_input(command) == expected


def test_browser_equipment_action_targets_exact_selected_drifter():
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    game = completed_hub_game()
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000883",
        definition_id="field_helm",
        source_id="browser_equipment_reward",
        secured=True,
        stat_bonuses={"constitution": 2},
    )
    game.party_state.add_equipment_instance(armor)
    bridge._activate_session(runtime, game, "branoc")

    character = runtime.submit(
        {"kind": "overworld_action", "action": "character"}
    )
    equipment = runtime.submit(
        {"kind": "overworld_action", "action": "equipment"}
    )
    assert equipment["equipment"]["selected_target_id"] == "branoc"
    assert equipment["equipment"]["instances"][0]["instance_id"] == armor.instance_id

    selected_target = runtime.submit(
        {"kind": "character_target", "drifter_id": "azhvielle"}
    )
    assert selected_target["equipment"]["selected_target_id"] == "azhvielle"

    equipped = runtime.submit(
        {
            "kind": "equipment_action",
            "target_drifter_id": "azhvielle",
            "equipment_instance_id": armor.instance_id,
            "operation": "equip",
        }
    )
    assert equipped["notice"] == "Equipment assigned to the selected Drifter."

    updated = runtime._session.game_state
    assert updated.member_for_drifter_id("azhvielle").equipped_equipment_ids["helm"] == armor.instance_id
    assert updated.member_for_drifter_id("branoc").equipped_equipment_ids["helm"] is None


def test_browser_equipment_can_target_benched_drifter_at_safe_rest():
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    game = three_member_hub_game()
    enter_floor_one_rest(game)
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000884",
        definition_id="field_helm",
        source_id="browser_safe_rest_equipment_reward",
        secured=True,
        stat_bonuses={"constitution": 2},
    )
    game.party_state.add_equipment_instance(armor)
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )

    runtime.submit({"kind": "overworld_action", "action": "character"})
    equipment = runtime.submit(
        {"kind": "overworld_action", "action": "equipment"}
    )
    assert tuple(
        target["drifter_id"] for target in equipment["equipment"]["targets"]
    ) == ("branoc", "azhvielle", "joruun")

    selected = runtime.submit(
        {"kind": "character_target", "drifter_id": "joruun"}
    )
    assert selected["equipment"]["selected_target_id"] == "joruun"
    runtime.submit(
        {"kind": "equipment_instance", "instance_id": armor.instance_id}
    )
    equipped = runtime.submit(
        {
            "kind": "equipment_action",
            "target_drifter_id": "joruun",
            "equipment_instance_id": armor.instance_id,
            "operation": "equip",
        }
    )

    assert equipped["notice"] == "Equipment assigned to the selected Drifter."
    assert runtime._session.game_state.member_for_drifter_id(
        "joruun"
    ).equipped_equipment_ids["helm"] == armor.instance_id


def test_bridge_exposes_shared_loot_in_items_and_item_inspection():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    assert game.party_state.arrive_at_hub(game.player_state)
    game.party_state.add_shared_items({"goblin_scrap": 3})
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
    )

    items = runtime.submit({"kind": "overworld_action", "action": "items"})
    assert items["screen"] == OverworldScreen.ITEMS.value
    scrap = next(
        item for item in items["inventory"]["items"]
        if item["display_name"] == "Goblin Scrap"
    )
    assert scrap["quantity"] == 3

    selected = runtime.submit(
        {"kind": "overworld_item", "selection_key": scrap["selection_key"]}
    )
    assert selected["inventory"]["selected_item_key"] == scrap["selection_key"]
    inspected = runtime.submit(
        {"kind": "overworld_action", "action": "inspect"}
    )
    assert inspected["screen"] == OverworldScreen.ITEM_INSPECT.value
    assert inspected["inventory"]["inspected_item"]["display_name"] == "Goblin Scrap"
    assert inspected["inventory"]["inspected_item"]["quantity"] == 3


@pytest.mark.parametrize("route", ROUTE_SPECS, ids=lambda route: route.route_id)
def test_pyodide_bridge_exposes_authoritative_route_map_and_inspection(route):
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    runtime._game.overworld_state.begin_route(route.route_id)
    before = runtime._game.snapshot()

    initial = runtime.current_view()
    assert any(
        item["action"] == OverworldAction.MAP.value and item["enabled"]
        for item in initial["options"]
    )

    route_map = runtime.submit(
        {"kind": "overworld_action", "action": OverworldAction.MAP.value}
    )
    assert route_map["screen"] == OverworldScreen.MAP.value
    assert tuple(
        node["display_label"] for node in route_map["route_map"]["nodes"]
    ) == tuple(node.display_label for node in route.nodes)
    assert route_map["route_map"]["nodes"][0]["state"] == "current"
    assert any(
        item["action"] == OverworldAction.INSPECT.value and item["enabled"]
        for item in route_map["options"]
    )

    inspection = runtime.submit(
        {"kind": "overworld_action", "action": OverworldAction.INSPECT.value}
    )
    assert inspection["screen"] == OverworldScreen.MAP_INSPECT.value
    assert inspection["encounter_inspection"]["encounter_label"] == route.nodes[0].display_label
    assert inspection["encounter_inspection"]["composition"]
    assert inspection["encounter_inspection"]["boss"] is (
        route.nodes[0].kind.value == "boss"
    )
    assert runtime._game.snapshot() == before

    returned = runtime.submit(
        {"kind": "overworld_action", "action": OverworldAction.BACK.value}
    )
    assert returned["screen"] == OverworldScreen.MAP.value
    assert runtime._game.snapshot() == before


def test_browser_healing_potion_uses_an_explicit_active_target_outside_combat():
    runtime = bridge.BrowserRuntime()
    game = completed_hub_game()
    party = game.party_state
    party.add_shared_items({"healing_potion": 1})
    assert party.load_carried_supplies({"healing_potion": 1})
    party.start_floor_one_run()
    game.overworld_state.begin_route("floor_one")
    for node in get_route_spec("floor_one").nodes[1:]:
        game.overworld_state.advance_to(node.node_id)
        if node.kind.value == "rest":
            break
    target = game.member_for_drifter_id("azhvielle")
    target.health.take_damage(25)
    bridge._activate_session(runtime, game, "branoc")

    rest = runtime.current_view()
    assert rest["screen"] == OverworldScreen.REST.value
    items = runtime.submit({"kind": "overworld_action", "action": "items"})
    assert items["screen"] == OverworldScreen.ITEMS.value
    assert any(
        item["selection_key"] == "carried-item:healing_potion"
        and item["location_label"] == "Carried Pack"
        for item in items["inventory"]["items"]
    )
    runtime.submit(
        {
            "kind": "overworld_item",
            "selection_key": "carried-item:healing_potion",
        }
    )
    targets = runtime.submit({"kind": "overworld_action", "action": "use"})
    assert targets["screen"] == OverworldScreen.HEALING_TARGETS.value
    assert [item["drifter_id"] for item in targets["healing_targets"]] == [
        "azhvielle"
    ]

    healed = runtime.submit(
        {"kind": "overworld_healing_target", "drifter_id": "azhvielle"}
    )

    assert healed["screen"] == OverworldScreen.ITEMS.value
    assert target.health.current == target.health.maximum
    assert party.carried_items == {}


def test_bridge_command_decoder_returns_existing_input_types():
    cases = (
        ({"kind": "overworld_action", "action": "enter_encounter"}, ChooseOverworldAction),
        ({"kind": "overworld_item", "selection_key": "shared-item:goblin_scrap"}, ChooseOverworldItem),
        (
            {"kind": "overworld_healing_target", "drifter_id": "azhvielle"},
            ChooseOverworldHealingTarget,
        ),
        (
            {"kind": "active_pair", "drifter_ids": ["joruun", "azhvielle"]},
            ChooseActivePair,
        ),
        (
            {"kind": "discovery_searcher", "drifter_id": "branoc"},
            ChooseDiscoverySearcher,
        ),
        (
            {"kind": "discovery_target", "drifter_id": "azhvielle"},
            ChooseDiscoveryTarget,
        ),
        (
            {
                "kind": "companion",
                "drifter_id": "azhvielle",
                "event_id": "floor_one_d2_recruitment",
            },
            ChooseCompanion,
        ),
        ({"kind": "stat_increase", "stat_name": "strength"}, ChoosePermanentStatIncrease),
        (
            {
                "kind": "advancement_purchase",
                "drifter_id": "azhvielle",
                "skill_id": "azhvielle_active_01",
            },
            ChooseAdvancementPurchase,
        ),
        (
            {
                "kind": "advancement_equip",
                "drifter_id": "azhvielle",
                "move_id": "azhvielle_move_01",
                "slot": 2,
            },
            ChooseAdvancementEquip,
        ),
        ({"kind": "merchant_target", "drifter_id": "branoc"}, ChooseMerchantTarget),
        (
            {
                "kind": "merchant_improve",
                "target_drifter_id": "branoc",
                "slot_id": "blade_guard",
            },
            ChooseMerchantImprove,
        ),
        (
            {
                "kind": "merchant_dismantle",
                "target_drifter_id": "branoc",
                "item_id": "goblin_scrap",
            },
            ChooseMerchantDismantle,
        ),
        (
            {
                "kind": "merchant_craft_component",
                "target_drifter_id": "branoc",
                "component_id": "sunder_spire_blade_reinforced",
            },
            ChooseMerchantCraftComponent,
        ),
        (
            {"kind": "weapon_target", "drifter_id": "azhvielle"},
            ChooseWeaponTarget,
        ),
        ({"kind": "action", "intent": "attack"}, ChooseAction),
        ({"kind": "move", "key": "slash"}, ChooseMove),
        ({"kind": "target", "target_id": "enemy-1"}, ChooseTarget),
        ({"kind": "healing_target", "target_id": "drifter_azhvielle"}, ChooseHealingTarget),
    )

    for command, expected_type in cases:
        assert isinstance(bridge._command_to_input(command), expected_type)


def test_browser_projects_and_submits_an_exact_recruited_pair():
    runtime = bridge.BrowserRuntime()
    game = three_member_hub_game()
    bridge._activate_session(runtime, game, "branoc")

    hub = runtime.current_view()
    assert any(option["action"] == "select_party" for option in hub["options"])

    selection = runtime.submit(
        {"kind": "overworld_action", "action": "select_party"}
    )
    assert selection["screen"] == OverworldScreen.PARTY_SELECTION.value
    assert len(selection["active_party_choices"]) == 6
    assert selection["active_drifter_ids"] == ["branoc", "azhvielle"]

    updated = runtime.submit(
        {"kind": "active_pair", "drifter_ids": ["joruun", "azhvielle"]}
    )
    assert updated["screen"] == OverworldScreen.HUB.value
    assert game.party_state.active_drifter_ids == ("joruun", "azhvielle")


def test_browser_bridge_searches_and_claims_for_exact_active_drifter():
    game = three_member_hub_game()
    branoc_hp = game.member_for_drifter_id("branoc").health.maximum
    azhvielle_hp = game.member_for_drifter_id("azhvielle").health.maximum
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.start_floor_two_run(run_id_factory=lambda: "browser-discovery") == 100
    game.overworld_state.begin_route("floor_two")
    route = get_route_spec("floor_two")
    for node in route.nodes[1:11]:
        current = get_route_spec("floor_two").nodes[
            tuple(item.node_id for item in route.nodes).index(
                game.overworld_state.current_route_node_id
            )
        ]
        if current.kind.value == "rest":
            game.overworld_state.record_resolved_rest_node(current.node_id)
        game.overworld_state.advance_to(node.node_id)

    runtime = bridge.BrowserRuntime()
    runtime._game = game
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
        run_event_rng=FirstRollRng(),
    )

    rest = runtime.current_view()
    assert any(option["action"] == "search_site" for option in rest["options"])
    searchers = runtime.submit(
        {"kind": "overworld_action", "action": "search_site"}
    )
    assert searchers["screen"] == "discovery_searchers"
    assert [choice["drifter_id"] for choice in searchers["discovery_choices"]] == [
        "branoc",
        "azhvielle",
    ]

    rejected = runtime.submit(
        {"kind": "discovery_searcher", "drifter_id": "joruun"}
    )
    assert rejected["screen"] == "discovery_searchers"
    assert rejected["notice"] == "Only an active Drifter can search this site."

    found = runtime.submit(
        {"kind": "discovery_searcher", "drifter_id": "branoc"}
    )
    assert found["screen"] == "discovery_targets"
    confirmation = runtime.submit(
        {"kind": "discovery_target", "drifter_id": "azhvielle"}
    )
    assert confirmation["screen"] == "discovery_confirmation"
    claimed = runtime.submit(
        {"kind": "overworld_action", "action": "confirm"}
    )

    assert claimed["screen"] == OverworldScreen.REST.value
    committed_game = runtime._session.game_state
    assert committed_game.world_state.permanent_discovery_claims == (
        "ancient_well_floor2_01",
    )
    assert (
        committed_game.member_for_drifter_id("azhvielle").health.maximum
        == azhvielle_hp + 5
    )
    assert committed_game.member_for_drifter_id("branoc").health.maximum == branoc_hp


def test_bridge_projects_authoritative_hub_party_battle_and_extraction_flow():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    route = get_route_spec("surface")
    entrance = route.nodes[-1]
    for node in route.nodes[:-1]:
        if node.encounter_id is not None:
            game.world_state.mark_encounter_defeated(node.encounter_id)
    game.player_state.add_gold(75)
    rests = tuple(
        node.node_id for node in route.nodes[:-1] if node.kind.value == "rest"
    )
    game._overworld_state = OverworldState.from_snapshot(
        {
            "current_route_node_id": entrance.node_id,
            "surface_route_begun": True,
            "dungeon_entrance_reached": True,
            "route_complete": True,
            "resolved_rest_node_ids": list(rests),
            "current_contextual_route_phase": "none",
        }
    )
    assert game.party_state.arrive_at_hub(game.player_state)
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )

    hub = runtime.current_view()
    assert hub["screen"] == OverworldScreen.HUB.value
    assert runtime.submit(
        {"kind": "overworld_action", "action": "recruit_companion"}
    )["screen"] == OverworldScreen.COMPANION_SELECTION.value
    ready = runtime.submit(
        {
            "kind": "companion",
            "drifter_id": "azhvielle",
            "event_id": "floor_one_d2_recruitment",
        }
    )
    assert ready["notice"] is None, ready
    assert ready["screen"] == OverworldScreen.PARTY_READY.value
    battle = runtime.submit({"kind": "overworld_action", "action": "ready"})

    assert battle["interaction_phase"] == InteractionPhase.ACTIONS.value
    assert tuple(member["target_id"] for member in battle["party_members"]) == (
        "drifter_branoc",
        "drifter_azhvielle",
    )
    assert len(battle["enemies"]) == 3
    for enemy in runtime._session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    completed = runtime.submit({"kind": "action", "intent": "defend"})
    assert completed["interaction_phase"] == InteractionPhase.COMPLETE.value

    extraction = runtime.current_view()
    assert extraction["screen"] == "extraction"
    assert extraction["outing_rewards"] == {
        "experience": 120,
        "gold": 9,
        "items": [
            {"item_id": "goblin_scrap", "quantity": 3, "display_name": "Goblin Scrap"}
        ],
    }
    returned = runtime.submit(
        {"kind": "overworld_action", "action": "return_to_hub"}
    )
    assert returned["screen"] == OverworldScreen.HUB.value
    assert game.party_state.phase is DungeonPhase.HUB
    assert game.party_state.shared_gold == 19
    assert tuple(member.character.profile.drifter_id for member in game.party_state.companions) == (
        "azhvielle",
    )


def test_bridge_tutorial_defeat_keeps_recruitment_and_returns_to_ready_party():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    route = get_route_spec("surface")
    entrance = route.nodes[-1]
    for node in route.nodes[:-1]:
        if node.encounter_id is not None:
            game.world_state.mark_encounter_defeated(node.encounter_id)
    game.player_state.add_gold(75)
    rests = tuple(
        node.node_id for node in route.nodes[:-1] if node.kind.value == "rest"
    )
    game._overworld_state = OverworldState.from_snapshot(
        {
            "current_route_node_id": entrance.node_id,
            "surface_route_begun": True,
            "dungeon_entrance_reached": True,
            "route_complete": True,
            "resolved_rest_node_ids": list(rests),
            "current_contextual_route_phase": "none",
        }
    )
    assert game.party_state.arrive_at_hub(game.player_state)
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
    )
    runtime.submit({"kind": "overworld_action", "action": "recruit_companion"})
    runtime.submit(
        {
            "kind": "companion",
            "drifter_id": "azhvielle",
            "event_id": "floor_one_d2_recruitment",
        }
    )
    battle_view = runtime.submit({"kind": "overworld_action", "action": "ready"})
    assert battle_view["interaction_phase"] == InteractionPhase.ACTIONS.value
    for member in (game.player_state, *game.party_state.companions):
        member.health.take_damage(member.health.maximum)
    runtime._session.active_battle._finish("enemy")

    runtime.submit({"kind": "back"})
    returned = runtime.current_view()

    assert returned["screen"] == OverworldScreen.PARTY_READY.value
    assert game.party_state.phase is DungeonPhase.PARTY_READY
    assert tuple(
        member.character.profile.drifter_id for member in game.party_state.companions
    ) == ("azhvielle",)
    assert game.player_state.health.current == game.player_state.health.maximum
    assert game.party_state.companions[0].health.current == game.party_state.companions[0].health.maximum


def test_bridge_spends_growth_points_from_the_authoritative_skills_view():
    runtime = bridge.BrowserRuntime()
    runtime.start_game()
    runtime._game.player_state.gain_experience(100)

    character = runtime.submit({"kind": "overworld_action", "action": "character"})
    assert character["screen"] == OverworldScreen.CHARACTER.value
    assert [option["action"] for option in character["options"]] == [
        "skills",
        "weapon",
        "equipment",
        "back",
    ]

    skills = runtime.submit({"kind": "overworld_action", "action": "skills"})
    strength = next(row for row in skills["skills"]["stats"] if row["stat_name"] == "strength")
    assert skills["screen"] == OverworldScreen.SKILLS.value
    assert skills["skills"]["growth_points_available"] == 3
    assert strength["value"] == 15
    assert strength["increase_enabled"] is True

    updated = runtime.submit({"kind": "stat_increase", "stat_name": "strength"})
    strength = next(row for row in updated["skills"]["stats"] if row["stat_name"] == "strength")
    assert updated["screen"] == OverworldScreen.SKILLS.value
    assert updated["skills"]["growth_points_available"] == 2
    assert strength["value"] == 16


def test_bridge_purchases_and_equips_advancement_for_the_exact_selected_drifter():
    runtime = bridge.BrowserRuntime()
    game = completed_hub_game()
    azhvielle = game.member_for_drifter_id("azhvielle")
    azhvielle.gain_experience(1000)
    bridge._activate_session(runtime, game, "branoc")

    runtime.submit({"kind": "overworld_action", "action": "character"})
    skills = runtime.submit({"kind": "overworld_action", "action": "skills"})
    skills = runtime.submit(
        {"kind": "character_target", "drifter_id": "azhvielle"}
    )
    initial_gp = skills["skills"]["growth_points_available"]

    rejected = runtime.submit(
        {
            "kind": "advancement_purchase",
            "drifter_id": "branoc",
            "skill_id": "azhvielle_a01",
        }
    )
    assert "not available" in rejected["notice"]
    assert azhvielle.purchased_active_skill_ids == ()
    assert azhvielle.growth_points == initial_gp

    purchased = runtime.submit(
        {
            "kind": "advancement_purchase",
            "drifter_id": "azhvielle",
            "skill_id": "azhvielle_a01",
        }
    )
    assert purchased["skills"]["selected_target_id"] == "azhvielle"
    assert azhvielle.purchased_active_skill_ids == ("azhvielle_a01",)
    equipped = runtime.submit(
        {
            "kind": "advancement_equip",
            "drifter_id": "azhvielle",
            "move_id": "azhvielle_a01",
            "slot": 0,
        }
    )
    assert equipped["skills"]["loadout"][0]["move"]["move_id"] == "azhvielle_a01"
    assert game.member_for_drifter_id("branoc").purchased_active_skill_ids == ()


def test_bridge_completes_floor_one_through_semantic_actions():
    runtime = bridge.BrowserRuntime()
    runtime.start_game("branoc")
    game = runtime._game
    surface = get_route_spec("surface")
    for node in surface.nodes[:-1]:
        if node.encounter_id is not None:
            game.world_state.mark_encounter_defeated(node.encounter_id)
    game.player_state.add_gold(75)
    surface_rests = tuple(
        node.node_id for node in surface.nodes[:-1] if node.kind.value == "rest"
    )
    game._overworld_state = OverworldState.from_snapshot(
        {
            "current_route_node_id": surface.nodes[-1].node_id,
            "surface_route_begun": True,
            "dungeon_entrance_reached": True,
            "route_complete": True,
            "resolved_rest_node_ids": list(surface_rests),
            "current_contextual_route_phase": "none",
        }
    )
    assert game.party_state.arrive_at_hub(game.player_state)
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=QualificationSavePort(),
    )
    runtime.submit({"kind": "overworld_action", "action": "recruit_companion"})
    runtime.submit(
        {
            "kind": "companion",
            "drifter_id": "azhvielle",
            "event_id": "floor_one_d2_recruitment",
        }
    )
    runtime.submit({"kind": "overworld_action", "action": "ready"})
    for enemy in runtime._session.active_battle.enemies:
        enemy.health.take_damage(enemy.health.current)
    runtime.submit({"kind": "action", "intent": "defend"})
    assert runtime.current_view()["screen"] == OverworldScreen.EXTRACTION.value
    runtime.submit({"kind": "overworld_action", "action": "return_to_hub"})
    surface_history = game.world_state.defeated_encounters

    floor_one_save_start = len(runtime._session._save_port.saved_states)
    warning = runtime.submit(
        {"kind": "overworld_action", "action": "start_floor_one"}
    )
    assert warning["screen"] == OverworldScreen.FLOOR_ONE_WARNING.value
    assert "Death means returning to the Hub" in warning["adventure_text"]
    view = runtime.submit({"kind": "overworld_action", "action": "set_out"})
    floor_route = get_route_spec("floor_one")
    assert tuple(
        enemy.archetype_id for enemy in runtime._session.active_battle.enemies
    ) == ("goblin", "cave_skitterer")
    completed_battles = 0
    recovered_at_midway = False
    skipped_pre_boss_rest = False

    for node in floor_route.nodes:
        if node.kind.value == "rest":
            view = runtime.current_view()
            assert view["screen"] == OverworldScreen.REST.value
            if node.node_id == "floor_one_midway_rest":
                actions = [option["action"] for option in view["options"]]
                assert actions == ["rest", "save", "character", "items", "extract"]
                view = runtime.submit(
                    {"kind": "overworld_action", "action": "rest"}
                )
                assert view["screen"] == OverworldScreen.REST.value
                assert runtime._game.overworld_state.current_route_node_id == node.node_id
                assert node.node_id not in runtime._game.overworld_state.resolved_rest_node_ids
                assert "extract" in [option["action"] for option in view["options"]]
                recovered_at_midway = True
                view = runtime.submit(
                    {"kind": "overworld_action", "action": "skip_rest"}
                )
            else:
                view = runtime.submit(
                    {"kind": "overworld_action", "action": "skip_rest"}
                )
                skipped_pre_boss_rest = True
            assert view["screen"] == OverworldScreen.MAIN.value
            continue

        if completed_battles:
            view = runtime.current_view()
            assert view["contextual_route_option"]["action"] == "enter_encounter"
            view = runtime.submit(
                {"kind": "overworld_action", "action": "enter_encounter"}
            )
        battle = runtime._session.active_battle
        assert battle.encounter_label == node.display_label
        assert tuple(enemy.archetype_id for enemy in battle.enemies) == (
            get_encounter_spec(node.encounter_id).enemy_archetype_ids
        )
        for enemy in battle.enemies:
            enemy.health.take_damage(enemy.health.current)
        runtime.submit({"kind": "action", "intent": "defend"})
        completed_battles += 1
        view = runtime.current_view()
        if completed_battles < 10:
            expected_screen = (
                OverworldScreen.REST.value
                if completed_battles in {5, 9}
                else OverworldScreen.MAIN.value
            )
            assert view["screen"] == expected_screen
        else:
            assert view["screen"] == OverworldScreen.HUB.value

    assert completed_battles == 10
    assert recovered_at_midway and skipped_pre_boss_rest
    assert game.party_state.floor_one_cleared is True
    assert game.party_state.shared_gold == 123
    assert game.party_state.outing_rewards.experience == 0
    assert game.party_state.outing_rewards.gold == 0
    assert game.world_state.defeated_encounters == surface_history
    assert game.overworld_state.current_route_node_id == "surface_dungeon_entrance"
    saved_states = runtime._session._save_port.saved_states
    saved_route_nodes = {
        state.overworld_state.current_route_node_id
        for state in saved_states
        if state.overworld_state.active_route_id == "floor_one"
    }
    persisted_checkpoints = {floor_route.nodes[0].node_id} | {
        get_route_successor_id(node.node_id)
        for node in floor_route.nodes
        if node.encounter_id is not None and node.kind.value != "boss"
    }
    assert persisted_checkpoints.issubset(saved_route_nodes)
    fallbacks = [
        state
        for state in saved_states[floor_one_save_start:-1]
        if state.party_state.phase is DungeonPhase.HUB
    ]
    assert len(fallbacks) == 2
    for fallback in fallbacks:
        assert fallback is not game
        assert fallback.party_state.phase is DungeonPhase.HUB
        assert fallback.overworld_state.current_route_node_id == "surface_dungeon_entrance"
        assert fallback.party_state.outing_rewards.experience == 0
        assert fallback.party_state.outing_rewards.gold == 0
    assert saved_states[-1].snapshot() == game.snapshot()
    for member in (game.player_state, *game.party_state.companions):
        assert member.health.current == member.health.maximum
        assert member.mana_resource.current == member.mana_resource.maximum


def test_browser_bridge_recovers_completed_battle_save_without_resubmission():
    class FailOnceSavePort:
        def __init__(self):
            self.fail_next_save = False
            self.save_attempts = []
            self.saved_states = []

        def inspect(self):
            return SaveLoadResult(SaveLoadStatus.MISSING)

        def load(self):
            return SaveLoadResult(SaveLoadStatus.MISSING)

        def save(self, state):
            self.save_attempts.append(state)
            if self.fail_next_save:
                self.fail_next_save = False
                return SaveLoadResult(SaveLoadStatus.INVALID)
            self.saved_states.append(state)
            return SaveLoadResult(SaveLoadStatus.SAVED)

    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    game = enter_floor_one_rest(completed_hub_game())
    save = FailOnceSavePort()
    runtime._game = game
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=save,
    )
    runtime.submit({"kind": "overworld_action", "action": "skip_rest"})
    runtime.submit({"kind": "overworld_action", "action": "enter_encounter"})
    for member in game.active_party_members:
        member.health.take_damage(member.health.current)
    runtime._session.active_battle._finish("enemy")
    save.fail_next_save = True

    pending = runtime.submit({"kind": "action", "intent": "defend"})
    assert pending["interaction_phase"] == "complete"
    assert pending["settlement_pending"] is True
    attempts_before_query = len(save.save_attempts)
    successful_saves_before_query = len(save.saved_states)

    assert json.loads(runtime.current_view_json())["settlement_pending"] is True
    assert len(save.save_attempts) == attempts_before_query
    recovered = runtime.recover_battle_settlement()

    assert recovered["screen"] == OverworldScreen.HUB.value
    assert len(save.save_attempts) == attempts_before_query + 1
    assert len(save.saved_states) == successful_saves_before_query + 1
    assert save.saved_states[-1].party_state.phase is DungeonPhase.HUB
    with pytest.raises(RuntimeError, match="pending battle settlement"):
        runtime.recover_battle_settlement()


def test_browser_bridge_projects_and_submits_revision_bound_combat_intents():
    runtime = bridge.BrowserRuntime(storage=MemoryBrowserStorage())
    game = completed_hub_game()
    save_port = QualificationSavePort()
    runtime._game = game
    runtime._session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
        save_port=save_port,
    )

    runtime.submit({"kind": "overworld_action", "action": "start_floor_one"})
    runtime.submit({"kind": "overworld_action", "action": "set_out"})
    eligibility = runtime.combat_eligibility()
    assert eligibility["action_opportunity"] is True
    assert eligibility["actor_instance_id"]
    assert (
        eligibility["initiative"]["current_actor_instance_id"]
        == eligibility["actor_instance_id"]
    )
    assert eligibility["combatant_states"]
    offer = next(
        offer
        for offer in eligibility["offers"]
        if offer["enabled"]
        and offer["intent"]["action"] == "move"
        and offer["intent"]["target_instance_id"].endswith(":enemy:1")
    )
    intent = offer["intent"]
    stale = dict(intent, expected_revision=intent["expected_revision"] - 1)
    save_count = len(save_port.saved_states)

    rejected = runtime.submit_battle_intent(
        dict(stale, kind="battle_intent")
    )

    assert rejected["accepted"] is False
    assert rejected["rejection_reason"] == "stale_revision"
    assert runtime.combat_eligibility() == eligibility
    assert len(save_port.saved_states) == save_count

    accepted = runtime.submit_battle_intent(
        dict(intent, kind="battle_intent")
    )

    assert accepted["accepted"] is True
    assert accepted["view"]["interaction_phase"]
    assert accepted["result_batch"]["events"]
    updated_eligibility = runtime.combat_eligibility()
    assert updated_eligibility["initiative"]["current_actor_instance_id"]
    assert updated_eligibility["combatant_states"]
    assert updated_eligibility["revision"] > eligibility["revision"]
    assert len(save_port.saved_states) == save_count


def test_bridge_rejects_unknown_commands_and_restart_rebuilds_the_runtime():
    runtime = bridge.BrowserRuntime()
    runtime.start_game()
    first_game = runtime._game

    with pytest.raises(ValueError, match="unknown browser command"):
        runtime.submit({"kind": "teleport"})

    restarted = runtime.restart_game()

    assert restarted["screen"] == OverworldScreen.MAIN.value
    assert runtime._game is not first_game
    assert runtime._session.active_battle is None
    assert runtime.current_view()["screen"] == OverworldScreen.MAIN.value


def test_bridge_projection_contains_no_browser_owned_gameplay_state():
    source = BRIDGE_PATH.read_text()

    assert "class GameState" not in source
    assert "class OverworldSession" not in source
    assert "damage" not in source
    assert "reward" not in source
    assert "route_complete =" not in source
