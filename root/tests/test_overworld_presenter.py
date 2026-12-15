import pytest

from app.content.catalog import get_drifter_spec, get_route_spec
from app.game.game_state import GameState
from app.items.armor_modifier import ArmorModifierInstance
from app.items.equipment import EquipmentInstance
from tests.content_test_support import SECOND_SURFACE_NODE_ID
from app.game.overworld_state import ContextualRoutePhase
from app.player.player_state import PlayerState
from app.player.progression import MAXIMUM_LEVEL
from app.player.run_items import owned_run_item_definitions
from app.presentation.overworld_models import (
    MapNodeState,
    OverworldAction,
    OverworldAvailabilityReason,
    OverworldScreen,
)
from app.presentation.overworld_presenter import OverworldPresenter, STAT_ORDER
from app.content.catalog import DRIFTER_SPECS, get_weapon_spec
from tests.game_test_support import (
    advance_surface_to,
    completed_hub_game,
    enter_floor_one_rest,
    recruited_pair_game,
    three_member_hub_game,
    hub_game,
)


def test_map_completion_uses_world_for_combat_and_overworld_for_rest():
    route_map = OverworldPresenter().build(
        hub_game(), screen=OverworldScreen.MAP,
    ).route_map

    assert tuple(node.state for node in route_map.nodes[:-1]) == (
        MapNodeState.COMPLETED,
    ) * 11
    assert route_map.nodes[-1].state is MapNodeState.CURRENT


def get_character_profiles():
    return DRIFTER_SPECS


def create_game(drifter_id="branoc"):
    return GameState(PlayerState(get_drifter_spec(drifter_id).create_character()))


def option(view, action):
    return next(value for value in view.options if value.action is action)


def test_main_view_uses_authored_labels_and_only_the_valid_contextual_action():
    game = create_game()
    presenter = OverworldPresenter()

    initial = presenter.build(game)
    game.overworld_state.set_contextual_route_phase(ContextualRoutePhase.RETRY)
    retry = presenter.build(game)
    game.overworld_state.advance_to(SECOND_SURFACE_NODE_ID)
    paused = presenter.build(game)
    game.overworld_state.advance_to(
        "surface_warrior_solo",
        contextual_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
    )
    game.overworld_state.advance_to("surface_rest_after_warrior_solo")
    rest_main = presenter.build(game)
    rest_screen = presenter.build(game, screen=OverworldScreen.REST)

    assert initial.location_label == "Goblin Ambush"
    assert [value.label for value in initial.options] == [
        "Character",
        "Items",
        "Map",
        "Options",
    ]
    assert (
        initial.contextual_route_option.action
        is OverworldAction.ENTER_ENCOUNTER
    )
    assert retry.options == initial.options
    assert paused.options == initial.options
    assert retry.contextual_route_option.action is OverworldAction.RETRY
    assert paused.contextual_route_option is None
    assert paused.location_label == "Goblin Pair"
    assert rest_main.contextual_route_option.action is OverworldAction.REST
    assert rest_screen.contextual_route_option.action is OverworldAction.SKIP_REST
    assert [option.label for option in rest_screen.options] == [
        "Rest",
        "Save",
        "Quit",
        "Menu",
    ]
    assert rest_screen.options[1].enabled is False
    assert initial.route_node_id == "surface_goblin_solo"
    assert paused.route_node_id == "surface_goblin_pair"


@pytest.mark.parametrize(
    ("node_id", "screen"),
    (
        ("surface_rest_after_warrior_solo", OverworldScreen.MAIN),
        ("surface_rest_after_warrior_solo", OverworldScreen.REST),
        ("surface_rest_after_shaman_pair", OverworldScreen.MAIN),
        ("surface_rest_after_shaman_pair", OverworldScreen.REST),
        ("surface_rest_before_goblin_lord", OverworldScreen.MAIN),
        ("surface_rest_before_goblin_lord", OverworldScreen.REST),
        ("surface_dungeon_entrance", OverworldScreen.HUB),
    ),
)
def test_route_location_identity_is_presented_from_authoritative_route_state(
    node_id, screen,
):
    game = create_game()
    if node_id == "surface_dungeon_entrance":
        game = hub_game()
    else:
        advance_surface_to(game, node_id)
    before = game.snapshot()

    view = OverworldPresenter().build(game, screen=screen)
    repeated = OverworldPresenter().build(game, screen=screen)

    assert view.route_id == "surface"
    assert view.route_node_id == node_id
    assert view.lead_drifter_id == "branoc"
    assert repeated.route_id == view.route_id
    assert repeated.route_node_id == view.route_node_id
    assert repeated.lead_drifter_id == view.lead_drifter_id
    assert game.snapshot() == before


