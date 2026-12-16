import copy
from dataclasses import replace

import pytest

from app.content.catalog import (
    create_drifter,
    create_enemy_state,
    get_drifter_spec,
    get_route_spec,
)
from app.combat.battle import Battle
from app.content.route_spec import RouteNodeKind
from app.game.game_state import GameState
from app.snapshot import STATE_SCHEMA_VERSION
from app.game.weapon_progression import WeaponProgressionService
from app.game.overworld_equipment_workflow import EquipmentWorkflow
from app.game.overworld_hub_workflow import HubWorkflow
from tests.content_test_support import FIRST_SURFACE_NODE_ID, SECOND_SURFACE_NODE_ID
from app.game.overworld_state import ContextualRoutePhase
from tests.persistence_test_support import make_test_save_port
from app.items.equipment import EquipmentInstance
from app.items.armor_modifier import ArmorModifierInstance
from app.player.character_run_state import (
    CharacterRunCheckpoint,
    FIRE_INFUSION_REQUIREMENTS,
    InfusionKind,
    PreparedPayloadId,
    RunItemId,
)
from app.player.player_state import PlayerState
from app.player.scaling import secured_xp_bonus_bps_from_intuition
from app.presentation.overworld_models import OverworldAction, OverworldScreen
from app.presentation.overworld_presenter import OverworldPresenter
from app.ui.overworld_ui import (
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseCharacterTarget,
    ChooseBlacksmithInstallComponent,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
    ChooseEquipmentInstance,
    ChooseMerchantCraftComponent,
    ChooseMerchantTarget,
    ChooseOverworldAction,
    ChooseOverworldItem,
    ChooseOverworldHealingTarget,
    ChooseHubSupplyAction,
    ChooseHubBuyback,
    ChooseAlchemyRecipe,
    ChoosePermanentStatIncrease,
    EquipmentOperation,
)
from app.ui.terminal_overworld_ui import TerminalOverworldUI
from app.game.overworld_session import OverworldSession, OverworldSessionResult
from tests.game_test_support import (
    completed_hub_game,
    enter_floor_one_rest,
    hub_game,
    recruited_pair_game,
    three_member_hub_game,
)
from tests.game_test_support import advance_surface_to as move_to_authored_rest


class ScriptedUI:
    def __init__(self, inputs):
        self.inputs = list(inputs)
        self.views = []

    def render(self, view):
        self.views.append(view)

    def read_input(self, view):
        if not self.inputs:
            raise AssertionError("the session requested unexpected input")
        return self.inputs.pop(0)


class BattleHarness:
    def __init__(self, winners, mutations=()):
        self.winners = list(winners)
        self.mutations = list(mutations)
        self.instances = []

    def factory(self, player_state, enemy, *, ui, encounter_label=None, **battle_options):
        index = len(self.instances)
        harness = self

        class FakeBattle:
            def __init__(self):
                self.player_state = player_state
                self.enemies = tuple(enemy)
                self.enemy = self.enemies
                self.ui = ui
                self.encounter_label = encounter_label
                self.battle_options = dict(battle_options)
                self._complete = False

            @property
            def is_complete(self):
                return self._complete

            @property
            def winner(self):
                return harness.winners[index]

            def initialize(self):
                if self._complete:
                    return None
                if index < len(harness.mutations):
                    harness.mutations[index](self.player_state)
                if harness.winners[index] == "player":
                    for enemy in self.enemies:
                        enemy.alive = False
                self._complete = True
                return None

            def current_view(self):
                return None

            def submit(self, _battle_input):
                return self.current_view()

        battle = FakeBattle()
        self.instances.append(battle)
        return battle


class EnemyFactory:
    def __init__(self):
        self.calls = []
        self.enemies = []

    def __call__(self, archetype_id, *, tier):
        enemy = StubEnemy()
        self.calls.append((archetype_id, tier))
        self.enemies.append(enemy)
        return enemy


class StubEnemy:
    def __init__(self):
        self.alive = True

    def is_alive(self):
        return self.alive


class BattleUIFactory:
    def __init__(self):
        self.instances = []

    def __call__(self):
        instance = object()
        self.instances.append(instance)
        return instance


def run_session(game, inputs, winners=(), mutations=(), save_port=None):
    ui = ScriptedUI(inputs)
    battles = BattleHarness(winners, mutations)
    enemies = EnemyFactory()
    battle_uis = BattleUIFactory()
    session = OverworldSession(
        game,
        ui=ui,
        battle_factory=battles.factory,
        enemy_factory=enemies,
        battle_ui_factory=battle_uis,
        save_port=save_port,
    )
    result = session.run()
    return result, ui, battles, enemies, battle_uis


def make_step_session(game, *, save_port=None):
    return OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=save_port,
    )


def open_vendor(session, action=OverworldAction.BLACKSMITH):
    session.submit(ChooseOverworldAction(OverworldAction.VENDORS))
    return session.submit(ChooseOverworldAction(action))


def test_skills_session_purchases_and_equips_for_the_selected_drifter_only():
    game = completed_hub_game()
    branoc = game.member_for_drifter_id("branoc")
    azhvielle = game.member_for_drifter_id("azhvielle")
    branoc.gain_experience(1000)
    azhvielle.gain_experience(1000)
    branoc_gp = branoc.growth_points
    session = make_step_session(game)

    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    session.submit(ChooseOverworldAction(OverworldAction.SKILLS))
    session.submit(ChooseCharacterTarget("azhvielle"))
    rejected = session.submit(
        ChooseAdvancementPurchase("branoc", "branoc_p01")
    )
    assert "That skill is not available" in rejected.notice
    assert branoc.purchased_passive_skill_ids == ()
    assert branoc.growth_points == branoc_gp

    session.submit(ChooseAdvancementPurchase("azhvielle", "azhvielle_p01"))
    session.submit(ChooseAdvancementPurchase("azhvielle", "azhvielle_a01"))
    session.submit(
        ChooseAdvancementEquip("azhvielle", "azhvielle_a01", slot=2)
    )

    view = session.current_view()
    assert view.skills.selected_target_id == "azhvielle"
    assert azhvielle.purchased_passive_skill_ids == ("azhvielle_p01",)
    assert azhvielle.purchased_active_skill_ids == ("azhvielle_a01",)
    assert azhvielle.equipped_normal_move_ids[2] == "azhvielle_a01"
    assert branoc.purchased_passive_skill_ids == ()
    assert branoc.growth_points == branoc_gp


def test_terminal_advancement_purchase_save_reload_and_respec_journey(tmp_path):
    game = completed_hub_game()
    azhvielle = game.member_for_drifter_id("azhvielle")
    azhvielle.gain_experience(1000)
    original_growth_points = azhvielle.growth_points
    original_loadout = azhvielle.equipped_normal_move_ids
    original_weapon = azhvielle.signature_weapon_state.snapshot()
    save_port = make_test_save_port(tmp_path / "terminal-advancement.json")
    commands = iter(
        (
            "c", "s", "t2", "p1", "p6", "e 5 3",
            "b", "b", "o", "s", "l", "y",
            "c", "s", "t2", "r", "y",
            "b", "b", "o", "q", "y",
        )
    )
    rendered_lines = []
    ui = TerminalOverworldUI(
        input_func=lambda _prompt: next(commands),
        output_func=rendered_lines.append,
        interactive=False,
    )
    session = OverworldSession(
        game,
        ui=ui,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        battle_ui_factory=lambda: None,
        save_port=save_port,
    )

    result = session.run()

    assert result is OverworldSessionResult.QUIT
    restored = session.game_state.member_for_drifter_id("azhvielle")
    assert restored.purchased_passive_skill_ids == ()
    assert restored.purchased_active_skill_ids == ()
    assert restored.equipped_normal_move_ids == original_loadout
    assert restored.growth_points == original_growth_points
    assert restored.respec_count == 1
    assert restored.signature_weapon_state.snapshot() == original_weapon
    rendered_text = "\n".join(rendered_lines)
    assert "ADVANCEMENT SKILLS" in rendered_text
    assert "Witchlight Bolt" in rendered_text
    assert "RESPEC PREVIEW" in rendered_text
    assert "Game saved." in rendered_text


