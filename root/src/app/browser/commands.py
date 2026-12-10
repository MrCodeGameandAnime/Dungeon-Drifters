"""Translate browser command records into authoritative application inputs."""

from app.commands.battle import (
    ChooseAction,
    ChooseHealingTarget,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseInventoryItem,
    ChooseMove,
    ChooseTarget,
    ConfirmInventoryUse,
    GoBack,
)
from app.commands.battle_intent import BattleIntent
from app.commands.overworld import (
    ChooseActivePair,
    ChooseDestination,
    ChooseBlacksmithInstallComponent,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseExpeditionPlan,
    ChooseExpeditionReport,
    ChooseAdvancementEquip,
    ChooseAdvancementPurchase,
    ChooseCompanion,
    ChooseFloorTwoBossHelper,
    ChooseRegion,
    ChooseCharacterTarget,
    ChooseMerchantCraftComponent,
    ChooseMerchantDismantle,
    ChooseMerchantImprove,
    ChooseMerchantTarget,
    ChooseMerchantTierV,
    ChooseHubBuyback,
    ChooseHubSupplyAction,
    ChooseAlchemyRecipe,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
    ChooseEquipmentInstance,
    EquipmentOperation,
    ChooseOverworldAction,
    ChooseOverworldHealingTarget,
    ChooseOverworldItem,
    ChoosePermanentStatIncrease,
    ChooseWeaponTarget,
)


def _required(command, key):
    if key not in command:
        raise ValueError("browser command requires " + key)
    return command[key]


def command_to_input(command):
    if not isinstance(command, dict):
        raise TypeError("browser command must be an object")
    kind = command.get("kind")
    if kind == "overworld_action":
        return ChooseOverworldAction(_required(command, "action"))
    if kind == "overworld_item":
        return ChooseOverworldItem(_required(command, "selection_key"))
    if kind == "overworld_healing_target":
        return ChooseOverworldHealingTarget(_required(command, "drifter_id"))
    if kind == "companion":
        return ChooseCompanion(
            _required(command, "drifter_id"),
            _required(command, "event_id"),
        )
    if kind == "floor_two_boss_helper":
        return ChooseFloorTwoBossHelper(_required(command, "drifter_id"))
    if kind == "active_pair":
        return ChooseActivePair(tuple(_required(command, "drifter_ids")))
    if kind == "region":
        return ChooseRegion(_required(command, "region_id"))
    if kind == "destination":
        return ChooseDestination(_required(command, "destination_id"))
    if kind == "discovery_searcher":
        return ChooseDiscoverySearcher(_required(command, "drifter_id"))
    if kind == "discovery_target":
        return ChooseDiscoveryTarget(_required(command, "drifter_id"))
    if kind == "expedition_plan":
        return ChooseExpeditionPlan(
            _required(command, "destination_floor_id"),
            _required(command, "category"),
        )
    if kind == "expedition_report":
        return ChooseExpeditionReport(_required(command, "report_id"))
    if kind == "character_target":
        return ChooseCharacterTarget(_required(command, "drifter_id"))
    if kind == "stat_increase":
        return ChoosePermanentStatIncrease(_required(command, "stat_name"))
    if kind == "advancement_purchase":
        return ChooseAdvancementPurchase(
            _required(command, "drifter_id"),
            _required(command, "skill_id"),
        )
    if kind == "advancement_equip":
        return ChooseAdvancementEquip(
            _required(command, "drifter_id"),
            _required(command, "move_id"),
            _required(command, "slot"),
        )
    if kind == "merchant_target":
        return ChooseMerchantTarget(_required(command, "drifter_id"))
    if kind == "merchant_improve":
        return ChooseMerchantImprove(
            _required(command, "target_drifter_id"),
            _required(command, "slot_id"),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "merchant_dismantle":
        return ChooseMerchantDismantle(
            _required(command, "target_drifter_id"),
            _required(command, "item_id"),
            command.get("quantity", 1),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "merchant_craft_component":
        return ChooseMerchantCraftComponent(
            _required(command, "target_drifter_id"),
            _required(command, "component_id"),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "merchant_tier_v":
        return ChooseMerchantTierV(
            _required(command, "target_drifter_id"),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "blacksmith_install_component":
        return ChooseBlacksmithInstallComponent(
            _required(command, "target_drifter_id"),
            _required(command, "component_id"),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "hub_buyback":
        return ChooseHubBuyback(
            _required(command, "sale_id"),
            command.get("quantity", 1),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "hub_supply":
        return ChooseHubSupplyAction(
            _required(command, "operation"),
            _required(command, "item_id"),
            command.get("expected_transaction_sequence", 0),
            command.get("quantity", 1),
        )
    if kind == "alchemy_recipe":
        return ChooseAlchemyRecipe(
            _required(command, "recipe_id"),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "weapon_target":
        return ChooseWeaponTarget(_required(command, "drifter_id"))
    if kind == "equipment_instance":
        return ChooseEquipmentInstance(_required(command, "instance_id"))
    if kind == "equipment_action":
        return ChooseEquipmentAction(
            _required(command, "target_drifter_id"),
            _required(command, "equipment_instance_id"),
            EquipmentOperation(_required(command, "operation")),
            command.get("modifier_instance_id"),
            command.get("affix_id"),
            command.get("expected_transaction_sequence", 0),
        )
    if kind == "equipment_confirmation":
        return ChooseEquipmentConfirmation(_required(command, "confirmed"))
    if kind == "action":
        return ChooseAction(_required(command, "intent"))
    if kind == "move":
        return ChooseMove(_required(command, "key"))
    if kind == "target":
        return ChooseTarget(_required(command, "target_id"))
    if kind == "healing_target":
        return ChooseHealingTarget(
            _required(command, "target_id"),
            command.get("item_id", "healing_potion"),
        )
    if kind == "inventory_item":
        return ChooseInventoryItem(_required(command, "item_id"))
    if kind == "inventory_command":
        return ChooseInventoryCommand(_required(command, "command"))
    if kind == "inventory_companion":
        return ChooseInventoryCompanion(_required(command, "item_id"))
    if kind == "inventory_confirm":
        return ConfirmInventoryUse(_required(command, "confirmed"))
    if kind == "back":
        return GoBack()
    if kind == "battle_intent":
        return BattleIntent(
            battle_id=_required(command, "battle_id"),
            expected_revision=_required(command, "expected_revision"),
            actor_instance_id=_required(command, "actor_instance_id"),
            action=_required(command, "action"),
            move_key=command.get("move_key"),
            target_instance_id=command.get("target_instance_id"),
            item_id=command.get("item_id"),
            inventory_action_id=command.get("inventory_action_id"),
        )
    raise ValueError("unknown browser command: " + str(kind))