def test_hub_location_label_is_preserved_in_secondary_menus():
    game = create_game()
    assert game.party_state.arrive_at_hub(game.player_state)
    presenter = OverworldPresenter()

    views = tuple(
        presenter.build(game, screen=screen)
        for screen in (
            OverworldScreen.CHARACTER,
            OverworldScreen.ITEMS,
            OverworldScreen.MAP,
            OverworldScreen.OPTIONS,
        )
    )

    assert tuple(view.location_label for view in views) == (
        "Floor 1 Hub",
        "Floor 1 Hub",
        "Floor 1 Hub",
        "Floor 1 Hub",
    )


def test_hub_routes_vendor_services_and_storage_to_distinct_menus():
    game = completed_hub_game()
    view = OverworldPresenter().build(game, screen=OverworldScreen.HUB)

    labels_by_action = {option.action.value: option.label for option in view.options}
    assert labels_by_action["vendors"] == "Vendors"
    assert labels_by_action["hub_inventory"] == "Hub Inventory"
    assert "merchant" not in labels_by_action


def test_vendor_views_expose_only_their_owned_actions():
    game = completed_hub_game()
    game.party_state.add_shared_gold(200)
    game.party_state.add_shared_items({
        "healing_potion": 2,
        "goblin_scrap": 1,
        "medicinal_herb": 1,
        "clean_water": 1,
    })
    assert game.party_state.load_carried_supplies({"healing_potion": 1})
    presenter = OverworldPresenter()

    merchant = presenter.build(game, screen=OverworldScreen.MERCHANT)
    assert merchant.merchant is None
    assert merchant.hub_economy.recipes == ()
    potion = next(item for item in merchant.hub_economy.items if item.item_id == "healing_potion")
    herb = next(item for item in merchant.hub_economy.items if item.item_id == "medicinal_herb")
    assert potion.can_buy and not potion.can_sell
    assert herb.can_buy and not herb.can_sell
    assert not potion.can_load and not potion.can_unload

    inventory = presenter.build(game, screen=OverworldScreen.HUB_INVENTORY)
    potion = next(item for item in inventory.hub_economy.items if item.item_id == "healing_potion")
    assert not potion.can_buy and not potion.can_sell
    assert potion.can_load and potion.can_unload

    alchemist = presenter.build(game, screen=OverworldScreen.ALCHEMIST)
    assert alchemist.hub_economy.items
    alchemist_herb = next(
        item for item in alchemist.hub_economy.items
        if item.item_id == "medicinal_herb"
    )
    assert alchemist_herb.can_buy and alchemist_herb.can_sell
    assert alchemist.hub_economy.recipes
    recipe = next(
        recipe for recipe in alchemist.hub_economy.recipes
        if recipe.recipe_id == "healing_potion"
    )
    assert recipe.can_craft is True
    assert recipe.ingredient_summary == ("Medicinal Herb x1", "Clean Water x1")
    assert recipe.output_summary == ("Healing Potion x1",)

    blacksmith = presenter.build(game, screen=OverworldScreen.BLACKSMITH)
    assert blacksmith.merchant is not None
    assert blacksmith.equipment is not None
    assert blacksmith.hub_economy is not None

    enchanter = presenter.build(game, screen=OverworldScreen.ENCHANTER)
    assert enchanter.equipment is not None
    assert enchanter.merchant is None
    assert enchanter.hub_economy is None


def test_alchemist_view_uses_portable_names_for_non_supply_inventory():
    game = completed_hub_game()
    game.party_state.add_shared_items({
        "goblin_scrap": 1,
        "grade_i_fiber": 2,
    })
    game.party_state.hub_economy_state.add_component(
        "sunder_spire_blade_reinforced", 1
    )

    view = OverworldPresenter().build(
        game, screen=OverworldScreen.ALCHEMIST
    )
    items = {item.item_id: item for item in view.hub_economy.items}

    assert items["goblin_scrap"].display_name == "Goblin Scrap"
    assert items["grade_i_fiber"].display_name == "Cord"
    assert (
        items["sunder_spire_blade_reinforced"].display_name
        == "Reinforced Blade and Guard"
    )


def test_items_separate_carried_supplies_from_storage_and_only_pack_is_usable():
    game = completed_hub_game()
    game.party_state.add_shared_items({"healing_potion": 2})
    assert game.party_state.load_carried_supplies({"healing_potion": 1})
    game.member_for_drifter_id("azhvielle").health.take_damage(30)
    presenter = OverworldPresenter()

    items = presenter.build(game, screen=OverworldScreen.ITEMS)
    potions = tuple(
        item for item in items.inventory.items
        if item.display_name == "Healing Potion"
    )
    selected_pack = presenter.build(
        game,
        screen=OverworldScreen.ITEMS,
        selected_item_key="carried-item:healing_potion",
    )

    assert [(item.quantity, item.location_label) for item in potions] == [
        (1, "Hub Storage"),
        (1, "Carried Pack"),
    ]
    assert tuple(
        item.location_label for item in potions if item.overworld_use_enabled
    ) == ("Carried Pack",)
    assert option(selected_pack, OverworldAction.USE).enabled


