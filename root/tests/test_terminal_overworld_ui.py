import pytest

from app.content.catalog import create_drifter, get_drifter_spec
from app.content.m8_story_scenes import format_story_scene, get_story_scene
from app.game.game_state import GameState
from app.items.armor_modifier import ArmorModifierInstance
from app.items.equipment import EquipmentInstance
from tests.content_test_support import SECOND_SURFACE_NODE_ID
from app.game.overworld_state import ContextualRoutePhase
from app.player.player_state import PlayerState
from app.player.progression import MAXIMUM_LEVEL
from app.presentation.overworld_models import (
    InventoryView,
    OverworldAction,
    OverworldItemView,
    OverworldOptionView,
    OverworldScreen,
    OverworldView,
    EquipmentConfirmationView,
    SupplyHealingTargetView,
)
from app.presentation.overworld_presenter import OverworldPresenter
from app.ui.overworld_ui import (
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseActivePair,
    ChooseDestination,
    ChooseRegion,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseAlchemyRecipe,
    ChooseBlacksmithInstallComponent,
    ChooseHubBuyback,
    ChooseHubSupplyAction,
    ChooseMerchantCraftComponent,
    ChooseMerchantDismantle,
    ChooseMerchantImprove,
    ChooseMerchantTarget,
    ChooseMerchantTierV,
    ChooseOverworldAction,
    ChooseOverworldHealingTarget,
    ChooseOverworldItem,
    ChoosePermanentStatIncrease,
    ChooseWeaponTarget,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
    ChooseEquipmentInstance,
    EquipmentOperation,
)
from app.ui.terminal_overworld_ui import TerminalOverworldUI
from tests.game_test_support import (
    advance_surface_to,
    completed_hub_game,
    floor_one_rest_game,
    hub_game,
    three_member_hub_game,
)


def create_view(screen=OverworldScreen.MAIN, drifter_id="branoc", **kwargs):
    game = (
        GameState(PlayerState(get_drifter_spec(drifter_id).create_character()))
        if OverworldScreen(screen) is OverworldScreen.EQUIPMENT
        else GameState(PlayerState(create_drifter(drifter_id)))
    )
    return OverworldPresenter().build(game, screen=screen, **kwargs)


def create_rest_view(rest_node_id="surface_rest_after_warrior_solo"):
    game = GameState(PlayerState(create_drifter("branoc")))
    advance_surface_to(game, rest_node_id)
    return OverworldPresenter().build(game, screen=OverworldScreen.REST)


def create_floor_one_rest_view():
    return OverworldPresenter().build(
        floor_one_rest_game(),
        screen=OverworldScreen.REST,
        save_available=True,
    )


def rendered(view, *, width=100, unicode_enabled=False, interactive=False):
    output = []
    TerminalOverworldUI(
        output_func=output.append,
        width_provider=lambda: width,
        unicode_enabled=unicode_enabled,
        interactive=interactive,
        ansi_enabled=interactive,
    ).render(view)
    return output


def read(view, values):
    output = []
    choices = iter(values)
    result = TerminalOverworldUI(
        input_func=lambda prompt: next(choices),
        output_func=output.append,
        interactive=False,
    ).read_input(view)
    return result, output


def test_main_screen_is_framed_and_matches_the_wireframe_regions():
    lines = rendered(create_view())
    text = "\n".join(lines)

    assert lines[0].startswith("+")
    assert "OVERWORLD  |  Goblin Ambush" in text
    assert "ADVENTURE" in text
    assert "The road through Ketlyv" in text
    assert "[C] Character" in text
    assert "[I] Items" in text
    assert "[M] Map" in text
    assert "[O] Options" in text
    assert "[E] Enter Encounter" in text
    contextual_index = next(
        index for index, line in enumerate(lines) if "[E] Enter Encounter" in line
    )
    controls_index = next(
        index for index, line in enumerate(lines) if "[C] Character" in line
    )
    assert contextual_index < controls_index
    assert not any("[1/" in line for line in lines)
    assert lines[-1].startswith("+")


def test_terminal_can_start_floor_one_from_the_hub_warning():
    game = completed_hub_game()
    hub = OverworldPresenter().build(game, screen=OverworldScreen.HUB)

    hub_text = "\n".join(rendered(hub))
    start, _output = read(hub, ["f"])
    warning = OverworldPresenter().build(
        game,
        screen=OverworldScreen.FLOOR_ONE_WARNING,
    )
    set_out, _output = read(warning, ["y"])

    assert "[F] Start Floor 1" in hub_text
    assert start == ChooseOverworldAction(OverworldAction.START_FLOOR_ONE)
    assert set_out == ChooseOverworldAction(OverworldAction.SET_OUT)