def test_skills_session_previews_cancels_and_persists_confirmed_respec(tmp_path):
    game = completed_hub_game()
    branoc = game.member_for_drifter_id("branoc")
    branoc.gain_experience(1000)
    branoc.purchase_advancement("branoc_p01")
    branoc.purchase_advancement("branoc_a01")
    branoc.increase_permanent_stat("strength")
    before = game.snapshot()
    port = make_test_save_port(tmp_path / "skills-respec.json")
    session = OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=port,
    )

    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    skills = session.submit(ChooseOverworldAction(OverworldAction.SKILLS))
    assert skills.skills.respec_available is True
    session.submit(ChooseOverworldAction(OverworldAction.RESPEC))
    preview = session.current_view()

    assert preview.screen is OverworldScreen.RESPEC_CONFIRMATION
    assert preview.respec_preview.growth_points_refunded == 6
    assert preview.respec_preview.resulting_growth_points == (
        branoc.growth_points + 6
    )
    assert preview.respec_preview.removed_stat_points == (("strength", 1),)
    assert set(preview.respec_preview.removed_skills) == {
        "branoc_p01",
        "branoc_a01",
    }
    session.submit(ChooseOverworldAction(OverworldAction.CANCEL))
    assert session.game_state.snapshot() == before
    assert session.current_view().screen is OverworldScreen.SKILLS

    session.submit(ChooseOverworldAction(OverworldAction.RESPEC))
    result = session.submit(ChooseOverworldAction(OverworldAction.CONFIRM))
    assert result.screen is OverworldScreen.SKILLS
    restored = session.game_state.member_for_drifter_id("branoc")
    assert restored.growth_points == branoc.growth_points + 6
    assert restored.stats.strength == get_drifter_spec("branoc").stats.strength
    assert restored.purchased_passive_skill_ids == ()
    assert restored.purchased_active_skill_ids == ()
    assert restored.respec_count == 1
    loaded = port.load()
    assert loaded.game_state.member_for_drifter_id("branoc").respec_count == 1


def test_merchant_commands_buy_load_and_alchemize_through_session(tmp_path):
    game = completed_hub_game()
    game.party_state.add_shared_gold(2)
    session = make_step_session(
        game,
        save_port=make_test_save_port(tmp_path / "merchant-session-flow.json"),
    )
    session.submit(ChooseOverworldAction("vendors"))
    session.submit(ChooseOverworldAction("merchant"))

    session.submit(ChooseHubSupplyAction("buy", "healing_potion"))
    assert session.game_state.party_state.shared_gold == 0
    assert session.game_state.party_state.shared_items == {"healing_potion": 1}

    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction("hub_inventory"))
    session.submit(ChooseHubSupplyAction("load", "healing_potion"))
    assert session.game_state.party_state.shared_items == {}
    assert session.game_state.party_state.carried_items == {"healing_potion": 1}

    session.game_state.party_state.add_shared_items(
        {"medicinal_herb": 1, "clean_water": 1}
    )
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction("vendors"))
    session.submit(ChooseOverworldAction("alchemist"))
    alchemist_view = session.current_view()
    session.submit(
        ChooseAlchemyRecipe(
            "healing_potion",
            expected_transaction_sequence=alchemist_view.hub_transaction_sequence,
        )
    )
    assert session.game_state.party_state.shared_items == {"healing_potion": 1}
    assert session.game_state.party_state.carried_items == {"healing_potion": 1}
    assert session.game_state.party_state.crafting_experience == 0


def test_vendor_navigation_routes_to_each_specialist_and_back():
    session = make_step_session(completed_hub_game())

    vendors = session.submit(ChooseOverworldAction("vendors"))
    assert vendors.screen is OverworldScreen.VENDORS
    assert [option.action.value for option in vendors.options] == [
        "merchant",
        "blacksmith",
        "enchanter",
        "alchemist",
        "back",
    ]

    for action, expected_screen in (
        ("merchant", OverworldScreen.MERCHANT),
        ("blacksmith", OverworldScreen.BLACKSMITH),
        ("enchanter", OverworldScreen.ENCHANTER),
        ("alchemist", OverworldScreen.ALCHEMIST),
    ):
        session.submit(ChooseOverworldAction("vendors"))
        view = session.submit(ChooseOverworldAction(action))
        assert view.screen is expected_screen
        assert session.submit(ChooseOverworldAction("back")).screen is OverworldScreen.VENDORS


def test_blacksmith_purchase_install_and_displaced_component_save_atomically(tmp_path):
    game = completed_hub_game()
    initial_gold = game.party_state.shared_gold
    game.party_state.add_shared_gold(100)
    save_port = make_test_save_port(tmp_path / "blacksmith-component-flow.json")
    session = make_step_session(game, save_port=save_port)
    view = open_vendor(session)
    weapon = session.game_state.player_state.signature_weapon_state
    slot_id, starter_id = next(iter(weapon.components.items()))
    component_id = "sunder_spire_blade_reinforced"

    other_target = next(
        target.drifter_id
        for target in view.merchant.targets
        if target.drifter_id != "branoc"
    )
    session.submit(ChooseMerchantTarget(other_target))
    rejected = session.submit(
        ChooseBlacksmithInstallComponent("branoc", component_id, 0)
    )
    assert rejected.notice == "That weapon improvement is not available."
    assert session.game_state.party_state.hub_economy["component_stacks"] == {}
    session.submit(ChooseMerchantTarget("branoc"))

    session.submit(ChooseHubSupplyAction("buy", component_id, 0, 1))
    assert session.game_state.party_state.hub_economy[
        "component_stacks"
    ] == {component_id: 1}
    assert session.game_state.party_state.shared_gold == initial_gold + 80

    installed = session.submit(
        ChooseBlacksmithInstallComponent(
            "branoc", component_id, expected_transaction_sequence=1
        )
    )
    assert installed.screen is OverworldScreen.BLACKSMITH
    assert session.game_state.player_state.signature_weapon_state.components[
        slot_id
    ] == component_id
    assert session.game_state.party_state.hub_economy["component_stacks"] == {
        starter_id: 1
    }
    assert save_port.load().game_state.party_state.hub_economy[
        "component_stacks"
    ] == {starter_id: 1}
    assert view.merchant.selected_target_id == "branoc"


def test_hub_transactions_use_domain_operations_not_rendered_rows(tmp_path):
    game = completed_hub_game()
    game.party_state.add_shared_gold(20)
    save_port = make_test_save_port(tmp_path / "hub-operation-without-rows.json")
    session = make_step_session(game, save_port=save_port)
    view = open_vendor(session, OverworldAction.MERCHANT)
    view = replace(view, hub_economy=replace(view.hub_economy, items=()))

    result = HubWorkflow().perform_economy_action(
        game,
        view,
        ChooseHubSupplyAction("buy", "healing_potion", 0, 1),
        save_port=save_port,
    )

    assert result.game_state.party_state.shared_items == {"healing_potion": 1}
    assert result.game_state.party_state.shared_gold == game.party_state.shared_gold - 12
    assert result.game_state.party_state.hub_economy_state.transaction_sequence == 1


def test_blacksmith_operations_use_exact_ids_not_rendered_eligibility_lists(tmp_path):
    game = completed_hub_game()
    game.party_state.add_shared_items({"grade_i_metal": 1})
    save_port = make_test_save_port(tmp_path / "blacksmith-operation-without-rows.json")
    session = make_step_session(game, save_port=save_port)
    view = open_vendor(session, OverworldAction.BLACKSMITH)
    view = session.submit(ChooseMerchantTarget("azhvielle"))
    view = replace(
        view,
        merchant=replace(view.merchant, component_recipes=()),
    )

    result = HubWorkflow().perform_blacksmith_action(
        game,
        view,
        ChooseMerchantCraftComponent(
            "branoc", "sunder_spire_blade_reinforced", 0
        ),
        save_port=save_port,
    )

    assert result.game_state.player_state.signature_weapon_state.components[
        "blade_guard"
    ] == "sunder_spire_blade_reinforced"
    assert result.game_state.party_state.shared_items.get("grade_i_metal", 0) == 0
    assert result.game_state.party_state.hub_economy_state.transaction_sequence == 1


def test_equipment_actions_use_exact_instance_and_authoritative_target_rules(tmp_path):
    game = completed_hub_game()
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000899",
        definition_id="field_helm",
        source_id="o6_operation_test",
        secured=True,
        stat_bonuses={"constitution": 1},
    )
    game.party_state.add_equipment_instance(armor)
    save_port = make_test_save_port(tmp_path / "equipment-operation-without-actions.json")
    session = make_step_session(game, save_port=save_port)
    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    view = session.submit(ChooseOverworldAction(OverworldAction.EQUIPMENT))
    view = session.submit(ChooseCharacterTarget("azhvielle"))
    view = replace(view, equipment=replace(view.equipment, actions=()))

    result = EquipmentWorkflow().perform_action(
        game,
        view,
        ChooseEquipmentAction(
            "branoc", armor.instance_id, EquipmentOperation.EQUIP
        ),
        save_port=save_port,
    )

    assert result.game_state.member_for_drifter_id(
        "branoc"
    ).equipped_equipment_ids["helm"] == armor.instance_id
    assert result.game_state.member_for_drifter_id(
        "azhvielle"
    ).equipped_equipment_ids["helm"] is None