def test_two_member_completed_hub_offers_both_ordered_party_choices():
    game = completed_hub_game()
    presenter = OverworldPresenter()

    hub = presenter.build(game, screen=OverworldScreen.HUB)
    selection = presenter.build(game, screen=OverworldScreen.PARTY_SELECTION)

    assert option(hub, OverworldAction.SELECT_PARTY).enabled is True
    assert tuple(choice.drifter_ids for choice in selection.active_party_choices) == (
        ("branoc", "azhvielle"),
        ("azhvielle", "branoc"),
    )


def test_floor_two_is_offered_only_after_floor_one_clear():
    game = completed_hub_game()
    presenter = OverworldPresenter()

    before_clear = presenter.build(game, screen=OverworldScreen.HUB)
    assert not any(
        option.action is OverworldAction.START_FLOOR_TWO
        for option in before_clear.options
    )

    party = game.party_state
    party.start_floor_one_run()
    assert party.complete_floor_one_boss(game.active_party_members)

    after_clear = presenter.build(game, screen=OverworldScreen.HUB)
    assert option(after_clear, OverworldAction.START_FLOOR_ONE).enabled
    assert option(after_clear, OverworldAction.START_FLOOR_TWO).enabled


def test_skills_view_projects_exact_drifter_advancement_and_normal_move_loadout():
    game = completed_hub_game()
    branoc = game.member_for_drifter_id("branoc")
    branoc.gain_experience(1000)
    branoc.purchase_advancement("branoc_p01")
    branoc.purchase_advancement("branoc_a01")
    branoc.equip_normal_move("branoc_a01", slot=1)

    skills = OverworldPresenter().build(
        game,
        screen=OverworldScreen.SKILLS,
        selected_character_target_id="branoc",
    ).skills

    assert len(skills.advancement_options) == 24
    primary = next(
        row for row in skills.advancement_options
        if row.skill_id == "branoc_p01"
    )
    new_move = next(
        row for row in skills.advancement_options
        if row.skill_id == "branoc_a01"
    )
    assert primary.purchased is True
    assert primary.can_purchase is False
    assert new_move.purchased is True
    assert new_move.unlocked is True
    assert new_move.can_purchase is False
    locked = next(
        row for row in skills.advancement_options
        if row.skill_id == "branoc_a02"
    )
    assert locked.unlocked is False
    assert locked.can_purchase is False
    assert locked.blocked_reason == "Requires level 25"
    assert tuple((slot.slot, slot.move.move_id) for slot in skills.loadout) == (
        (0, "branoc_starting_crestgrave_reaping"),
        (1, "branoc_a01"),
        (2, "branoc_starting_brace"),
        (3, "branoc_starting_ironwake_dismemberment"),
    )
    assert any(move.move_id == "branoc_a01" for move in skills.available_moves)


@pytest.mark.parametrize("profile", get_character_profiles())
def test_all_drifter_views_expose_complete_authored_data_without_mutation(
    profile,
):
    player = PlayerState(profile.create_character())
    player.health.take_damage(7)
    assert player.mana_resource.spend(3) is True
    player.super_resource.gain(29)
    signature_weapon = player.get_equipped("weapon")
    player.inventory.add_item(signature_weapon)
    game = GameState(player)
    presenter = OverworldPresenter()
    before = game.snapshot()

    character = presenter.build(game, screen=OverworldScreen.CHARACTER)
    skills = presenter.build(game, screen=OverworldScreen.SKILLS)
    weapon = presenter.build(game, screen=OverworldScreen.WEAPON)
    inventory = presenter.build(game, screen=OverworldScreen.ITEMS)

    assert tuple(row.label for row in character.character.stats) == (
        "Strength",
        "Constitution",
        "Intelligence",
        "Spirit",
        "Dexterity",
        "Intuition",
    )
    permanent_stats = player.character.permanent_stats.as_dict()
    assert tuple(row.value for row in character.character.stats) == tuple(
        permanent_stats[name] for name, _ in STAT_ORDER
    )
    assert character.character.display_name == player.character.full_display_name
    assert character.character.archetype_label == player.character.archetype_name
    assert character.character.hp_current == player.health.current
    assert character.character.hp_maximum == player.health.maximum
    assert character.character.mana_current == player.mana_resource.current
    assert character.character.mana_maximum == player.mana_resource.maximum
    assert character.character.super_current == player.super_resource.current
    assert character.character.super_maximum == player.super_resource.maximum

    assert character.character.level == 1
    assert character.character.exp_current == 0
    assert character.character.exp_threshold == 100
    assert skills.skills.growth_points_available == 0
    assert skills.skills.growth_message == "Earn Growth Points by leveling up."
    assert tuple(row.stat_name for row in skills.skills.stats) == tuple(
        name for name, _ in STAT_ORDER
    )
    assert all(row.increase_visible for row in skills.skills.stats)
    assert all(not row.increase_enabled for row in skills.skills.stats)
    assert all(
        row.disabled_reason is OverworldAvailabilityReason.NO_GROWTH_POINTS
        for row in skills.skills.stats
    )
    assert tuple(
        (move.name, move.description) for move in skills.skills.moves
    ) == tuple(
        (move.name, move.description) for move in player.combat_moves
    )

    assert weapon.weapon.name == signature_weapon.name
    assert weapon.weapon.weapon_type == signature_weapon.weapon_type
    assert weapon.weapon.intended_wielder == signature_weapon.intended_wielder
    assert tuple(
        (bonus.label, bonus.amount) for bonus in weapon.weapon.bonuses
    ) == tuple(
        (label, signature_weapon.stat_bonuses[name])
        for name, label in STAT_ORDER
        if name in signature_weapon.stat_bonuses
    )
    assert weapon.weapon.description == signature_weapon.description
    assert len(weapon.weapon.components) == 4
    assert tuple(
        component.installed_component_id
        for component in weapon.weapon.components
    ) == tuple(
        slot.starting_component_id
        for slot in get_weapon_spec(signature_weapon.item_id).progression.slots
    )
    assert weapon.weapon.physical_identity is None
    assert weapon.weapon.mystical_identity is None

    expected_items = [
        (signature_weapon.name, 1, signature_weapon.description),
    ]
    expected_items.extend(
        (
            definition.display_name,
            player.character_run_state.item_quantity(definition.item_id),
            definition.description,
        )
        for definition in owned_run_item_definitions(
            player.character_run_state
        )
    )
    assert tuple(
        (item.display_name, item.quantity, item.description)
        for item in inventory.inventory.items
    ) == tuple(expected_items)

    assert game.snapshot() == before
    with pytest.raises(AttributeError):
        character.character.super_current = 0