def test_hub_items_remains_selectable_when_inventory_is_empty():
    game = completed_hub_game()
    game.party_state.shared_items.clear()
    hub = OverworldPresenter().build(game, screen=OverworldScreen.HUB)
    items = OverworldPresenter().build(game, screen=OverworldScreen.ITEMS)
    hub_text = "\n".join(rendered(hub))
    items_text = "\n".join(rendered(items))

    assert items.inventory.items == ()
    assert "No items are currently available." in items_text
    assert "[H] Hub Inventory" in hub_text
    assert "[I] Items" in hub_text
    assert read(hub, ["i"])[0] == ChooseOverworldAction(OverworldAction.ITEMS)
    assert read(hub, ["h"])[0] == ChooseOverworldAction(OverworldAction.HUB_INVENTORY)


def test_items_remains_available_when_inventory_has_no_usable_item():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.party_state.add_shared_items({"grade_i_metal": 1})
    main = OverworldPresenter().build(game)
    items = OverworldPresenter().build(
        game,
        screen=OverworldScreen.ITEMS,
        selected_item_key="shared-item:grade_i_metal",
    )

    assert next(
        option for option in main.options
        if option.action is OverworldAction.ITEMS
    ).enabled
    assert len(items.inventory.items) == 1
    assert next(
        option for option in items.options
        if option.action is OverworldAction.INSPECT
    ).enabled
    assert not next(
        option for option in items.options
        if option.action is OverworldAction.USE
    ).enabled


def test_terminal_vendor_screens_keep_service_and_storage_controls_separate():
    game = completed_hub_game()
    game.party_state.add_shared_items({
        "healing_potion": 1,
        "medicinal_herb": 1,
        "clean_water": 1,
        "grade_i_metal": 1,
    })
    presenter = OverworldPresenter()
    vendors = presenter.build(game, screen=OverworldScreen.VENDORS)
    vendors_text = "\n".join(rendered(vendors))
    merchant = presenter.build(game, screen=OverworldScreen.MERCHANT)
    merchant_text = "\n".join(rendered(merchant))
    inventory = presenter.build(game, screen=OverworldScreen.HUB_INVENTORY)
    inventory_text = "\n".join(rendered(inventory))
    alchemist = presenter.build(game, screen=OverworldScreen.ALCHEMIST)
    alchemist_text = "\n".join(rendered(alchemist))
    blacksmith = presenter.build(game, screen=OverworldScreen.BLACKSMITH)
    blacksmith_text = "\n".join(rendered(blacksmith))
    enchanter = presenter.build(game, screen=OverworldScreen.ENCHANTER)
    enchanter_text = "\n".join(rendered(enchanter))

    assert all(name in vendors_text for name in (
        "Merchant", "Blacksmith", "Enchanter", "Alchemist"
    ))
    assert "Buy" in merchant_text and "Sell" in merchant_text
    assert "Load" not in merchant_text and "ALCHEMY" not in merchant_text
    assert "Load" in inventory_text and "Buy" not in inventory_text
    assert "ALCHEMY" in alchemist_text and "Buy" in alchemist_text
    assert "HUB STORAGE" in blacksmith_text and "Buy" in blacksmith_text
    assert "COMPONENT RECIPES" in blacksmith_text
    assert "PHYSICAL EQUIPMENT SERVICES" in blacksmith_text
    assert "OWNED EQUIPMENT" in enchanter_text

    selected, _ = read(vendors, ["b"])
    assert selected == ChooseOverworldAction(OverworldAction.BLACKSMITH)


def test_party_selection_lists_ordered_pairs_and_reads_selected_identity():
    game = three_member_hub_game()
    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.PARTY_SELECTION,
    )

    text = "\n".join(rendered(view))
    selected, _output = read(view, ["6"])

    assert "CHOOSE YOUR PARTY" in text
    assert "Ser Branoc, the Unbroken Crest + Azhvielle" in text
    assert "[Selected]" in text
    assert selected == ChooseActivePair(("joruun", "azhvielle"))


def test_terminal_discovery_choices_are_active_and_target_the_selected_drifter():
    game = completed_hub_game()
    source_id = "ancient_well_floor2_01"
    searcher_view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.DISCOVERY_SEARCHERS,
        discovery_source_id=source_id,
    )
    searcher_text = "\n".join(rendered(searcher_view))

    assert "Ancient Well: +5 Max HP" in searcher_text
    searcher, _ = read(searcher_view, ["2"])
    assert searcher == ChooseDiscoverySearcher("azhvielle")

    target_view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.DISCOVERY_TARGETS,
        discovery_source_id=source_id,
    )
    target, _ = read(target_view, ["1"])
    assert target == ChooseDiscoveryTarget("branoc")


def test_blacksmith_screen_shows_weapon_progression_and_shared_materials():
    game = hub_game()
    game.party_state.add_shared_items({"goblin_scrap": 2, "grade_i_metal": 1})
    view = OverworldPresenter().build(game, screen=OverworldScreen.BLACKSMITH)

    text = "\n".join(rendered(view))

    assert "Crafting Level 1" in text
    assert "Ser Branoc" in text
    assert "Sunder-Spire" in text
    assert "Blade / Guard" in text
    assert "Scrap metal" in text
    assert "Goblin Scrap x2" in text