def test_alchemist_partial_buyback_persists_and_stale_retry_cannot_duplicate(tmp_path):
    game = completed_hub_game()
    initial_gold = game.party_state.shared_gold
    game.party_state.add_shared_items({"medicinal_herb": 3})
    save_port = make_test_save_port(tmp_path / "alchemist-buyback-flow.json")
    session = make_step_session(game, save_port=save_port)
    open_vendor(session, OverworldAction.ALCHEMIST)

    session.submit(ChooseHubSupplyAction("sell", "medicinal_herb", 0, 2))
    sale = session.current_view().hub_economy.buybacks[0]
    assert sale.remaining_quantity == 2
    assert session.game_state.party_state.shared_gold == initial_gold + 4
    assert session.game_state.party_state.shared_items["medicinal_herb"] == 1

    session.submit(ChooseHubBuyback(sale.sale_id, 1, 1))
    partial = session.current_view().hub_economy.buybacks[0]
    assert partial.remaining_quantity == 1
    assert session.game_state.party_state.shared_gold == initial_gold + 2
    assert session.game_state.party_state.shared_items["medicinal_herb"] == 2

    session.submit(ChooseHubBuyback(sale.sale_id, 1, 2))
    assert session.current_view().hub_economy.buybacks == ()
    assert session.game_state.party_state.shared_gold == initial_gold
    assert session.game_state.party_state.shared_items["medicinal_herb"] == 3
    committed = session.game_state.party_state.snapshot()

    session.submit(ChooseHubBuyback(sale.sale_id, 1, 2))
    assert session.game_state.party_state.snapshot() == committed
    assert save_port.load().game_state.party_state.shared_items[
        "medicinal_herb"
    ] == 3


def test_vendor_navigation_is_rejected_outside_the_hub_without_state_change():
    game = completed_hub_game()
    enter_floor_one_rest(game)
    session = make_step_session(game)
    before = game.snapshot()

    view = session.submit(ChooseOverworldAction("blacksmith"))

    assert view.screen is OverworldScreen.REST
    assert view.notice == "That option is not available."
    assert game.snapshot() == before


def test_merchant_stale_or_wrong_screen_commands_do_not_mutate():
    game = completed_hub_game()
    session = make_step_session(game)
    before = game.party_state.snapshot()

    session.submit(ChooseHubSupplyAction("buy", "healing_potion"))
    assert game.party_state.snapshot() == before
    session.submit(ChooseOverworldAction("vendors"))
    session.submit(ChooseOverworldAction("merchant"))
    session.submit(ChooseHubSupplyAction("load", "healing_potion"))
    assert game.party_state.snapshot() == before
    session.submit(ChooseAlchemyRecipe("healing_potion"))
    assert game.party_state.snapshot() == before

    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction("hub_inventory"))
    session.submit(ChooseHubSupplyAction("buy", "healing_potion"))
    assert game.party_state.snapshot() == before


def test_carried_healing_potion_can_be_used_for_selected_drifter_at_rest():
    game = completed_hub_game()
    party = game.party_state
    party.add_shared_items({"healing_potion": 1})
    assert party.load_carried_supplies({"healing_potion": 1})
    party.start_floor_one_run()
    game.overworld_state.begin_route("floor_one")
    route = get_route_spec("floor_one")
    for node in route.nodes[1:]:
        game.overworld_state.advance_to(node.node_id)
        if node.kind is RouteNodeKind.REST:
            break

    target = game.member_for_drifter_id("azhvielle")
    target.health.take_damage(31)
    session = make_step_session(game)

    rest = session.current_view()
    assert rest.screen is OverworldScreen.REST
    items_view = session.submit(
        ChooseOverworldAction(OverworldAction.ITEMS)
    )
    potion = next(
        item for item in items_view.inventory.items
        if item.selection_key == "carried-item:healing_potion"
    )
    assert potion.overworld_use_enabled
    items_view = session.submit(ChooseOverworldItem(potion.selection_key))
    assert next(
        option for option in items_view.options
        if option.action is OverworldAction.USE
    ).enabled

    targets_view = session.submit(ChooseOverworldAction(OverworldAction.USE))
    assert targets_view.screen is OverworldScreen.HEALING_TARGETS
    assert [target.drifter_id for target in targets_view.healing_targets] == [
        "azhvielle"
    ]

    result = session.submit(ChooseOverworldHealingTarget("azhvielle"))
    assert result.screen is OverworldScreen.ITEMS
    assert target.health.current == target.health.maximum
    assert party.carried_items == {}
    assert party.phase.value == "outing"
    assert result.inventory.items == ()
    assert not next(
        option for option in result.options
        if option.action is OverworldAction.USE
    ).enabled

    rest_again = session.submit(ChooseOverworldAction(OverworldAction.BACK))
    assert rest_again.screen is OverworldScreen.REST
    items_again = session.submit(ChooseOverworldAction(OverworldAction.ITEMS))
    assert items_again.screen is OverworldScreen.ITEMS
    assert items_again.inventory.items == ()


def test_stale_overworld_healing_target_does_not_consume_carried_potion():
    game = completed_hub_game()
    party = game.party_state
    party.add_shared_items({"healing_potion": 1})
    assert party.load_carried_supplies({"healing_potion": 1})
    party.start_floor_one_run()
    game.overworld_state.begin_route("floor_one")
    for node in get_route_spec("floor_one").nodes[1:]:
        game.overworld_state.advance_to(node.node_id)
        if node.kind is RouteNodeKind.REST:
            break
    game.member_for_drifter_id("azhvielle").health.take_damage(20)
    session = make_step_session(game)
    session.submit(ChooseOverworldAction(OverworldAction.ITEMS))
    session.submit(ChooseOverworldItem("carried-item:healing_potion"))
    session.submit(ChooseOverworldAction(OverworldAction.USE))
    before = game.snapshot()

    result = session.submit(ChooseOverworldHealingTarget("drifter_branoc"))

    assert result.screen is OverworldScreen.HEALING_TARGETS
    assert game.snapshot() == before


def quit_inputs():
    return [
        ChooseOverworldAction(OverworldAction.OPTIONS),
        ChooseOverworldAction(OverworldAction.QUIT),
        ChooseOverworldAction(OverworldAction.CONFIRM),
    ]


def move_to_woodland_rest(game):
    game.overworld_state.advance_to(SECOND_SURFACE_NODE_ID)
    game.overworld_state.advance_to(
        "surface_warrior_solo",
        contextual_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
    )
    game.overworld_state.advance_to("surface_rest_after_warrior_solo")


REST_ROUTE_CASES = (
    (
        "surface_rest_after_warrior_solo",
        "Woodland Rest",
        "surface_warrior_pair",
        "Warrior Patrol",
        (),
    ),
    (
        "surface_rest_after_shaman_pair",
        "Ritual Clearing Rest",
        "surface_elite_patrol",
        "Elite Patrol",
        ("surface_rest_after_warrior_solo",),
    ),
    (
        "surface_rest_before_goblin_lord",
        "Final Approach Rest",
        "surface_goblin_lord",
        "Goblin Lord",
        (
            "surface_rest_after_warrior_solo",
            "surface_rest_after_shaman_pair",
        ),
    ),
)




def test_rest_fully_recovers_without_changing_unrelated_player_state():
    player = PlayerState(create_drifter("zhaivra"), gold=17)
    player.gain_experience(140)
    player.increase_permanent_stat("strength")
    player.health.take_damage(23)
    player.mana_resource.spend(8)
    player.super_resource.gain(31)
    signature_weapon = player.get_equipped("weapon")
    player.inventory.add_item(signature_weapon)
    player.character_run_state.prepare_infusion(
        InfusionKind.FIRE,
        FIRE_INFUSION_REQUIREMENTS,
    )
    game = GameState(player)
    game.world_state.mark_encounter_defeated(FIRST_SURFACE_NODE_ID)
    game.world_state.mark_encounter_defeated(SECOND_SURFACE_NODE_ID)
    game.world_state.mark_encounter_defeated("surface_warrior_solo")
    move_to_woodland_rest(game)
    before = {
        "super": player.super_resource.current,
        "exp": player.exp_state.current,
        "level": player.level_state.current,
        "growth_points": player.growth_points,
        "gold": player.gold,
        "equipment": player.equipment,
        "inventory": player.inventory,
        "run_state": player.character_run_state,
        "prepared": player.character_run_state.prepared_infusion(),
    }

    result, ui, battles, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.REST),
            *quit_inputs(),
        ],
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances == []
    assert ui.views[1].screen is OverworldScreen.REST
    assert player.health.current == player.health.maximum
    assert player.mana_resource.current == player.mana_resource.maximum
    assert player.super_resource.current == before["super"]
    assert player.exp_state.current == before["exp"]
    assert player.level_state.current == before["level"]
    assert player.growth_points == before["growth_points"]
    assert player.gold == before["gold"]
    assert player.equipment == before["equipment"]
    assert player.inventory is before["inventory"]
    assert player.character_run_state is before["run_state"]
    assert player.character_run_state.prepared_infusion() is before["prepared"]
    assert game.world_state.defeated_encounters == (
        FIRST_SURFACE_NODE_ID,
        SECOND_SURFACE_NODE_ID,
        "surface_warrior_solo",
    )
    assert game.overworld_state.resolved_rest_node_ids == (
        "surface_rest_after_warrior_solo",
    )
    assert game.overworld_state.current_route_node_id == "surface_warrior_pair"
    assert ui.views[-1].adventure_text == (
        "You rest at Woodland Rest. HP and Mana are fully restored. "
        "The route continues toward Warrior Patrol."
    )