def test_weapon_view_shows_installed_parts_and_blacksmith_offers_recipes():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    game = GameState(player)
    assert game.party_state.arrive_at_hub(player)
    game.party_state.add_shared_items({"grade_i_metal": 1})
    presenter = OverworldPresenter()

    weapon = presenter.build(game, screen=OverworldScreen.WEAPON).weapon
    grip = next(slot for slot in weapon.components if slot.slot_id == "grip_binding")
    assert grip.installed_component_id == "sunder_spire_grip"

    merchant = presenter.build(game, screen=OverworldScreen.BLACKSMITH).merchant
    blade_recipe = next(
        recipe
        for recipe in merchant.component_recipes
        if recipe.component_id == "sunder_spire_blade_reinforced"
    )
    assert blade_recipe.material_name == "Scrap metal"
    assert blade_recipe.material_cost == 1
    assert blade_recipe.can_craft is True
    assert blade_recipe.effect_summary == (
        "Crestgrave Reaping: Power +2, Accuracy -2",
        "Heavy identity +1",
    )


def test_blacksmith_grade_recipe_is_locked_until_its_floor_clear():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    game = GameState(player)
    assert game.party_state.arrive_at_hub(player)
    game.party_state.add_shared_items({"grade_ii_metal": 2})

    merchant = OverworldPresenter().build(
        game,
        screen=OverworldScreen.BLACKSMITH,
    ).merchant
    recipe = next(
        recipe
        for recipe in merchant.component_recipes
        if recipe.component_id == "m8_sunder_spire_blade_reinforced_grade_ii"
    )

    assert recipe.material_quantity == recipe.material_cost == 2
    assert recipe.can_craft is False
    assert recipe.blocked_reason == "requires_floor_two_cleared"


def test_blacksmith_tier_v_offer_reports_cost_chance_and_requirements():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    game = GameState(player)
    assert game.party_state.arrive_at_hub(player)
    game.party_state.add_crafting_experience(990)
    for slot_id in player.signature_weapon_state.slot_progress:
        player.signature_weapon_state.set_slot_progress(slot_id, 100)
    costs = {
        "grade_iv_metal": 12,
        "grade_iv_fiber": 12,
        "grade_iv_timber": 12,
        "grade_iv_cores": 12,
    }
    game.party_state.add_shared_items(costs)

    merchant = OverworldPresenter().build(
        game,
        screen=OverworldScreen.BLACKSMITH,
    ).merchant

    assert merchant.tier_v.can_attempt is True
    assert merchant.tier_v.completed is False
    assert merchant.tier_v.success_chance_percent == 20
    assert {
        material.item_id: (material.available, material.required)
        for material in merchant.tier_v.materials
    } == {item_id: (quantity, quantity) for item_id, quantity in costs.items()}


def test_installed_component_recipe_is_hidden_for_that_drifter():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    game = GameState(player)
    assert game.party_state.arrive_at_hub(player)
    installed_id = "sunder_spire_grip_braided"
    player.signature_weapon_state.install_component("grip_binding", installed_id)
    merchant = OverworldPresenter().build(
        game,
        screen=OverworldScreen.BLACKSMITH,
    ).merchant

    assert installed_id not in {
        recipe.component_id for recipe in merchant.component_recipes
    }