def test_merchant_inventory_and_alchemist_recipes_are_separate():
    game = hub_game()
    game.party_state.add_shared_items({
        "healing_potion": 1,
        "medicinal_herb": 1,
        "clean_water": 1,
    })
    view = OverworldPresenter().build(game, screen=OverworldScreen.MERCHANT)

    text = "\n".join(rendered(view))
    potion_index = next(
        index for index, item in enumerate(view.hub_economy.items, start=1)
        if item.item_id == "healing_potion"
    )
    buy, _ = read(view, [f"b{potion_index}"])
    inventory = OverworldPresenter().build(game, screen=OverworldScreen.HUB_INVENTORY)
    potion_storage_index = next(
        index for index, item in enumerate(inventory.hub_economy.items, start=1)
        if item.item_id == "healing_potion"
    )
    load, _ = read(inventory, [f"l{potion_storage_index}"])
    alchemist = OverworldPresenter().build(game, screen=OverworldScreen.ALCHEMIST)
    alchemy, _ = read(alchemist, ["a1"])

    assert "HUB STORAGE" in text
    assert "Healing Potion" in text
    assert "ALCHEMY" not in text
    assert buy == ChooseHubSupplyAction("buy", "healing_potion")
    assert load == ChooseHubSupplyAction("load", "healing_potion")
    assert alchemy == ChooseAlchemyRecipe("healing_potion")


def test_vendor_terminal_supports_quantities_buybacks_and_component_installation():
    game = hub_game(gold=100)
    game.party_state.add_shared_items({"healing_potion": 2})
    ui = TerminalOverworldUI(output_func=lambda _message: None)

    alchemist = OverworldPresenter().build(game, screen=OverworldScreen.ALCHEMIST)
    herb_index = next(
        index for index, item in enumerate(alchemist.hub_economy.items, start=1)
        if item.item_id == "medicinal_herb"
    )
    bulk_buy = ui._translate_choice(alchemist, f"b{herb_index} 2")

    economy = game.party_state.hub_economy_state
    economy.add_buyback_record(
        {
            "sale_id": "sale_1",
            "vendor_id": "alchemist",
            "visit_id": economy.current_hub_visit_id,
            "item_id": "medicinal_herb",
            "remaining_quantity": 2,
            "original_unit_payout": 2,
        }
    )
    alchemist = OverworldPresenter().build(game, screen=OverworldScreen.ALCHEMIST)
    buyback = ui._translate_choice(alchemist, "r1 2")

    component_id = "sunder_spire_blade_reinforced"
    economy.add_component(component_id, 1)
    blacksmith = OverworldPresenter().build(game, screen=OverworldScreen.BLACKSMITH)
    component_index = next(
        index for index, item in enumerate(blacksmith.hub_economy.items, start=1)
        if item.item_id == component_id
    )
    install = ui._translate_choice(blacksmith, f"n{component_index}")

    assert bulk_buy == ChooseHubSupplyAction("buy", "medicinal_herb", 0, 2)
    assert buyback == ChooseHubBuyback("sale_1", 2, 0)
    assert install == ChooseBlacksmithInstallComponent(
        "branoc",
        component_id,
        0,
    )


def test_merchant_terminal_inputs_keep_the_exact_target_drifter_id():
    game = hub_game()
    game.party_state.add_shared_items({"goblin_scrap": 1, "grade_i_metal": 1})
    view = OverworldPresenter().build(game, screen=OverworldScreen.BLACKSMITH)

    target, _ = read(view, ["t1"])
    improve, _ = read(view, ["i1"])
    dismantle, _ = read(view, ["d1"])

    assert target == ChooseMerchantTarget("branoc")
    assert improve == ChooseMerchantImprove("branoc", "blade_guard")
    assert dismantle == ChooseMerchantDismantle("branoc", "goblin_scrap")


def test_merchant_terminal_offers_grade_one_component_recipes():
    game = hub_game()
    game.party_state.add_shared_items({"grade_i_metal": 1})
    view = OverworldPresenter().build(game, screen=OverworldScreen.BLACKSMITH)
    ui = TerminalOverworldUI(output_func=lambda _message: None)

    text = "\n".join(rendered(view))
    command = ui._translate_choice(view, "c1")

    assert "COMPONENT RECIPES" in text
    assert "Reinforced Blade and Guard" in text
    assert "C1. Craft & install Reinforced Blade and Guard" in text
    assert command == ChooseMerchantCraftComponent(
        "branoc",
        "sunder_spire_blade_reinforced",
    )


def test_merchant_terminal_offers_tier_v_when_requirements_are_met():
    game = hub_game(gold=0)
    lead = game.player_state
    game.party_state.add_crafting_experience(990)
    for slot_id in lead.signature_weapon_state.slot_progress:
        lead.signature_weapon_state.set_slot_progress(slot_id, 100)
    game.party_state.add_shared_items({
        "grade_iv_metal": 12,
        "grade_iv_fiber": 12,
        "grade_iv_timber": 12,
        "grade_iv_cores": 12,
    })
    view = OverworldPresenter().build(game, screen=OverworldScreen.BLACKSMITH)
    ui = TerminalOverworldUI(output_func=lambda _message: None)

    assert "V. Attempt Tier V (20% chance)" in "\n".join(rendered(view))
    assert ui._translate_choice(view, "v") == ChooseMerchantTierV("branoc")