def test_skip_rest_consumes_node_without_recovery():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    player.health.take_damage(12)
    player.mana_resource.spend(4)
    game = GameState(player)
    move_to_woodland_rest(game)
    before = (player.health.current, player.mana_resource.current)

    result, ui, battles, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.SKIP_REST),
            *quit_inputs(),
        ],
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances == []
    assert (player.health.current, player.mana_resource.current) == before
    assert game.overworld_state.resolved_rest_node_ids == (
        "surface_rest_after_warrior_solo",
    )
    assert game.overworld_state.current_route_node_id == "surface_warrior_pair"
    assert ui.views[-1].adventure_text == (
        "You continue from Woodland Rest without resting. "
        "The route continues toward Warrior Patrol."
    )


@pytest.mark.parametrize(
    "rest_node_id,rest_label,successor_id,successor_label,prior_resolved",
    REST_ROUTE_CASES,
    ids=("woodland", "ritual_clearing", "final_approach"),
)
def test_each_authored_rest_recovers_only_hp_and_mana(
    rest_node_id,
    rest_label,
    successor_id,
    successor_label,
    prior_resolved,
):
    player = PlayerState(create_drifter("zhaivra"), gold=17)
    player.gain_experience(140)
    player.increase_permanent_stat("strength")
    player.health.take_damage(23)
    player.mana_resource.spend(8)
    player.super_resource.gain(31)
    signature_weapon = player.get_equipped("weapon")
    player.inventory.add_item(signature_weapon)
    player.character_run_state.prepare_infusion(
        InfusionKind.FIRE,
        FIRE_INFUSION_REQUIREMENTS,
    )
    game = GameState(player)
    move_to_authored_rest(game, rest_node_id)
    before_player = player.snapshot()
    before_world = game.world_state.snapshot()
    before_inventory = player.inventory
    before_run_state = player.character_run_state
    before_equipment = dict(player.equipment)

    result, ui, battles, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.REST),
            *quit_inputs(),
        ],
    )

    expected_player = copy.deepcopy(before_player)
    expected_player["resources"]["health"]["current"] = player.health.maximum
    expected_player["resources"]["mana"]["current"] = player.mana_resource.maximum
    assert result is OverworldSessionResult.QUIT
    assert battles.instances == []
    assert player.snapshot() == expected_player
    assert player.inventory is before_inventory
    assert player.character_run_state is before_run_state
    assert dict(player.equipment) == before_equipment
    assert game.world_state.snapshot() == before_world
    assert game.overworld_state.current_route_node_id == successor_id
    assert game.overworld_state.resolved_rest_node_ids == (
        *prior_resolved,
        rest_node_id,
    )
    assert ui.views[-1].adventure_text == (
        f"You rest at {rest_label}. HP and Mana are fully restored. "
        f"The route continues toward {successor_label}."
    )


@pytest.mark.parametrize(
    "rest_node_id,rest_label,successor_id,successor_label,prior_resolved",
    REST_ROUTE_CASES,
    ids=("woodland", "ritual_clearing", "final_approach"),
)
def test_each_authored_rest_can_be_skipped_without_other_state_changes(
    rest_node_id,
    rest_label,
    successor_id,
    successor_label,
    prior_resolved,
):
    player = PlayerState(create_drifter("branoc"), gold=17)
    player.gain_experience(40)
    player.health.take_damage(12)
    player.mana_resource.spend(4)
    player.super_resource.gain(19)
    game = GameState(player)
    move_to_authored_rest(game, rest_node_id)
    before_player = player.snapshot()
    before_world = game.world_state.snapshot()

    result, ui, battles, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.SKIP_REST),
            *quit_inputs(),
        ],
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances == []
    assert player.snapshot() == before_player
    assert game.world_state.snapshot() == before_world
    assert game.overworld_state.current_route_node_id == successor_id
    assert game.overworld_state.resolved_rest_node_ids == (
        *prior_resolved,
        rest_node_id,
    )
    assert ui.views[-1].adventure_text == (
        f"You continue from {rest_label} without resting. "
        f"The route continues toward {successor_label}."
    )


def test_real_combat_to_rest_preserves_reward_and_does_not_repeat_payout():
    player = PlayerState(create_drifter("branoc"), gold=31)
    player.exp_state.gain(19)
    player.health.take_damage(11)
    assert player.mana_resource.spend(3) is True
    game = GameState(player)
    game.overworld_state.advance_to("surface_goblin_pair")
    game.overworld_state.advance_to(
        "surface_warrior_solo",
        contextual_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
    )
    before_exp = player.exp_state.current
    before_gold = player.gold
    ui_inputs = (
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER),
        ChooseOverworldAction(OverworldAction.REST),
        ChooseOverworldAction(OverworldAction.REST),
        *quit_inputs(),
    )

    result, ui, battles, _, _ = run_session(
        game,
        ui_inputs,
        winners=("player",),
    )

    assert result is OverworldSessionResult.QUIT
    assert len(battles.instances) == 1
    assert player.exp_state.current == before_exp + 60
    assert player.gold == before_gold + 5
    assert game.world_state.defeated_encounters == ("surface_warrior_solo",)
    assert game.overworld_state.resolved_rest_node_ids == (
        "surface_rest_after_warrior_solo",
    )
    assert "Rewards: 60 EXP and 5 gold." in ui.views[1].adventure_text
    assert "Rewards:" not in ui.views[-1].adventure_text


def test_surface_session_supplies_authored_configuration_to_real_battle():
    game = GameState(PlayerState(create_drifter("branoc")))
    session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
    )

    view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )

    assert view.momentum.enabled is False
    assert session.active_battle.combat_state.enemy_damage_retained_percent == 65
    assert session.active_battle.combat_state.momentum.position == 5
    assert session.active_battle.combat_state.momentum.shift(4) == 5
    assert session.active_battle.combat_state.momentum.enabled is False


def test_surface_boss_uses_its_distinct_authored_configuration():
    game = GameState(PlayerState(create_drifter("branoc")))
    move_to_authored_rest(game, "surface_rest_before_goblin_lord")
    session = OverworldSession(
        game,
        battle_factory=Battle,
        enemy_factory=create_enemy_state,
    )
    session.submit(ChooseOverworldAction(OverworldAction.REST))
    session.submit(ChooseOverworldAction(OverworldAction.SKIP_REST))

    view = session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )

    assert view.momentum.enabled is False
    assert session.active_battle.combat_state.enemy_damage_retained_percent == 50


def test_surface_retry_reuses_node_configuration_through_session_commands():
    game = GameState(PlayerState(create_drifter("branoc")))
    battles = BattleHarness(("enemy", "enemy"))
    session = OverworldSession(
        game,
        battle_factory=battles.factory,
        enemy_factory=EnemyFactory(),
    )

    session.submit(ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER))
    session.submit(ChooseOverworldAction(OverworldAction.RETRY))

    assert len(battles.instances) == 2
    for battle in battles.instances:
        assert battle.battle_options["enemy_damage_retained_percent"] == 65
        assert battle.battle_options["momentum_enabled"] is False


def test_rest_resolution_isolated_between_independent_sessions():
    first_player = PlayerState(create_drifter("branoc"))
    second_player = PlayerState(create_drifter("branoc"))
    first_player.health.take_damage(9)
    first_player.mana_resource.spend(3)
    second_player.health.take_damage(14)
    second_player.mana_resource.spend(5)
    first_game = GameState(first_player)
    second_game = GameState(second_player)
    move_to_authored_rest(first_game, "surface_rest_after_warrior_solo")
    move_to_authored_rest(second_game, "surface_rest_after_warrior_solo")
    second_before = second_game.snapshot()

    result, _, _, _, _ = run_session(
        first_game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.REST),
            *quit_inputs(),
        ],
    )

    assert result is OverworldSessionResult.QUIT
    assert first_player.health.current == first_player.health.maximum
    assert first_player.mana_resource.current == first_player.mana_resource.maximum
    assert second_game.snapshot() == second_before
    assert second_player.health.current < second_player.health.maximum
    assert second_player.mana_resource.current < second_player.mana_resource.maximum


def test_all_resolved_rest_ids_remain_in_authored_order_in_snapshot():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.overworld_state.record_resolved_rest_node(
        "surface_rest_before_goblin_lord"
    )
    game.overworld_state.record_resolved_rest_node(
        "surface_rest_after_warrior_solo"
    )
    game.overworld_state.record_resolved_rest_node(
        "surface_rest_after_shaman_pair"
    )

    snapshot = game.snapshot()

    assert snapshot["schema_version"] == STATE_SCHEMA_VERSION
    assert snapshot["overworld"]["resolved_rest_node_ids"] == [
        "surface_rest_after_warrior_solo",
        "surface_rest_after_shaman_pair",
        "surface_rest_before_goblin_lord",
    ]


def test_surface_route_exit_arrives_at_the_dungeon_hub():
    game = GameState(PlayerState(create_drifter("branoc"), gold=75))
    move_to_authored_rest(game, "surface_rest_before_goblin_lord")
    battles = BattleHarness(("player",))
    enemies = EnemyFactory()
    session = OverworldSession(
        game,
        battle_factory=battles.factory,
        enemy_factory=enemies,
    )

    rest_view = session.submit(
        ChooseOverworldAction(OverworldAction.REST)
    )
    assert rest_view.screen is OverworldScreen.REST

    session.submit(
        ChooseOverworldAction(OverworldAction.SKIP_REST)
    )
    session.submit(
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER)
    )
    hub_view = session.current_view()

    assert hub_view.screen.value == "hub"
    assert game.party_state.phase.value == "hub"
    assert game.player_state.gold == 0
    assert game.party_state.shared_gold >= 75