def test_component_recipe_visibility_is_independent_for_each_drifter():
    game = recruited_pair_game()
    lead = game.player_state
    lead.signature_weapon_state.install_component(
        "blade_guard",
        "sunder_spire_blade_reinforced",
    )
    game.party_state.add_shared_items({"grade_i_metal": 1})

    companion_merchant = OverworldPresenter().build(
        game,
        screen=OverworldScreen.BLACKSMITH,
        selected_merchant_target_id="azhvielle",
    ).merchant

    assert companion_merchant.selected_target_id == "azhvielle"
    assert "needle_focus_fitted" in {
        recipe.component_id for recipe in companion_merchant.component_recipes
    }


def test_weapon_component_view_explains_its_combat_and_identity_effects():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    game = GameState(player)
    assert game.party_state.arrive_at_hub(player)
    player.signature_weapon_state.install_component(
        "blade_guard",
        "sunder_spire_blade_reinforced",
    )

    weapon = OverworldPresenter().build(
        game,
        screen=OverworldScreen.WEAPON,
    ).weapon
    blade = next(slot for slot in weapon.components if slot.slot_id == "blade_guard")

    assert blade.installed_component_id == "sunder_spire_blade_reinforced"
    assert blade.installed_effect_summary == (
        "Crestgrave Reaping: Power +2, Accuracy -2",
        "Heavy identity +1",
    )


def test_skills_view_reports_effective_move_values_after_component_install():
    player = PlayerState(get_drifter_spec("branoc").create_character())
    player.signature_weapon_state.install_component(
        "blade_guard",
        "sunder_spire_blade_reinforced",
    )
    game = GameState(player)

    skills = OverworldPresenter().build(
        game,
        screen=OverworldScreen.SKILLS,
    ).skills
    move = next(
        move for move in skills.moves if move.name == "Crestgrave Reaping"
    )

    assert move.power == 11
    assert move.accuracy == 90


def test_items_view_includes_shared_dropped_and_crafting_items():
    game = create_game()
    game.party_state.add_shared_items({"goblin_scrap": 3, "grade_i_metal": 1})

    inventory = OverworldPresenter().build(
        game,
        screen=OverworldScreen.ITEMS,
    ).inventory

    assert tuple(
        (item.selection_key, item.display_name, item.quantity)
        for item in inventory.items
        if item.selection_key.startswith("shared-item:")
    ) == (
        ("shared-item:goblin_scrap", "Goblin Scrap", 3),
        ("shared-item:grade_i_metal", "Scrap metal", 1),
    )


def test_character_progression_presents_zero_and_partial_exp_without_mutation():
    game = create_game()
    presenter = OverworldPresenter()

    zero = presenter.build(game, screen=OverworldScreen.CHARACTER).character
    game.player_state.exp_state.current = 40
    partial = presenter.build(game, screen=OverworldScreen.CHARACTER).character

    assert zero.exp_current == 0
    assert zero.exp_threshold == 100
    assert zero.exp_fill_bps == 0
    assert partial.exp_current == 40
    assert partial.exp_threshold == 100
    assert partial.exp_fill_bps == 4_000


def test_character_progression_presents_level_cap_without_dividing_by_none():
    game = create_game()
    game.player_state.level_state.current = MAXIMUM_LEVEL
    game.player_state.exp_state.current = 0

    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.CHARACTER,
    ).character

    assert view.level == MAXIMUM_LEVEL
    assert view.exp_current == 0
    assert view.exp_threshold is None
    assert view.exp_fill_bps == 10_000


def test_skills_present_live_growth_points_and_stat_availability():
    game = create_game()
    player = game.player_state
    player.gain_experience(100)
    player.character.permanent_stats.set_stat("constitution", 100)
    weapon_bonus = player.get_equipped("weapon").stat_bonuses.get("strength", 0)

    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.SKILLS,
    ).skills

    assert view.growth_points_available == 3
    assert view.growth_message == (
        "Spend 1 Growth Point to increase one permanent stat by 1."
    )
    assert all(
        row.increase_enabled
        for row in view.stats
        if row.stat_name != "constitution"
    )
    constitution = next(row for row in view.stats if row.stat_name == "constitution")
    strength = next(row for row in view.stats if row.stat_name == "strength")
    assert constitution.disabled_reason is OverworldAvailabilityReason.STAT_AT_MAXIMUM
    assert not constitution.increase_enabled
    assert strength.value == player.character.permanent_stats.strength
    assert strength.value != player.effective_stat("strength")
    assert player.effective_stat("strength") == strength.value + weapon_bonus