def test_weapon_terminal_inspects_installed_components_and_targets_exact_drifter():
    game = hub_game()
    view = OverworldPresenter().build(game, screen=OverworldScreen.WEAPON)
    ui = TerminalOverworldUI(output_func=lambda _message: None)

    text = "\n".join(rendered(view))

    assert "Physical identity: None" in text
    assert "Mystical identity: None" in text
    assert "T1. > Ser Branoc" in text
    assert "1. Blade / Guard assembly: Deep-Iron Blade and Guard" in text
    assert ui._translate_choice(view, "t1") == ChooseWeaponTarget("branoc")


def test_main_contextual_action_tracks_enter_retry_and_paused_route_states():
    game = GameState(PlayerState(create_drifter("branoc")))
    presenter = OverworldPresenter()
    initial = presenter.build(game)
    game.overworld_state.set_contextual_route_phase(ContextualRoutePhase.RETRY)
    retry = presenter.build(game)
    game.overworld_state.advance_to(SECOND_SURFACE_NODE_ID)
    paused = presenter.build(game)

    initial_text = "\n".join(rendered(initial))
    retry_text = "\n".join(rendered(retry))
    paused_text = "\n".join(rendered(paused))

    assert "[E] Enter Encounter" in initial_text
    assert "[R] Retry" not in initial_text
    assert "[R] Retry" in retry_text
    assert "[E] Enter Encounter" not in retry_text
    assert "[E] Enter Encounter" not in paused_text
    assert "[R] Retry" not in paused_text
    for text in (initial_text, retry_text, paused_text):
        assert all(
            label in text
            for label in (
                "[C] Character",
                "[I] Items",
                "[M] Map",
                "[O] Options",
            )
        )


def test_character_screen_renders_normal_and_capped_exp_at_supported_widths():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.player_state.exp_state.current = 40
    normal = OverworldPresenter().build(
        game,
        screen=OverworldScreen.CHARACTER,
    )

    game.player_state.level_state.current = MAXIMUM_LEVEL
    game.player_state.exp_state.current = 0
    capped = OverworldPresenter().build(
        game,
        screen=OverworldScreen.CHARACTER,
    )

    for width in (50, 100):
        for unicode_enabled in (False, True):
            normal_text = "\n".join(
                rendered(
                    normal,
                    width=width,
                    unicode_enabled=unicode_enabled,
                )
            )
            capped_text = "\n".join(
                rendered(
                    capped,
                    width=width,
                    unicode_enabled=unicode_enabled,
                )
            )
            assert "XP [" in normal_text
            assert "40/100" in normal_text
            assert "XP MAX LEVEL" in capped_text
            assert "None" not in capped_text


@pytest.mark.parametrize(
    "adventure_text",
    (
        "Goblin Ambush is defeated. Rewards: 40 EXP and 3 gold. "
        "The route continues toward Goblin Pair.",
        "Goblin Pair is defeated. Rewards: 80 EXP and 6 gold. "
        "Level up! Reached Level 2 and gained 3 Growth Points. "
        "The route continues toward Goblin Warrior.",
        "Shaman Pair is defeated. Rewards: 180 EXP and 14 gold. "
        "Level up! Gained 2 levels, reached Level 6, and gained 6 Growth Points. "
        "The route continues toward Elite Patrol.",
    ),
)
def test_reward_adventure_text_is_width_safe_in_ascii_and_unicode_modes(
    adventure_text,
):
    for width in (50, 80, 120):
        for unicode_enabled in (False, True):
            text = "\n".join(
                rendered(
                    create_view(adventure_text=adventure_text),
                    width=width,
                    unicode_enabled=unicode_enabled,
                )
            )

            assert "Rewards:" in text
            assert "EXP" in text
            assert "gold" in text
            assert "continues" in text
            if "Level up!" in adventure_text:
                assert text.count("Level up!") == 1


@pytest.mark.parametrize(
    ("screen", "required_text"),
    (
        (
            OverworldScreen.CHARACTER,
            ("CHARACTER", "STATS", "Level 1", "Super 0/100", "XP ["),
        ),
        (
            OverworldScreen.SKILLS,
            (
                "SKILLS",
                "LEVEL UP",
                "Growth Points: 0",
                "[No Growth Points]",
                "ATTACKS",
            ),
        ),
        (OverworldScreen.WEAPON, ("WEAPON", "Sunder-Spire", "BONUSES", "DESCRIPTION")),
        (OverworldScreen.EQUIPMENT, ("EQUIPMENT", "Pendant", "Ring", "BENEFITS", "None")),
        (OverworldScreen.ITEMS, ("ITEMS", "No items are currently available.", "Craft")),
        (OverworldScreen.MAP, ("MAP", "SURFACE ROUTE", "Goblin Ambush", "Dungeon Entrance")),
        (
            OverworldScreen.MAP_INSPECT,
            ("ENCOUNTER INSPECTION", "Goblin Ambush", "COMPOSITION", "Goblin"),
        ),
        (OverworldScreen.OPTIONS, ("OPTIONS", "Save", "Quit", "Load", "Back")),
        (OverworldScreen.QUIT_CONFIRMATION, ("QUIT", "Exit this session without saving?", "Confirm", "Cancel")),
        (
            OverworldScreen.REST,
            ("REST", "Rest fully restores HP and Mana", "Save [Unavailable]", "Menu"),
        ),
    ),
)
def test_each_overworld_screen_has_distinct_structured_regions(
    screen,
    required_text,
):
    view = (
        OverworldPresenter().build(
            completed_hub_game(),
            screen=screen,
        )
        if screen is OverworldScreen.EQUIPMENT
        else create_view(screen)
    )
    text = "\n".join(rendered(view))

    for value in required_text:
        assert value in text