def test_rest_menu_save_and_quit_cancel_preserve_unresolved_node(tmp_path):
    game = GameState(PlayerState(create_drifter("branoc")))
    move_to_woodland_rest(game)

    result, ui, _, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.MENU),
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.SAVE),
            ChooseOverworldAction(OverworldAction.QUIT),
            ChooseOverworldAction(OverworldAction.CANCEL),
            ChooseOverworldAction(OverworldAction.SKIP_REST),
            *quit_inputs(),
        ],
        save_port=make_test_save_port(tmp_path / "dungeon_drifters.json"),
    )

    assert result is OverworldSessionResult.QUIT
    assert game.overworld_state.resolved_rest_node_ids == (
        "surface_rest_after_warrior_solo",
    )
    assert [view.screen for view in ui.views[:7]] == [
        OverworldScreen.MAIN,
        OverworldScreen.REST,
        OverworldScreen.MAIN,
        OverworldScreen.REST,
        OverworldScreen.REST,
        OverworldScreen.QUIT_CONFIRMATION,
        OverworldScreen.REST,
    ]
    assert ui.views[1].options[1].enabled is True


def test_rest_quit_confirmation_does_not_recover_or_consume_node():
    player = PlayerState(create_drifter("branoc"))
    player.health.take_damage(12)
    player.mana_resource.spend(4)
    game = GameState(player)
    move_to_woodland_rest(game)
    before_resources = (player.health.current, player.mana_resource.current)

    result, ui, battles, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            ChooseOverworldAction(OverworldAction.QUIT),
            ChooseOverworldAction(OverworldAction.CONFIRM),
        ],
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances == []
    assert (player.health.current, player.mana_resource.current) == before_resources
    assert game.overworld_state.current_route_node_id == (
        "surface_rest_after_warrior_solo"
    )
    assert game.overworld_state.resolved_rest_node_ids == ()
    assert ui.views[-1].screen is OverworldScreen.QUIT_CONFIRMATION


@pytest.mark.parametrize(
    "stale_action",
    (OverworldAction.REST, OverworldAction.SKIP_REST),
)
def test_stale_rest_actions_cannot_resolve_or_recover_again(stale_action):
    player = PlayerState(create_drifter("branoc"), gold=9)
    player.health.take_damage(12)
    player.mana_resource.spend(4)
    player.super_resource.gain(19)
    player.gain_experience(40)
    game = GameState(player)
    move_to_woodland_rest(game)
    rest_node_id = game.overworld_state.current_route_node_id
    before = {
        "health": player.health.current,
        "mana": player.mana_resource.current,
        "super": player.super_resource.current,
        "exp": player.exp_state.current,
        "gold": player.gold,
        "resolved": game.overworld_state.resolved_rest_node_ids,
    }

    class StaleRestUI(ScriptedUI):
        def __init__(self):
            super().__init__(
                [
                    ChooseOverworldAction(OverworldAction.REST),
                    ChooseOverworldAction(OverworldAction.QUIT),
                    ChooseOverworldAction(OverworldAction.CONFIRM),
                ]
            )
            self.injected = False

        def read_input(self, view):
            if view.screen is OverworldScreen.REST and not self.injected:
                game.overworld_state.record_resolved_rest_node(rest_node_id)
                game.overworld_state.advance_to("surface_warrior_pair")
                self.injected = True
                return ChooseOverworldAction(stale_action)
            return super().read_input(view)

    ui = StaleRestUI()
    session = OverworldSession(
        game,
        ui=ui,
        battle_factory=BattleHarness(()).factory,
        enemy_factory=EnemyFactory(),
        battle_ui_factory=BattleUIFactory(),
    )

    result = session.run()

    assert result is OverworldSessionResult.QUIT
    assert player.health.current == before["health"]
    assert player.mana_resource.current == before["mana"]
    assert player.super_resource.current == before["super"]
    assert player.exp_state.current == before["exp"]
    assert player.gold == before["gold"]
    assert game.overworld_state.resolved_rest_node_ids == (rest_node_id,)
    assert game.overworld_state.current_route_node_id == "surface_warrior_pair"
    assert ui.views[2].notice == "That Rest is not available."
    assert ui.views[2].screen is OverworldScreen.REST


def test_rest_is_rejected_at_a_combat_node_without_mutation():
    game = GameState(PlayerState(create_drifter("branoc")))
    before = game.snapshot()

    result, ui, battles, _, _ = run_session(
        game,
        [
            ChooseOverworldAction(OverworldAction.REST),
            *quit_inputs(),
        ],
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances == []
    assert game.snapshot() == before
    assert ui.views[1].notice == "That option is not available."


def test_floor_two_rest_returns_to_rest_after_character_inspection():
    game = completed_hub_game()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.start_floor_two_run(
        run_id_factory=lambda: "character-inspection-rest"
    ) == 100
    game.overworld_state.begin_route("floor_two")
    for node in get_route_spec("floor_two").nodes[1:]:
        game.overworld_state.advance_to(node.node_id)
        if node.node_id == "floor_two_midway_rest":
            break

    session = make_step_session(game)
    assert session.current_view().screen is OverworldScreen.REST

    character = session.submit(
        ChooseOverworldAction(OverworldAction.CHARACTER)
    )
    assert character.screen is OverworldScreen.CHARACTER
    returned = session.submit(ChooseOverworldAction(OverworldAction.BACK))

    assert returned.screen is OverworldScreen.REST
    assert returned.location_label == "Midway Rest"


def test_floor_two_recovery_rest_secures_outing_armor_without_resolving_run():
    game = completed_hub_game()
    party = game.party_state
    assert party.start_floor_one_run() == 100
    assert party.complete_floor_one_boss(game.active_party_members)
    assert party.start_floor_two_run(
        run_id_factory=lambda: "armor-rest-checkpoint"
    ) == 100
    game.overworld_state.begin_route("floor_two")
    for node in get_route_spec("floor_two").nodes[1:]:
        game.overworld_state.advance_to(node.node_id)
        if node.node_id == "floor_two_midway_rest":
            break
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000831",
        definition_id="field_helm",
        source_id="floor_two_armor_reward",
        secured=False,
        stat_bonuses={"constitution": 1},
        rarity="uncommon",
        modifier_slots={"I": "bastion_grade_i"},
    )
    party.add_equipment_instance(armor)

    session = make_step_session(game)
    assert session.current_view().screen is OverworldScreen.REST
    recovered = session.submit(ChooseOverworldAction(OverworldAction.REST))

    assert recovered.screen is OverworldScreen.REST
    assert recovered.location_label == "Midway Rest"
    assert game.party_state.phase.value == "outing"
    assert game.party_state.floor_two_run_id == "armor-rest-checkpoint"
    assert game.party_state.equipment_instance(armor.instance_id).secured is True
    assert game.party_state.equipment_instance(
        armor.instance_id
    ).modifier_slots == {"I": "bastion_grade_i"}


def test_equipment_screen_inspects_and_equips_exact_selected_armor(tmp_path):
    game = completed_hub_game()
    boots = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000840",
        definition_id="field_boots",
        source_id="floor_two_reward_armor_00",
        secured=True,
        stat_bonuses={"dexterity": 1},
    )
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000841",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_01",
        secured=True,
        stat_bonuses={"constitution": 2},
        rarity="uncommon",
        modifier_slots={"I": "bastion_grade_i"},
    )
    game.party_state.add_equipment_instance(boots)
    game.party_state.add_equipment_instance(armor)
    session = OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=make_test_save_port(tmp_path / "dungeon_drifters.json"),
    )
    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    equipment = session.submit(ChooseOverworldAction(OverworldAction.EQUIPMENT))

    assert equipment.equipment.selected_target_id == "branoc"
    assert any(
        item.instance_id == armor.instance_id
        for item in equipment.equipment.instances
    )

    inspected = session.submit(ChooseEquipmentInstance(armor.instance_id))
    assert inspected.equipment.selected_instance_id == armor.instance_id
    selected = next(
        item
        for item in inspected.equipment.instances
        if item.instance_id == armor.instance_id
    )
    assert selected.display_name == "Field Helm"
    assert selected.rarity == "uncommon"
    assert selected.stat_summary == ("Constitution +2",)
    assert selected.modifier_summary == ("Grade I: Bastion",)

    equipped = session.submit(
        ChooseEquipmentAction(
            target_drifter_id="branoc",
            equipment_instance_id=armor.instance_id,
            operation=EquipmentOperation.EQUIP,
        )
    )
    assert equipped.screen is OverworldScreen.EQUIPMENT
    assert session.game_state.member_for_drifter_id(
        "branoc"
    ).equipped_equipment_ids["helm"] == armor.instance_id
    assert session.game_state.member_for_drifter_id(
        "azhvielle"
    ).equipped_equipment_ids["helm"] is None