def test_equipment_view_does_not_reinterpret_internal_equipment_slots():
    view = OverworldPresenter().build(
        create_game(),
        screen=OverworldScreen.EQUIPMENT,
    )

    assert view.equipment.pendant.label == "Pendant"
    assert view.equipment.pendant.item_name == "Empty"
    assert view.equipment.ring.label == "Ring"
    assert view.equipment.ring.item_name == "Empty"
    assert view.equipment.benefits == ("None",)
    assert "Off Hand" not in repr(view)
    assert "Body" not in repr(view)


def test_equipment_view_offers_all_recruits_at_an_unresolved_safe_rest():
    game = three_member_hub_game()
    enter_floor_one_rest(game)

    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.EQUIPMENT,
        selected_character_target_id="joruun",
    )

    assert tuple(target.drifter_id for target in view.equipment.targets) == (
        "branoc",
        "azhvielle",
        "joruun",
    )
    assert view.equipment.selected_target_id == "joruun"


def test_equipment_view_disables_floor_one_equip_outside_saveable_rest():
    game = completed_hub_game()
    assert game.party_state.start_floor_one_run() == 100
    game.overworld_state.begin_route("floor_one")
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000854",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_04",
        secured=True,
        stat_bonuses={"constitution": 1},
    )
    game.party_state.add_equipment_instance(armor)

    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.EQUIPMENT,
        selected_equipment_instance_id=armor.instance_id,
    )
    equip = next(action for action in view.equipment.actions if action.operation == "equip")

    assert equip.enabled is False
    assert equip.disabled_reason == "save_checkpoint_required"


def test_equipment_view_offers_armor_actions_but_keeps_accessories_static():
    game = completed_hub_game()
    armor = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000851",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_02",
        secured=True,
        stat_bonuses={"constitution": 1},
    )
    ring = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000852",
        definition_id="iron_ring",
        source_id="fixed_ring_reward_01",
        secured=True,
        stat_bonuses={"intuition": 1},
    )
    modifier = ArmorModifierInstance.create(
        instance_id="00000000-0000-4000-8000-000000000853",
        definition_id="bastion_grade_i",
        source_id="floor_two_reward_modifier_01",
        secured=True,
    )
    game.party_state.add_equipment_instance(armor)
    game.party_state.add_equipment_instance(ring)
    game.party_state.add_modifier_instance(modifier)
    presenter = OverworldPresenter()

    armor_view = presenter.build(
        game,
        screen=OverworldScreen.EQUIPMENT,
        selected_equipment_instance_id=armor.instance_id,
    ).equipment
    ring_view = presenter.build(
        game,
        screen=OverworldScreen.EQUIPMENT,
        selected_equipment_instance_id=ring.instance_id,
    ).equipment

    assert {action.operation for action in armor_view.actions} == {"equip"}
    blacksmith_view = presenter.build(
        game,
        screen=OverworldScreen.BLACKSMITH,
        selected_equipment_instance_id=armor.instance_id,
    ).equipment
    enchanter_view = presenter.build(
        game,
        screen=OverworldScreen.ENCHANTER,
        selected_equipment_instance_id=armor.instance_id,
    ).equipment

    assert {action.operation for action in blacksmith_view.actions} == {
        "upgrade",
        "advance_rarity",
        "sell",
        "dismantle",
    }
    assert {action.operation for action in enchanter_view.actions} == {
        "extract",
        "affix",
    }
    assert armor_view.pendant.label == "Pendant"
    assert [(item.display_name, item.grade) for item in armor_view.modifiers] == [
        ("Bastion", "I")
    ]
    assert {action.operation for action in ring_view.actions} == {"equip"}


def test_equipment_benefits_add_same_stat_across_equipped_pieces():
    game = completed_hub_game()
    helm = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000855",
        definition_id="field_helm",
        source_id="floor_two_reward_armor_05",
        secured=True,
        stat_bonuses={"constitution": 2},
    )
    chest = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000856",
        definition_id="field_chest",
        source_id="floor_two_reward_armor_06",
        secured=True,
        stat_bonuses={"constitution": 3},
    )
    unequipped = EquipmentInstance.create(
        instance_id="00000000-0000-4000-8000-000000000857",
        definition_id="field_boots",
        source_id="floor_two_reward_armor_07",
        secured=True,
        stat_bonuses={"dexterity": 1},
    )
    for item in (helm, chest, unequipped):
        game.party_state.add_equipment_instance(item)
    game.player_state.set_equipped_equipment_ids(
        {
            "helm": helm.instance_id,
            "chest": chest.instance_id,
            "gloves": None,
            "boots": None,
            "ring": None,
            "pendant": None,
        }
    )

    view = OverworldPresenter().build(
        game,
        screen=OverworldScreen.EQUIPMENT,
        selected_equipment_instance_id=unequipped.instance_id,
    )

    assert view.equipment.benefits == ("Constitution +5",)