def test_item_screen_uses_authored_labels_and_hides_internal_selection_keys():
    view = create_view(OverworldScreen.ITEMS, "zhaivra")
    selected_key = view.inventory.items[0].selection_key
    selected = create_view(
        OverworldScreen.ITEMS,
        "zhaivra",
        selected_item_key=selected_key,
    )
    inspection = create_view(
        OverworldScreen.ITEM_INSPECT,
        "zhaivra",
        selected_item_key=selected_key,
    )

    item_text = "\n".join(rendered(selected))
    inspection_text = "\n".join(rendered(inspection))

    assert "Ember Shard x1" in item_text
    assert "> 1. Ember Shard" in item_text
    assert "A heat-bearing mineral" in inspection_text
    assert "ember_shard" not in item_text
    assert "run-item:" not in item_text
    assert "surface_" not in item_text


def test_equipment_terminal_inspects_owned_gear_and_targets_selected_drifter():
    game = completed_hub_game()
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000871",
        definition_id="field_helm",
        source_id="floor_two_terminal_armor",
        secured=True,
        stat_bonuses={"constitution": 2},
    )
    modifier = ArmorModifierInstance.create(
        instance_id="00000000-0000-4000-8000-000000000872",
        definition_id="bastion_grade_i",
        source_id="floor_two_terminal_modifier",
        secured=True,
    )
    game.party_state.add_equipment_instance(armor)
    game.party_state.add_modifier_instance(modifier)
    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.EQUIPMENT,
        selected_character_target_id="azhvielle",
        selected_equipment_instance_id=armor.instance_id,
    )
    rendered_text = "\n".join(rendered(view))

    assert "Field Helm" in rendered_text
    assert "Constitution +2" in rendered_text
    assert "Bastion" in rendered_text
    assert "T1." in rendered_text and "T2." in rendered_text
    assert "E1." in rendered_text
    assert "AVAILABLE MODIFIERS" in rendered_text
    assert "M1. Bastion | Grade I | Secured" in rendered_text
    assert "A1." in rendered_text
    assert "Pendant" in rendered_text
    assert "Necklace" not in rendered_text

    target, _ = read(view, ["t1"])
    assert target.drifter_id == "branoc"

    selected, _ = read(view, ["e1"])
    assert selected == ChooseEquipmentInstance(armor.instance_id)

    action, _ = read(view, ["a1"])
    assert action == ChooseEquipmentAction(
        target_drifter_id="azhvielle",
        equipment_instance_id=armor.instance_id,
        operation=EquipmentOperation.EQUIP,
    )


def test_equipment_confirmation_terminal_shows_consequences_and_accepts_y_or_n():
    game = completed_hub_game()
    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.EQUIPMENT_CONFIRMATION,
        equipment_confirmation=EquipmentConfirmationView(
            "Sell Field Helm?",
            (
                "Gain: 6 gold",
                "Only authored gold is awarded; attached modifiers are not returned.",
                "Modifiers permanently destroyed: Bastion",
            ),
        ),
    )
    rendered_text = "\n".join(rendered(view))

    assert "Sell Field Helm?" in rendered_text
    assert "Only authored gold is awarded" in rendered_text
    assert "permanently destroyed" in rendered_text
    assert "[Y] Confirm" in rendered_text
    assert "[N] Cancel" in rendered_text
    assert read(view, ["y"])[0] == ChooseEquipmentConfirmation(True)
    assert read(view, ["n"])[0] == ChooseEquipmentConfirmation(False)


def test_rest_screen_renders_and_translates_approved_controls():
    view = create_rest_view()

    for width in (24, 50, 80, 120):
        for unicode_enabled in (False, True):
            lines = rendered(
                view,
                width=width,
                unicode_enabled=unicode_enabled,
            )
            text = "\n".join(lines)
            assert all(len(line) <= width for line in lines)
            assert "REST" in text
            assert "Rest fully restores" in text
            assert "HP" in text
            assert "Mana" in text
            assert "Save [Unavailable]" in text
            assert "Continue" in text
            assert "surface_" not in text

    rest, output = read(view, ["s", "r"])
    assert rest == ChooseOverworldAction(OverworldAction.REST)
    assert output == ["Saving is not yet available."]

    skip, _ = read(view, ["c"])
    assert skip == ChooseOverworldAction(OverworldAction.SKIP_REST)

    menu, _ = read(view, ["m"])
    assert menu == ChooseOverworldAction(OverworldAction.MENU)