def test_safe_rest_equipment_target_persists_for_benched_drifter_only(tmp_path):
    game = three_member_hub_game()
    enter_floor_one_rest(game)
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000858",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_08",
        secured=True,
        stat_bonuses={"constitution": 2},
    )
    game.party_state.add_equipment_instance(armor)
    save_port = make_test_save_port(tmp_path / "safe-rest-equipment.json")
    session = OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=save_port,
    )

    assert session.current_view().screen is OverworldScreen.REST
    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    session.submit(ChooseOverworldAction(OverworldAction.EQUIPMENT))
    selected = session.submit(ChooseCharacterTarget("joruun"))
    assert selected.equipment.selected_target_id == "joruun"
    session.submit(ChooseEquipmentInstance(armor.instance_id))
    equipped = session.submit(
        ChooseEquipmentAction(
            target_drifter_id="joruun",
            equipment_instance_id=armor.instance_id,
            operation=EquipmentOperation.EQUIP,
        )
    )

    assert equipped.notice == "Equipment assigned to the selected Drifter."
    assert session.game_state.member_for_drifter_id(
        "joruun"
    ).equipped_equipment_ids["helm"] == armor.instance_id
    assert session.game_state.member_for_drifter_id(
        "branoc"
    ).equipped_equipment_ids["helm"] is None
    loaded = save_port.load().game_state
    assert loaded.member_for_drifter_id("joruun").equipped_equipment_ids[
        "helm"
    ] == armor.instance_id

    character = session.submit(ChooseOverworldAction(OverworldAction.BACK))
    assert character.screen is OverworldScreen.CHARACTER
    assert character.character.selected_target_id == "branoc"


def test_replacing_modifier_requires_confirmation_and_destroys_displaced_modifier(
    tmp_path,
):
    game = completed_hub_game()
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000861",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_replace",
        secured=True,
        stat_bonuses={"constitution": 1},
        modifier_slots={"I": "bastion_grade_i"},
    )
    incoming = ArmorModifierInstance.create(
        instance_id="00000000-0000-4000-8000-000000000862",
        definition_id="vanguard_grade_i",
        source_id="modifier_reward_replace",
        secured=True,
    )
    game.party_state.add_equipment_instance(armor)
    game.party_state.add_modifier_instance(incoming)
    game.party_state.add_shared_gold(3)
    game.party_state.add_shared_items({"grade_i_cores": 1})
    session = OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=make_test_save_port(tmp_path / "replace.json"),
    )
    open_vendor(session, OverworldAction.ENCHANTER)
    session.submit(ChooseEquipmentInstance(armor.instance_id))

    confirmation = session.submit(
        ChooseEquipmentAction(
            target_drifter_id="branoc",
            equipment_instance_id=armor.instance_id,
            operation=EquipmentOperation.AFFIX,
            modifier_instance_id=incoming.instance_id,
        )
    )

    assert confirmation.screen is OverworldScreen.EQUIPMENT_CONFIRMATION
    assert any("permanently destroys" in line.lower() for line in confirmation.equipment_confirmation.details)
    assert session.game_state.party_state.equipment_instance(
        armor.instance_id
    ).modifier_slots == {"I": "bastion_grade_i"}
    assert session.game_state.party_state.modifier_instance(
        incoming.instance_id
    ).definition_id == "vanguard_grade_i"

    replaced = session.submit(ChooseEquipmentConfirmation(True))

    assert replaced.screen is OverworldScreen.ENCHANTER
    assert session.game_state.party_state.equipment_instance(
        armor.instance_id
    ).modifier_slots == {"I": "vanguard_grade_i"}
    assert session.game_state.party_state.modifier_instances == ()
    assert session.game_state.party_state.shared_gold == game.party_state.shared_gold - 3
    assert session.game_state.party_state.shared_items.get("grade_i_cores", 0) == 0
    assert "permanently destroyed" in replaced.notice


def test_selling_modified_armor_escrows_exact_instance_for_same_visit_buyback(
    tmp_path,
):
    game = completed_hub_game()
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000863",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_sale",
        secured=True,
        stat_bonuses={"constitution": 1},
        modifier_slots={"I": "bastion_grade_i"},
    )
    game.party_state.add_equipment_instance(armor)
    initial_gold = game.party_state.shared_gold
    session = OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=make_test_save_port(tmp_path / "sale.json"),
    )
    open_vendor(session, OverworldAction.BLACKSMITH)
    session.submit(ChooseEquipmentInstance(armor.instance_id))

    confirmation = session.submit(
        ChooseEquipmentAction(
            target_drifter_id="branoc",
            equipment_instance_id=armor.instance_id,
            operation=EquipmentOperation.SELL,
        )
    )

    assert confirmation.screen is OverworldScreen.EQUIPMENT_CONFIRMATION
    assert any("buyback during this hub visit" in line.lower() for line in confirmation.equipment_confirmation.details)
    assert session.game_state.party_state.equipment_instance(
        armor.instance_id
    ).modifier_slots == {"I": "bastion_grade_i"}
    assert session.game_state.party_state.shared_gold == initial_gold

    sold = session.submit(ChooseEquipmentConfirmation(True))

    assert sold.screen is OverworldScreen.BLACKSMITH
    assert session.game_state.party_state.equipment_instances == ()
    assert session.game_state.party_state.modifier_instances == ()
    assert session.game_state.party_state.shared_gold == initial_gold + 6
    assert "available for buyback" in sold.notice
    assert sold.hub_economy.buybacks[0].is_unique_equipment is True

    recovered = session.submit(
        ChooseHubBuyback(sold.hub_economy.buybacks[0].sale_id, 1, 1)
    )

    assert recovered.screen is OverworldScreen.BLACKSMITH
    restored = session.game_state.party_state.equipment_instance(
        armor.instance_id
    )
    assert restored.snapshot() == armor.snapshot()
    assert session.game_state.party_state.shared_gold == initial_gold
    assert recovered.hub_economy.buybacks == ()


def test_navigation_covers_every_shell_and_back_returns_one_level():
    game = GameState(PlayerState(get_drifter_spec("branoc").create_character()))
    inputs = [
        ChooseOverworldAction(OverworldAction.CHARACTER),
        ChooseOverworldAction(OverworldAction.SKILLS),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.WEAPON),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.EQUIPMENT),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.ITEMS),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.MAP),
        ChooseOverworldAction(OverworldAction.INSPECT),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.BACK),
        *quit_inputs(),
    ]

    result, ui, battles, enemies, _ = run_session(game, inputs)

    assert result is OverworldSessionResult.QUIT
    assert [view.screen for view in ui.views] == [
        OverworldScreen.MAIN,
        OverworldScreen.CHARACTER,
        OverworldScreen.SKILLS,
        OverworldScreen.CHARACTER,
        OverworldScreen.WEAPON,
        OverworldScreen.CHARACTER,
        OverworldScreen.EQUIPMENT,
        OverworldScreen.CHARACTER,
        OverworldScreen.MAIN,
        OverworldScreen.ITEMS,
        OverworldScreen.MAIN,
        OverworldScreen.MAP,
        OverworldScreen.MAP_INSPECT,
        OverworldScreen.MAP,
        OverworldScreen.MAIN,
        OverworldScreen.OPTIONS,
        OverworldScreen.QUIT_CONFIRMATION,
    ]
    assert battles.instances == []
    assert enemies.calls == []


def test_hub_component_craft_installs_updates_combat_and_persists(tmp_path):
    game = hub_game(gold=0)
    game.party_state.add_shared_items({"grade_i_metal": 1})
    session = OverworldSession(
        game,
        battle_factory=lambda *args, **kwargs: None,
        enemy_factory=lambda *args, **kwargs: None,
        save_port=make_test_save_port(tmp_path / "crafted-component-flow.json"),
    )

    open_vendor(session, OverworldAction.BLACKSMITH)
    crafted = session.submit(
        ChooseMerchantCraftComponent(
            "branoc",
            "sunder_spire_blade_reinforced",
        )
    )
    assert all(
        recipe.component_id != "sunder_spire_blade_reinforced"
        for recipe in crafted.merchant.component_recipes
    )
    assert session.game_state.player_state.signature_weapon_state.components["blade_guard"] == (
        "sunder_spire_blade_reinforced"
    )
    assert session.game_state.player_state.signature_weapon_state.slot_progress["blade_guard"] == 0
    assert session.game_state.party_state.shared_items.get("sunder_spire_blade_reinforced", 0) == 0
    assert session.game_state.party_state.shared_items.get("grade_i_metal", 0) == 0
    assert session.game_state.party_state.crafting_experience == 10
    assert "Crafted and installed Reinforced Blade and Guard" in crafted.notice
    after_craft = session.game_state.snapshot()
    duplicate = session.submit(
        ChooseMerchantCraftComponent(
            "branoc",
            "sunder_spire_blade_reinforced",
        )
    )
    assert "out of date" in duplicate.notice
    assert session.game_state.snapshot() == after_craft

    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.BACK))
    session.submit(ChooseOverworldAction(OverworldAction.CHARACTER))
    session.submit(ChooseOverworldAction(OverworldAction.WEAPON))
    weapon_view = session.current_view()
    assert weapon_view.weapon.components[0].installed_component_id == (
        "sunder_spire_blade_reinforced"
    )
    assert weapon_view.weapon.components[0].installed_effect_summary == (
        "Crestgrave Reaping: Power +2, Accuracy -2",
        "Heavy identity +1",
    )

    reloaded = session.game_state.player_state.clone()
    move = next(
        move for move in reloaded.combat_moves if move.name == "Crestgrave Reaping"
    )
    assert move.power == 11
    assert move.accuracy == 90
    assert reloaded.signature_weapon_state.components["blade_guard"] == (
        "sunder_spire_blade_reinforced"
    )