def test_zh_aivra_items_are_selected_and_inspected_without_mutation():
    game = create_game("zhaivra")
    presenter = OverworldPresenter()
    before = game.snapshot()

    inventory = presenter.build(game, screen=OverworldScreen.ITEMS)
    ember = next(item for item in inventory.inventory.items if item.display_name == "Ember Shard")
    selected = presenter.build(
        game,
        screen=OverworldScreen.ITEMS,
        selected_item_key=ember.selection_key,
    )
    inspected = presenter.build(
        game,
        screen=OverworldScreen.ITEM_INSPECT,
        selected_item_key=ember.selection_key,
    )

    assert [item.display_name for item in inventory.inventory.items] == [
        "Ember Shard",
        "Deep Coal",
        "Night Berry",
    ]
    assert option(inventory, OverworldAction.INSPECT).enabled is False
    assert option(selected, OverworldAction.INSPECT).enabled is True
    assert option(selected, OverworldAction.USE).enabled is False
    assert (
        option(selected, OverworldAction.USE).disabled_reason
        is OverworldAvailabilityReason.NO_OVERWORLD_USE
    )
    assert inspected.inventory.inspected_item.description.startswith("A heat-bearing")
    assert game.snapshot() == before


def test_empty_inventory_and_disabled_item_actions_are_explicit():
    view = OverworldPresenter().build(
        create_game(),
        screen=OverworldScreen.ITEMS,
    )

    assert view.inventory.items == ()
    assert option(view, OverworldAction.CRAFT).enabled is False
    assert option(view, OverworldAction.INSPECT).enabled is False
    assert option(view, OverworldAction.USE).enabled is False
    assert option(view, OverworldAction.BACK).enabled is True


def test_map_is_complete_read_only_and_marks_exact_current_and_completed_nodes():
    game = create_game()
    game.world_state.mark_encounter_defeated("surface_goblin_solo")
    game.overworld_state.advance_to(SECOND_SURFACE_NODE_ID)

    view = OverworldPresenter().build(game, screen=OverworldScreen.MAP)

    assert len(view.route_map.nodes) == 12
    assert view.route_map.nodes[0].state is MapNodeState.COMPLETED
    assert view.route_map.nodes[1].state is MapNodeState.CURRENT
    assert sum(node.kind_label == "Rest" for node in view.route_map.nodes) == 3
    assert view.route_map.nodes[-2].kind_label == "Boss"
    assert view.route_map.nodes[-1].kind_label == "Dungeon"
    assert option(view, OverworldAction.INSPECT).enabled is True
    assert view.route_node_id == SECOND_SURFACE_NODE_ID
    assert "surface_" not in repr(view.route_map)


def test_map_uses_overworld_state_as_the_rest_completion_owner():
    game = create_game()
    game.overworld_state.record_resolved_rest_node(
        "surface_rest_after_warrior_solo"
    )
    game.world_state.mark_encounter_defeated(
        "surface_rest_after_shaman_pair"
    )

    view = OverworldPresenter().build(game, screen=OverworldScreen.MAP)
    states = {
        node.display_label: node.state for node in view.route_map.nodes
    }

    assert states["Woodland Rest"] is MapNodeState.COMPLETED
    assert states["Ritual Clearing Rest"] is MapNodeState.REMAINING
    assert states["Final Approach Rest"] is MapNodeState.REMAINING
    assert view.route_node_id == "surface_goblin_solo"
    assert "surface_rest" not in " ".join(states)


def test_floor_two_map_uses_route_progress_for_completed_battle_nodes():
    game = completed_hub_game()
    assert game.party_state.start_floor_one_run() == 100
    assert game.party_state.complete_floor_one_boss(game.active_party_members)
    assert game.party_state.start_floor_two_run(
        run_id_factory=lambda: "map-progress-run"
    ) == 100
    route = get_route_spec("floor_two")
    game.overworld_state.begin_route(route.route_id)
    for current in route.nodes[1:4]:
        game.overworld_state.advance_to(
            current.node_id,
            contextual_phase=ContextualRoutePhase.ENTER_ENCOUNTER,
        )

    view = OverworldPresenter().build(game, screen=OverworldScreen.MAP)

    assert view.route_map.nodes[0].state is MapNodeState.COMPLETED
    assert view.route_map.nodes[2].state is MapNodeState.COMPLETED
    assert view.route_map.nodes[3].state is MapNodeState.CURRENT
    assert view.route_map.nodes[4].state is MapNodeState.REMAINING