def test_floor_one_rest_renders_extract_and_unambiguous_continue_controls():
    view = create_floor_one_rest_view()
    text = "\n".join(rendered(view, width=120))

    assert "Recover" in text
    assert "Character" in text
    assert "Items" in text
    assert "Continue Without Rest" in text
    assert "Extract" in text
    assert "[N] Continue Without Rest" in text
    assert "[X] Extract" in text

    continue_action, _ = read(view, ["n"])
    extract_action, _ = read(view, ["x"])

    assert continue_action == ChooseOverworldAction(OverworldAction.SKIP_REST)
    assert extract_action == ChooseOverworldAction(OverworldAction.EXTRACT)


@pytest.mark.parametrize(
    ("rest_node_id", "rest_label"),
    (
        ("surface_rest_after_warrior_solo", "Woodland Rest"),
        ("surface_rest_after_shaman_pair", "Ritual Clearing Rest"),
        ("surface_rest_before_goblin_lord", "Final Approach Rest"),
    ),
)
def test_all_authored_rest_nodes_render_width_safe_and_selectable(
    rest_node_id,
    rest_label,
):
    view = create_rest_view(rest_node_id)

    for width in (24, 50, 80, 120):
        for unicode_enabled in (False, True):
            lines = rendered(
                view,
                width=width,
                unicode_enabled=unicode_enabled,
            )
            text = "\n".join(lines)
            assert all(len(line) <= width for line in lines)
            assert rest_label in " ".join(text.split())
            assert "REST" in text
            assert "Save [Unavailable]" in text
            assert "Continue" in text
            assert "surface_" not in text

    rest, _ = read(view, ["r"])
    assert rest == ChooseOverworldAction(OverworldAction.REST)
    skip, _ = read(view, ["c"])
    assert skip == ChooseOverworldAction(OverworldAction.SKIP_REST)


def test_interactive_render_clears_before_the_complete_screen():
    lines = rendered(create_view(), interactive=True)

    assert lines[0].startswith("\033[2J\033[H+")
    assert sum("\033[2J\033[H" in line for line in lines) == 1


@pytest.mark.parametrize("width", (42, 29, 20))
def test_narrow_terminal_uses_width_safe_stacked_linear_fallback(width):
    lines = rendered(create_view(OverworldScreen.CHARACTER), width=width)
    text = "\n".join(lines)

    assert lines[0] == "CHARACTER"
    assert "STATS" in text
    assert not any(line.startswith("+") for line in lines)
    assert all(len(line) <= width for line in lines)
    assert "[S] Skills" in text
    assert "[W] Weapon" in text
    assert "[E] Equipment" in text
    assert "[B] Back" in text
    if width < 30:
        assert "XP 0/100" in text
    else:
        assert "XP [" in text


@pytest.mark.parametrize(
    "screen",
    (
        OverworldScreen.MAIN,
        OverworldScreen.SKILLS,
        OverworldScreen.WEAPON,
        OverworldScreen.EQUIPMENT,
        OverworldScreen.ITEMS,
        OverworldScreen.MAP,
        OverworldScreen.MAP_INSPECT,
        OverworldScreen.OPTIONS,
        OverworldScreen.QUIT_CONFIRMATION,
    ),
)
def test_every_screen_respects_a_terminal_width_below_thirty(screen):
    lines = rendered(create_view(screen), width=24)

    assert all(len(line) <= 24 for line in lines)
    assert not any(line.startswith("+") for line in lines)


def test_character_screen_renders_exact_nondefault_hp_mana_and_super_resources():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.player_state.health.take_damage(9)
    assert game.player_state.mana_resource.spend(4) is True
    game.player_state.super_resource.gain(41)
    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.CHARACTER,
    )

    text = "\n".join(rendered(view))

    assert "HP 107/116" in text
    assert "Mana 42/46" in text
    assert "Super 41/100" in text


def test_map_renders_current_completed_and_remaining_markers_exactly():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.world_state.mark_encounter_defeated("surface_goblin_solo")
    game.overworld_state.advance_to(SECOND_SURFACE_NODE_ID)
    view = OverworldPresenter().build(game, screen=OverworldScreen.MAP)

    text = "\n".join(rendered(view))

    assert "OK [Encounter] Goblin Ambush" in text
    assert ">> [Encounter] Goblin Pair" in text
    assert ".. [Encounter] Goblin Warrior" in text
    assert "surface_goblin" not in text


@pytest.mark.parametrize(
    ("key", "action"),
    (
        ("c", OverworldAction.CHARACTER),
        ("i", OverworldAction.ITEMS),
        ("m", OverworldAction.MAP),
        ("o", OverworldAction.OPTIONS),
        ("e", OverworldAction.ENTER_ENCOUNTER),
    ),
)
def test_main_accepts_only_each_displayed_mnemonic(key, action):
    result, output = read(create_view(), [key])

    assert result == ChooseOverworldAction(action)
    assert output == []