def test_component_craft_targets_the_requested_companion_not_lead():
    game = recruited_pair_game()
    lead = game.player_state
    companion = game.party_state.companions[0]
    game.party_state.add_shared_items({"grade_i_metal": 1})
    result = WeaponProgressionService(game).craft_component(
        target_drifter_id="azhvielle",
        component_id="needle_focus_fitted",
    )

    assert result.success is True
    assert companion.signature_weapon_state.components["focus_fittings"] == (
        "needle_focus_fitted"
    )
    assert lead.signature_weapon_state.components["blade_guard"] == "sunder_spire_blade"
    assert game.party_state.shared_items.get("needle_focus_fitted", 0) == 0
    assert game.party_state.shared_items.get("grade_i_metal", 0) == 0
    assert game.party_state.crafting_experience == 10


def test_item_selection_and_inspection_are_transient_and_non_consuming():
    game = GameState(PlayerState(create_drifter("zhaivra")))
    initial_view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.ITEMS,
    )
    ember = initial_view.inventory.items[0]
    before = game.snapshot()
    inputs = [
        ChooseOverworldAction(OverworldAction.ITEMS),
        ChooseOverworldItem(ember.selection_key),
        ChooseOverworldAction(OverworldAction.INSPECT),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.BACK),
        *quit_inputs(),
    ]

    _, ui, _, _, _ = run_session(game, inputs)

    item_views = [view for view in ui.views if view.screen is OverworldScreen.ITEMS]
    inspection = next(
        view for view in ui.views if view.screen is OverworldScreen.ITEM_INSPECT
    )
    assert item_views[-1].inventory.selected_item_key == ember.selection_key
    assert inspection.inventory.inspected_item.display_name == "Ember Shard"
    assert game.snapshot() == before


def test_skills_stat_input_delegates_growth_and_stays_on_skills():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    player.gain_experience(100)
    game = GameState(player)
    strength_before = player.character.permanent_stats.strength

    inputs = [
        ChooseOverworldAction(OverworldAction.CHARACTER),
        ChooseOverworldAction(OverworldAction.SKILLS),
        ChoosePermanentStatIncrease("strength"),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.BACK),
        *quit_inputs(),
    ]

    result, ui, _, _, _ = run_session(game, inputs)

    assert result is OverworldSessionResult.QUIT
    assert player.character.permanent_stats.strength == strength_before + 1
    assert player.growth_points == 2
    skills_views = [
        view
        for view in ui.views
        if view.screen is OverworldScreen.SKILLS
    ]
    assert skills_views[-1].notice == (
        "Strength increased to "
        f"{strength_before + 1}. Growth Points remaining: 2."
    )
    assert [view.screen for view in ui.views[:4]] == [
        OverworldScreen.MAIN,
        OverworldScreen.CHARACTER,
        OverworldScreen.SKILLS,
        OverworldScreen.SKILLS,
    ]


def test_disabled_or_offscreen_stat_input_changes_nothing():
    player = PlayerState(create_drifter("branoc"))
    game = GameState(player)
    before = game.snapshot()
    inputs = [
        ChoosePermanentStatIncrease("strength"),
        ChooseOverworldAction(OverworldAction.OPTIONS),
        ChooseOverworldAction(OverworldAction.QUIT),
        ChooseOverworldAction(OverworldAction.CONFIRM),
    ]

    result, ui, _, _, _ = run_session(game, inputs)

    assert result is OverworldSessionResult.QUIT
    assert game.snapshot() == before
    assert ui.views[1].notice == "That stat is not available."

    player = PlayerState(create_drifter("branoc"))
    game = GameState(player)
    before = game.snapshot()
    inputs = [
        ChooseOverworldAction(OverworldAction.CHARACTER),
        ChooseOverworldAction(OverworldAction.SKILLS),
        ChoosePermanentStatIncrease("strength"),
        ChooseOverworldAction(OverworldAction.BACK),
        ChooseOverworldAction(OverworldAction.BACK),
        *quit_inputs(),
    ]

    result, ui, _, _, _ = run_session(game, inputs)

    assert result is OverworldSessionResult.QUIT
    assert game.snapshot() == before
    assert ui.views[3].notice == "Earn Growth Points by leveling up."


def test_stale_enabled_stat_input_is_rejected_after_points_are_spent():
    player = PlayerState(create_drifter("branoc"))
    player.gain_experience(100)
    game = GameState(player)
    initial_strength = player.character.permanent_stats.strength
    initial_hp = player.health.current
    initial_mana = player.mana_resource.current

    class StaleSkillsUI(ScriptedUI):
        def __init__(self):
            super().__init__(
                [
                    ChooseOverworldAction(OverworldAction.CHARACTER),
                    ChooseOverworldAction(OverworldAction.SKILLS),
                    ChooseOverworldAction(OverworldAction.BACK),
                    ChooseOverworldAction(OverworldAction.BACK),
                    *quit_inputs(),
                ]
            )
            self.mutated_before_dispatch = False

        def read_input(self, view):
            if (
                view.screen is OverworldScreen.SKILLS
                and not self.mutated_before_dispatch
            ):
                for _ in range(3):
                    player.increase_permanent_stat("strength")
                self.mutated_before_dispatch = True
                return ChoosePermanentStatIncrease("strength")
            return super().read_input(view)

    ui = StaleSkillsUI()
    session = OverworldSession(
        game,
        ui=ui,
        battle_factory=BattleHarness(()).factory,
        enemy_factory=EnemyFactory(),
        battle_ui_factory=BattleUIFactory(),
    )

    result = session.run()

    assert result is OverworldSessionResult.QUIT
    assert player.character.permanent_stats.strength == initial_strength + 3
    assert player.growth_points == 0
    assert player.health.current == initial_hp
    assert player.mana_resource.current == initial_mana
    skills_views = [
        view for view in ui.views if view.screen is OverworldScreen.SKILLS
    ]
    assert skills_views[0].skills.stats[0].increase_enabled is True
    assert skills_views[1].notice == "That stat is not available."
    assert skills_views[1].screen is OverworldScreen.SKILLS


def test_victory_preserves_battle_mutations_and_advances_to_pair_node():
    player = PlayerState(create_drifter("zhaivra"))
    game = GameState(player)
    identities = (
        player,
        player.character,
        player.health,
        player.mana_resource,
        player.super_resource,
        player.inventory,
        player.character_run_state,
        player.get_equipped("weapon"),
    )

    def mutate(acting_player):
        acting_player.health.take_damage(12)
        acting_player.mana_resource.spend(5)
        acting_player.super_resource.gain(20)
        acting_player.character_run_state.prepare_infusion(
            InfusionKind.FIRE,
            FIRE_INFUSION_REQUIREMENTS,
        )

    inputs = [
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER),
        *quit_inputs(),
    ]
    result, ui, battles, enemies, battle_uis = run_session(
        game,
        inputs,
        winners=("player",),
        mutations=(mutate,),
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances[0].player_state is player
    assert enemies.calls == [("goblin", 0)]
    assert battles.instances[0].enemy == (enemies.enemies[0],)
    assert battles.instances[0].ui is None
    assert battle_uis.instances == []
    assert player.health.current == player.health.maximum - 12
    assert player.mana_resource.current == player.mana_resource.maximum - 5
    assert player.super_resource.current == 20
    assert player.character_run_state.payload_prepared(
        PreparedPayloadId.INFUSED_BARB
    ) is True
    assert game.world_state.defeated_encounters == (FIRST_SURFACE_NODE_ID,)
    assert game.overworld_state.current_route_node_id == SECOND_SURFACE_NODE_ID
    assert (
        game.overworld_state.current_contextual_route_phase
        is ContextualRoutePhase.ENTER_ENCOUNTER
    )
    post_victory = ui.views[1]
    assert post_victory.location_label == "Goblin Pair"
    assert post_victory.contextual_route_option.action is OverworldAction.ENTER_ENCOUNTER
    assert post_victory.adventure_text == (
        "Goblin Ambush is defeated. Rewards: 40 EXP and 3 gold. "
        "Items: 1 Goblin Scrap. "
        "The route continues toward Goblin Pair."
    )
    assert game.party_state.shared_items == {"goblin_scrap": 1}
    assert player.exp_state.current == 40
    assert player.gold == 3
    assert player.level_state.current == 1
    assert player.growth_points == 0
    assert game.overworld_state.resolved_rest_node_ids == ()
    assert post_victory.screen is OverworldScreen.MAIN
    assert identities == (
        player,
        player.character,
        player.health,
        player.mana_resource,
        player.super_resource,
        player.inventory,
        player.character_run_state,
        player.get_equipped("weapon"),
    )


@pytest.mark.parametrize("drifter_id", ("branoc", "azhvielle", "zhaivra", "joruun"))
def test_surface_victory_adds_rewards_to_existing_progress(drifter_id):
    player = PlayerState(create_drifter(drifter_id), gold=9)
    player.exp_state.gain(13)
    game = GameState(player)

    result, ui, battles, enemies, _ = run_session(
        game,
        [ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER), *quit_inputs()],
        winners=("player",),
    )

    assert result is OverworldSessionResult.QUIT
    assert battles.instances[0].player_state is player
    assert enemies.calls == [("goblin", 0)]
    secured_reward = 40 + 40 * secured_xp_bonus_bps_from_intuition(
        player.effective_stat("intuition")
    ) // 10000
    assert player.exp_state.current == 13 + secured_reward
    assert player.gold == 12
    assert player.level_state.current == 1
    assert player.growth_points == 0
    assert game.world_state.defeated_encounters == (FIRST_SURFACE_NODE_ID,)
    assert game.overworld_state.resolved_rest_node_ids == ()
    assert game.overworld_state.current_route_node_id == SECOND_SURFACE_NODE_ID
    assert game.overworld_state.current_contextual_route_phase is ContextualRoutePhase.ENTER_ENCOUNTER
    assert ui.views[1].screen is OverworldScreen.MAIN
    assert ui.views[1].location_label == "Goblin Pair"
    assert ui.views[1].contextual_route_option.action is OverworldAction.ENTER_ENCOUNTER