@pytest.mark.parametrize(
    ("rest_node_id", "rest_label", "successor_id", "successor_label"),
    (
        (
            "surface_rest_after_warrior_solo",
            "Woodland Rest",
            "surface_warrior_pair",
            "Warrior Patrol",
        ),
        (
            "surface_rest_after_shaman_pair",
            "Ritual Clearing Rest",
            "surface_elite_patrol",
            "Elite Patrol",
        ),
        (
            "surface_rest_before_goblin_lord",
            "Final Approach Rest",
            "surface_goblin_lord",
            "Goblin Lord",
        ),
    ),
    ids=("woodland", "ritual_clearing", "final_approach"),
)
def test_map_marks_each_rest_completed_only_after_resolution(
    rest_node_id,
    rest_label,
    successor_id,
    successor_label,
):
    game = create_game()
    advance_surface_to(game, rest_node_id)

    before = OverworldPresenter().build(game, screen=OverworldScreen.MAP)
    before_states = {
        node.display_label: node.state for node in before.route_map.nodes
    }
    assert before_states[rest_label] is MapNodeState.CURRENT

    game.overworld_state.record_resolved_rest_node(rest_node_id)
    game.overworld_state.advance_to(successor_id)
    after = OverworldPresenter().build(game, screen=OverworldScreen.MAP)
    after_states = {
        node.display_label: node.state for node in after.route_map.nodes
    }

    assert after_states[rest_label] is MapNodeState.COMPLETED
    assert after_states[successor_label] is MapNodeState.CURRENT
    assert before.route_node_id == rest_node_id
    assert after.route_node_id == successor_id
    assert "surface_" not in repr(before.route_map)
    assert "surface_" not in repr(after.route_map)


def test_options_and_quit_confirmation_follow_the_approved_hierarchy():
    presenter = OverworldPresenter()
    game = create_game()

    options = presenter.build(game, screen=OverworldScreen.OPTIONS)
    confirmation = presenter.build(
        game,
        screen=OverworldScreen.QUIT_CONFIRMATION,
    )

    assert [value.label for value in options.options] == [
        "Save",
        "Quit",
        "Load",
        "Back",
    ]
    assert option(options, OverworldAction.SAVE).enabled is False
    assert option(options, OverworldAction.LOAD).enabled is False
    assert option(options, OverworldAction.QUIT).enabled is True
    assert [value.action for value in confirmation.options] == [
        OverworldAction.CONFIRM,
        OverworldAction.CANCEL,
    ]


def test_presenter_rebuilds_are_pure_and_return_independent_immutable_views():
    game = create_game("zhaivra")
    presenter = OverworldPresenter()
    before = game.snapshot()

    first = presenter.build(game, screen=OverworldScreen.ITEMS)
    second = presenter.build(game, screen=OverworldScreen.ITEMS)

    assert first == second
    assert first is not second
    assert first.inventory is not second.inventory
    assert game.snapshot() == before
    with pytest.raises(AttributeError):
        first.location_label = "Changed"


@pytest.mark.parametrize(
    ("screen", "populated_field"),
    (
        (OverworldScreen.MAIN, None),
        (OverworldScreen.CHARACTER, "character"),
        (OverworldScreen.SKILLS, "skills"),
        (OverworldScreen.WEAPON, "weapon"),
        (OverworldScreen.EQUIPMENT, "equipment"),
        (OverworldScreen.ITEMS, "inventory"),
        (OverworldScreen.ITEM_INSPECT, "inventory"),
        (OverworldScreen.MAP, "route_map"),
        (OverworldScreen.MAP_INSPECT, "encounter_inspection"),
        (OverworldScreen.OPTIONS, None),
        (OverworldScreen.QUIT_CONFIRMATION, None),
    ),
)
def test_each_screen_exposes_only_its_approved_screen_specific_model(
    screen,
    populated_field,
):
    game = create_game("zhaivra")
    selected_key = None
    if screen is OverworldScreen.ITEM_INSPECT:
        items_view = OverworldPresenter().build(
            game,
            screen=OverworldScreen.ITEMS,
        )
        selected_key = items_view.inventory.items[0].selection_key

    view = OverworldPresenter().build(
        game,
        screen=screen,
        selected_item_key=selected_key,
    )
    fields = (
        "character",
        "skills",
        "weapon",
        "equipment",
        "inventory",
        "route_map",
        "encounter_inspection",
    )

    assert tuple(
        field for field in fields if getattr(view, field) is not None
    ) == (() if populated_field is None else (populated_field,))


def test_all_deferred_and_illegal_presentation_controls_remain_disabled():
    presenter = OverworldPresenter()
    game = create_game("zhaivra")
    skills = presenter.build(game, screen=OverworldScreen.SKILLS)
    items = presenter.build(game, screen=OverworldScreen.ITEMS)
    selected = presenter.build(
        game,
        screen=OverworldScreen.ITEMS,
        selected_item_key=items.inventory.items[0].selection_key,
    )
    route_map = presenter.build(game, screen=OverworldScreen.MAP)
    options = presenter.build(game, screen=OverworldScreen.OPTIONS)

    assert all(not row.increase_enabled for row in skills.skills.stats)
    assert option(items, OverworldAction.CRAFT).enabled is False
    assert option(selected, OverworldAction.USE).enabled is False
    assert option(route_map, OverworldAction.INSPECT).enabled is True
    assert option(options, OverworldAction.SAVE).enabled is False
    assert option(options, OverworldAction.LOAD).enabled is False