def test_story_scene_renders_authored_dialogue_and_terminal_choice_is_shared_action():
    game = GameState(PlayerState(create_drifter("branoc")))
    scene = get_story_scene("m8_pair_scene_branoc_azhvielle")
    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.STORY_SCENE,
        story_scene_id=scene.scene_id,
        adventure_text=format_story_scene(scene),
    )

    text = "\n".join(rendered(view))
    action, output = read(view, ["1"])

    assert "The Cost Of A Warning" in text
    assert "This inscription is a warning about the record below it" in text
    assert "Read only the warning" in text
    assert action == ChooseOverworldAction(OverworldAction.STORY_CHOICE_ONE)
    assert output == []


def test_retry_mnemonic_is_available_only_when_retry_is_offered():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.overworld_state.set_contextual_route_phase(ContextualRoutePhase.RETRY)
    retry = OverworldPresenter().build(game)

    result, output = read(retry, ["r"])
    unavailable, unavailable_output = read(create_view(), ["r", "c"])

    assert result == ChooseOverworldAction(OverworldAction.RETRY)
    assert output == []
    assert unavailable == ChooseOverworldAction(OverworldAction.CHARACTER)
    assert unavailable_output == ["That option is not available."]


def test_encounter_mnemonic_is_rejected_when_no_contextual_action_is_offered():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.overworld_state.advance_to(SECOND_SURFACE_NODE_ID)
    paused = OverworldPresenter().build(game)

    result, output = read(paused, ["e", "c"])

    assert result == ChooseOverworldAction(OverworldAction.CHARACTER)
    assert output == ["That option is not available."]


def test_numeric_full_label_and_enum_aliases_are_rejected_for_main_commands():
    rejected = (
        "1",
        "2",
        "3",
        "4",
        "5",
        "character",
        "items",
        "map",
        "options",
        "enter encounter",
        "enter_encounter",
    )

    result, output = read(create_view(), (*rejected, "c"))

    assert result == ChooseOverworldAction(OverworldAction.CHARACTER)
    assert output == ["That option is not available."] * len(rejected)


def test_character_submenu_accepts_only_its_displayed_mnemonics():
    view = create_view(OverworldScreen.CHARACTER)

    result, output = read(view, ["weapon", "2", "w"])

    assert result == ChooseOverworldAction(OverworldAction.WEAPON)
    assert output == ["That option is not available."] * 2


def test_skills_numeric_input_translates_to_canonical_stat_and_disables_without_points():
    view = create_view(OverworldScreen.SKILLS)

    result, output = read(view, ["1", "b"])

    assert result == ChooseOverworldAction(OverworldAction.BACK)
    assert output == ["Earn Growth Points by leveling up."]


def test_skills_numeric_input_exposes_enabled_stat_increase():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.player_state.gain_experience(100)
    view = OverworldPresenter().build(game, screen=OverworldScreen.SKILLS)

    result, output = read(view, ["1"])

    assert result == ChoosePermanentStatIncrease("strength")
    assert output == []


def test_skills_commands_purchase_and_equip_exact_drifter_moves():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.player_state.gain_experience(1000)
    view = OverworldPresenter().build(game, screen=OverworldScreen.SKILLS)

    purchase, purchase_output = read(view, ["p6"])
    game.player_state.purchase_advancement("branoc_a01")
    view = OverworldPresenter().build(game, screen=OverworldScreen.SKILLS)
    equip, equip_output = read(view, ["e 5 2"])

    assert purchase == ChooseAdvancementPurchase("branoc", "branoc_a01")
    assert purchase_output == []
    assert equip == ChooseAdvancementEquip("branoc", "branoc_a01", slot=1)
    assert equip_output == []


def test_skills_render_maximum_and_enabled_controls():
    game = GameState(PlayerState(create_drifter("branoc")))
    game.player_state.gain_experience(100)
    game.player_state.character.permanent_stats.set_stat("strength", 100)
    view = OverworldPresenter().build(game, screen=OverworldScreen.SKILLS)

    text = "\n".join(rendered(view))

    assert "Growth Points: 3" in text
    assert "1. Strength" in text
    assert "[Maximum]" in text
    assert "[+1]" in text


def test_item_number_selects_the_item_without_exposing_its_key():
    view = create_view(OverworldScreen.ITEMS, "zhaivra")

    result, output = read(view, ["1"])

    assert isinstance(result, ChooseOverworldItem)
    assert result.selection_key == view.inventory.items[0].selection_key
    assert output == []