def test_surface_secured_xp_applies_the_recipient_drifters_intuition_bonus():
    player = PlayerState(create_drifter("branoc"), gold=9)
    player.stats.permanent_stats.set_stat("intuition", 100)
    game = GameState(player)

    result, ui, _battles, _enemies, _ = run_session(
        game,
        [ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER), *quit_inputs()],
        winners=("player",),
    )

    assert result is OverworldSessionResult.QUIT
    assert player.exp_state.current == 44
    assert "Rewards: 44 EXP and 3 gold." in ui.views[1].adventure_text


def test_defeat_restores_values_in_place_and_exposes_retry_without_advancing():
    player = PlayerState(create_drifter("zhaivra"), gold=11)
    player.exp_state.gain(13)
    player.health.take_damage(9)
    assert player.mana_resource.spend(4) is True
    player.super_resource.gain(17)
    player.character_run_state.prepare_infusion(
        InfusionKind.FIRE,
        FIRE_INFUSION_REQUIREMENTS,
    )
    game = GameState(player)
    identities = (
        player,
        player.character,
        player.health,
        player.mana_resource,
        player.super_resource,
        player.inventory,
        player.character_run_state,
    )
    equipped = {
        slot: item
        for slot, item in player.equipment.items()
        if item is not None
    }
    expected_health = player.health.current
    expected_mana = player.mana_resource.current
    expected_super = player.super_resource.current
    expected_exp = player.exp_state.current
    expected_gold = player.gold

    def mutate(acting_player):
        acting_player.health.take_damage(33)
        acting_player.mana_resource.spend(8)
        acting_player.super_resource.gain(50)
        assert (
            acting_player.character_run_state.consume_infusion()
            is InfusionKind.FIRE
        )
        acting_player.character_run_state.restore_checkpoint(
            CharacterRunCheckpoint(
                inventory=(
                    (RunItemId.EMBER_SHARD, 0),
                    (RunItemId.DEEP_COAL, 0),
                    (RunItemId.NIGHT_BERRY, 0),
                ),
                prepared_payloads=(
                    (PreparedPayloadId.INFUSED_BARB, None),
                ),
            )
        )

    inputs = [
        ChooseOverworldAction(OverworldAction.ENTER_ENCOUNTER),
        *quit_inputs(),
    ]
    _, ui, _, _, _ = run_session(
        game,
        inputs,
        winners=("enemy",),
        mutations=(mutate,),
    )

    assert identities == (
        player,
        player.character,
        player.health,
        player.mana_resource,
        player.super_resource,
        player.inventory,
        player.character_run_state,
    )
    for slot, item in equipped.items():
        assert player.get_equipped(slot) is item
    assert player.health.current == expected_health
    assert player.mana_resource.current == expected_mana
    assert player.super_resource.current == expected_super
    assert player.exp_state.current == expected_exp
    assert player.gold == expected_gold
    assert player.character_run_state.item_quantity(RunItemId.EMBER_SHARD) == 0
    assert player.character_run_state.item_quantity(RunItemId.DEEP_COAL) == 0
    assert player.character_run_state.item_quantity(RunItemId.NIGHT_BERRY) == 1
    assert player.character_run_state.payload_prepared(
        PreparedPayloadId.INFUSED_BARB
    ) is True
    assert player.character_run_state.prepared_infusion() is InfusionKind.FIRE
    assert game.world_state.defeated_encounters == ()
    assert game.overworld_state.current_route_node_id == FIRST_SURFACE_NODE_ID
    assert game.overworld_state.current_contextual_route_phase is ContextualRoutePhase.RETRY
    assert "Rewards:" not in ui.views[-1].adventure_text
    assert ui.views[1].contextual_route_option.action is OverworldAction.RETRY


def test_victory_adventure_text_uses_actual_level_and_growth_point_grammar():
    one_level = OverworldSession._victory_adventure_text(
        FIRST_SURFACE_NODE_ID,
        SECOND_SURFACE_NODE_ID,
        exp_reward=40,
        gold_reward=3,
        levels_gained=1,
        growth_points_gained=3,
        resulting_level=2,
    )
    multiple_levels = OverworldSession._victory_adventure_text(
        "surface_shaman_pair",
        "surface_elite_patrol",
        exp_reward=180,
        gold_reward=14,
        levels_gained=2,
        growth_points_gained=6,
        resulting_level=6,
    )

    assert one_level == (
        "Goblin Ambush is defeated. Rewards: 40 EXP and 3 gold. "
        "Level up! Reached Level 2 and gained 3 Growth Points. "
        "The route continues toward Goblin Pair."
    )
    assert multiple_levels == (
        "Shaman Pair is defeated. Rewards: 180 EXP and 14 gold. "
        "Level up! Gained 2 levels, reached Level 6, and gained 6 Growth Points. "
        "The route continues toward Elite Patrol."
    )


def test_quit_confirmation_is_transient_cancelable_and_does_not_autosave():
    game = GameState(PlayerState(create_drifter("branoc")))
    before = game.snapshot()
    inputs = [
        ChooseOverworldAction(OverworldAction.OPTIONS),
        ChooseOverworldAction(OverworldAction.QUIT),
        ChooseOverworldAction(OverworldAction.CANCEL),
        ChooseOverworldAction(OverworldAction.BACK),
        *quit_inputs(),
    ]

    _, ui, _, _, _ = run_session(game, inputs)

    assert [view.screen for view in ui.views][-5:] == [
        OverworldScreen.QUIT_CONFIRMATION,
        OverworldScreen.OPTIONS,
        OverworldScreen.MAIN,
        OverworldScreen.OPTIONS,
        OverworldScreen.QUIT_CONFIRMATION,
    ]
    assert game.snapshot() == before
    assert "confirmation" not in repr(game.snapshot()).lower()


def test_repeated_hub_route_and_rest_queries_leave_state_and_navigation_unchanged():
    class CountingSavePort:
        def __init__(self):
            self.save_calls = 0

        def inspect(self):
            return None

        def load(self):
            return None

        def save(self, _game_state):
            self.save_calls += 1
            return None

    scenarios = []
    hub = completed_hub_game()
    scenarios.append((hub, OverworldScreen.HUB))

    route = completed_hub_game()
    route.party_state.start_floor_one_run()
    route.overworld_state.begin_route("floor_one")
    scenarios.append((route, OverworldScreen.MAIN))

    rest = enter_floor_one_rest(completed_hub_game())
    scenarios.append((rest, OverworldScreen.REST))

    for game, expected_screen in scenarios:
        save_port = CountingSavePort()
        session = make_step_session(game, save_port=save_port)
        before_game = game.snapshot()
        before_navigation = (
            session._screen,
            session._adventure_text,
            session._selected_item_key,
            session._selected_character_target_id,
            session._selected_merchant_target_id,
            session._selected_weapon_target_id,
        )

        first = session.current_view()
        second = session.current_view()
        third = session.current_view()

        assert first.screen is expected_screen
        assert second == first == third
        assert game.snapshot() == before_game
        assert before_navigation == (
            session._screen,
            session._adventure_text,
            session._selected_item_key,
            session._selected_character_target_id,
            session._selected_merchant_target_id,
            session._selected_weapon_target_id,
        )
        assert save_port.save_calls == 0