def test_healing_target_number_selects_the_explicit_drifter():
    supply = OverworldItemView(
        "carried-item:healing_potion",
        "Healing Potion",
        1,
        "Restores 40% HP.",
        location_label="Carried Pack",
    )
    view = OverworldView(
        screen=OverworldScreen.HEALING_TARGETS,
        location_label="Floor 1 Rest",
        adventure_text="Choose a Drifter to heal.",
        options=(OverworldOptionView(OverworldAction.BACK, "Back", True),),
        inventory=InventoryView(
            items=(supply,),
            selected_item_key=supply.selection_key,
        ),
        healing_targets=(
            SupplyHealingTargetView("azhvielle", "Azhvielle", 60, 100),
        ),
    )

    result, output = read(view, ["1"])

    assert result == ChooseOverworldHealingTarget("azhvielle")
    assert output == []


def test_item_display_name_is_not_a_hidden_selection_alias():
    view = create_view(OverworldScreen.ITEMS, "zhaivra")

    result, output = read(view, ["Ember Shard", "1"])

    assert isinstance(result, ChooseOverworldItem)
    assert output == ["That option is not available."]


def test_disabled_action_reports_reason_then_keeps_the_screen_open():
    view = create_view(OverworldScreen.ITEMS)

    result, output = read(view, ["c", "b"])

    assert result == ChooseOverworldAction(OverworldAction.BACK)
    assert output == ["Crafting is not yet available."]


def test_invalid_input_changes_no_view_and_requires_another_choice():
    view = create_view(OverworldScreen.OPTIONS)

    result, output = read(view, ["nonsense", "q"])

    assert result == ChooseOverworldAction(OverworldAction.QUIT)
    assert output == ["That option is not available."]


def test_quit_confirmation_uses_typed_confirm_and_cancel_inputs():
    view = create_view(OverworldScreen.QUIT_CONFIRMATION)

    confirm, _ = read(view, ["y"])
    cancel, _ = read(view, ["n"])

    assert confirm == ChooseOverworldAction(OverworldAction.CONFIRM)
    assert cancel == ChooseOverworldAction(OverworldAction.CANCEL)


def test_load_confirmation_renders_at_wide_and_narrow_widths():
    view = create_view(
        OverworldScreen.LOAD_CONFIRMATION,
        adventure_text="Load the saved session and replace the current session?",
    )

    for width in (50, 80):
        text = "\n".join(rendered(view, width=width))
        normalized = " ".join(text.split())
        assert "LOAD" in text
        assert (
            "Load the saved session and replace the current session?"
            in normalized
        )
        assert "Confirm" in text
        assert "Cancel" in text


def test_load_confirmation_uses_typed_confirm_and_cancel_inputs():
    view = create_view(OverworldScreen.LOAD_CONFIRMATION)

    confirm, _ = read(view, ["y"])
    cancel, _ = read(view, ["n"])

    assert confirm == ChooseOverworldAction(OverworldAction.CONFIRM)
    assert cancel == ChooseOverworldAction(OverworldAction.CANCEL)


def test_terminal_ui_rejects_non_overworld_views():
    ui = TerminalOverworldUI(interactive=False)

    with pytest.raises(TypeError, match="OverworldView"):
        ui.render(object())
    with pytest.raises(TypeError, match="OverworldView"):
        ui.read_input(object())


def test_region_portal_and_destination_choices_render_and_translate():
    game = completed_hub_game()
    presenter = OverworldPresenter()
    story_before = game.story_state.snapshot()
    portal = presenter.build(game, screen=OverworldScreen.REGION_PORTAL)
    portal_text = "\n".join(rendered(portal))

    assert "REGION PORTAL" in portal_text
    assert "1. Region 1" in portal_text
    region_input, _ = read(portal, ["1"])
    assert region_input == ChooseRegion("region_1")

    destinations = presenter.build(
        game,
        screen=OverworldScreen.REGION_DESTINATIONS,
        selected_region_id="region_1",
    )
    destination_text = "\n".join(rendered(destinations))
    assert "1. Floor I" in destination_text
    assert "Floor II" in destination_text
    assert "Clear Floor I first." in destination_text
    destination_input, _ = read(destinations, ["1"])
    assert destination_input == ChooseDestination("floor_one")
    assert game.story_state.snapshot() == story_before


def test_terminal_expedition_setup_renders_floor_four_report_categories():
    game = completed_hub_game()
    for drifter_id in ("joruun", "zhaivra"):
        assert game.party_state.recruit_companion(
            game.player_state,
            PlayerState(get_drifter_spec(drifter_id).create_character()),
            cost=0,
        )
    roster = tuple(
        member.character.profile.drifter_id for member in game.recruited_members
    )
    game.party_state.select_active_pair(
        ("branoc", "azhvielle"),
        recruited_ids=roster,
    )
    game.party_state._floor_one_cleared = True
    game.party_state._floor_two_cleared = True
    game.party_state._floor_three_cleared = True
    game.party_state._floor_four_cleared = True
    game.story_state.reveal_knowledge_fact(
        "m8_fact_drowned_reliquary",
        "confirmed",
    )

    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.EXPEDITION_SETUP,
    )
    text = "\n".join(rendered(view))

    for category in (
        "Material", "Equipment", "Recovery", "Scouting", "Story", "Elite"
    ):
        assert f"Floor IV | {category}" in text
