"""Renderer-neutral overworld commands."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TypeAlias, Union


__all__ = (
    "OverworldAction",
    "ChooseOverworldAction",
    "ChooseOverworldItem",
    "ChooseOverworldHealingTarget",
    "ChoosePermanentStatIncrease",
    "ChooseAdvancementPurchase",
    "ChooseAdvancementEquip",
    "ChooseCompanion",
    "ChooseFloorTwoBossHelper",
    "ChooseActivePair",
    "ChooseRegion",
    "ChooseDestination",
    "ChooseDiscoverySearcher",
    "ChooseDiscoveryTarget",
    "ChooseExpeditionPlan",
    "ChooseExpeditionReport",
    "ChooseMerchantTarget",
    "HubSupplyOperation",
    "ChooseHubSupplyAction",
    "ChooseHubBuyback",
    "ChooseBlacksmithInstallComponent",
    "ChooseAlchemyRecipe",
    "ChooseCharacterTarget",
    "ChooseMerchantImprove",
    "ChooseMerchantDismantle",
    "ChooseMerchantCraftComponent",
    "ChooseMerchantTierV",
    "ChooseWeaponTarget",
    "EquipmentOperation",
    "ChooseEquipmentInstance",
    "ChooseEquipmentAction",
    "ChooseEquipmentConfirmation",
    "OverworldInput",
)


class OverworldAction(StrEnum):
    CHARACTER = "character"
    ITEMS = "items"
    MAP = "map"
    OPTIONS = "options"
    SKILLS = "skills"
    RESPEC = "respec"
    WEAPON = "weapon"
    EQUIPMENT = "equipment"
    VENDORS = "vendors"
    HUB_INVENTORY = "hub_inventory"
    MERCHANT = "merchant"
    BLACKSMITH = "blacksmith"
    ENCHANTER = "enchanter"
    ALCHEMIST = "alchemist"
    CRAFT = "craft"
    INSPECT = "inspect"
    USE = "use"
    SAVE = "save"
    LOAD = "load"
    QUIT = "quit"
    BACK = "back"
    CONFIRM = "confirm"
    CANCEL = "cancel"
    ENTER_ENCOUNTER = "enter_encounter"
    RETRY = "retry"
    REST = "rest"
    SKIP_REST = "skip_rest"
    MENU = "menu"
    RECRUIT_COMPANION = "recruit_companion"
    CHOOSE_FLOOR_TWO_HELPER = "choose_floor_two_helper"
    SELECT_PARTY = "select_party"
    READY = "ready"
    RETURN_TO_HUB = "return_to_hub"
    START_FLOOR_ONE = "start_floor_one"
    START_FLOOR_TWO = "start_floor_two"
    FINALIZE_FLOOR_TWO_CLEAR = "finalize_floor_two_clear"
    START_FLOOR_THREE = "start_floor_three"
    FINALIZE_FLOOR_THREE_CLEAR = "finalize_floor_three_clear"
    FINALIZE_FLOOR_FOUR_CLEAR = "finalize_floor_four_clear"
    FINALIZE_FLOOR_FIVE_APPROACH = "finalize_floor_five_approach"
    CHALLENGE_ASHEN_REGENT = "challenge_ashen_regent"
    FINALIZE_FLOOR_FIVE_REUNION = "finalize_floor_five_reunion"
    SET_OUT = "set_out"
    EXTRACT = "extract"
    RETURN_WITH_TALISMAN = "return_with_talisman"
    SEARCH_SITE = "search_site"
    CLAIM_DISCOVERY = "claim_discovery"
    EXPEDITIONS = "expeditions"
    START_EXPEDITION = "start_expedition"
    PREPARE_EXPEDITION_FLOOR_ONE = "prepare_expedition_floor_one"
    PREPARE_EXPEDITION_FLOOR_TWO = "prepare_expedition_floor_two"
    PREPARE_EXPEDITION_FLOOR_FOUR = "prepare_expedition_floor_four"
    PREPARE_EXPEDITION_FLOOR_FIVE_APPROACH = "prepare_expedition_floor_five_approach"
    REGION_PORTAL = "region_portal"
    DROWNED_RELIQUARY_BRIEFING = "drowned_reliquary_briefing"
    OPEN_PAIR_STORY = "open_pair_story"
    OPEN_ARCHIVE_MEMORY = "open_archive_memory"
    OPEN_RELIQUARY_ECHO = "open_reliquary_echo"
    STORY_CHOICE_ONE = "story_choice_one"
    STORY_CHOICE_TWO = "story_choice_two"
    STORY_CONTINUE = "story_continue"


@dataclass(frozen=True)
class ChooseOverworldAction:
    action: OverworldAction

    def __post_init__(self):
        object.__setattr__(self, "action", OverworldAction(self.action))


@dataclass(frozen=True)
class ChooseOverworldItem:
    selection_key: str

    def __post_init__(self):
        if not isinstance(self.selection_key, str) or not self.selection_key.strip():
            raise ValueError("selection_key must be a nonempty string")


@dataclass(frozen=True)
class ChooseOverworldHealingTarget:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


@dataclass(frozen=True)
class ChoosePermanentStatIncrease:
    stat_name: str

    def __post_init__(self):
        if not isinstance(self.stat_name, str) or not self.stat_name.strip():
            raise ValueError("stat_name must be a nonempty string")


@dataclass(frozen=True)
class ChooseAdvancementPurchase:
    drifter_id: str
    skill_id: str

    def __post_init__(self):
        for name in ("drifter_id", "skill_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")


@dataclass(frozen=True)
class ChooseAdvancementEquip:
    drifter_id: str
    move_id: str
    slot: int

    def __post_init__(self):
        for name in ("drifter_id", "move_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        if isinstance(self.slot, bool) or not isinstance(self.slot, int):
            raise TypeError("slot must be an integer")
        if not 0 <= self.slot < 4:
            raise ValueError("normal move slot must be between 0 and 3")


@dataclass(frozen=True)
class ChooseCompanion:
    drifter_id: str
    event_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")
        if not isinstance(self.event_id, str) or not self.event_id.strip():
            raise ValueError("event_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseFloorTwoBossHelper:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseActivePair:
    drifter_ids: tuple[str, str]

    def __post_init__(self):
        if not isinstance(self.drifter_ids, tuple) or len(self.drifter_ids) != 2:
            raise ValueError("drifter_ids must contain exactly two IDs")
        for drifter_id in self.drifter_ids:
            if not isinstance(drifter_id, str) or not drifter_id.strip():
                raise ValueError("drifter IDs must be nonempty strings")


@dataclass(frozen=True)
class ChooseRegion:
    region_id: str

    def __post_init__(self):
        if not isinstance(self.region_id, str) or not self.region_id.strip():
            raise ValueError("region_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseDestination:
    destination_id: str

    def __post_init__(self):
        if (
            not isinstance(self.destination_id, str)
            or not self.destination_id.strip()
        ):
            raise ValueError("destination_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseDiscoverySearcher:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseDiscoveryTarget:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseExpeditionPlan:
    destination_floor_id: str
    category: str

    def __post_init__(self):
        for name in ("destination_floor_id", "category"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")


@dataclass(frozen=True)
class ChooseExpeditionReport:
    report_id: str

    def __post_init__(self):
        if not isinstance(self.report_id, str) or not self.report_id.strip():
            raise ValueError("report_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseMerchantTarget:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


class HubSupplyOperation(StrEnum):
    BUY = "buy"
    SELL = "sell"
    LOAD = "load"
    UNLOAD = "unload"


@dataclass(frozen=True)
class ChooseHubSupplyAction:
    operation: HubSupplyOperation
    item_id: str
    expected_transaction_sequence: int = 0
    quantity: int = 1

    def __post_init__(self):
        object.__setattr__(self, "operation", HubSupplyOperation(self.operation))
        if not isinstance(self.item_id, str) or not self.item_id.strip():
            raise ValueError("item_id must be a nonempty string")
        _validate_transaction_sequence(self.expected_transaction_sequence)
        _validate_quantity(self.quantity)


@dataclass(frozen=True)
class ChooseHubBuyback:
    sale_id: str
    quantity: int = 1
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        if not isinstance(self.sale_id, str) or not self.sale_id.strip():
            raise ValueError("sale_id must be a nonempty string")
        _validate_quantity(self.quantity)
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseBlacksmithInstallComponent:
    target_drifter_id: str
    component_id: str
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        for name in ("target_drifter_id", "component_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseAlchemyRecipe:
    recipe_id: str
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        if not isinstance(self.recipe_id, str) or not self.recipe_id.strip():
            raise ValueError("recipe_id must be a nonempty string")
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseCharacterTarget:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseMerchantImprove:
    target_drifter_id: str
    slot_id: str
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        for name in ("target_drifter_id", "slot_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseMerchantDismantle:
    target_drifter_id: str
    item_id: str
    quantity: int = 1
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        for name in ("target_drifter_id", "item_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int):
            raise TypeError("quantity must be an integer")
        if self.quantity < 1:
            raise ValueError("quantity must be positive")
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseMerchantCraftComponent:
    target_drifter_id: str
    component_id: str
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        for name in ("target_drifter_id", "component_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseMerchantTierV:
    target_drifter_id: str
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        if not isinstance(self.target_drifter_id, str) or not self.target_drifter_id.strip():
            raise ValueError("target_drifter_id must be a nonempty string")
        _validate_transaction_sequence(self.expected_transaction_sequence)


def _validate_transaction_sequence(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("transaction sequence must be a nonnegative integer")


def _validate_quantity(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("quantity must be an integer")
    if value < 1:
        raise ValueError("quantity must be positive")


@dataclass(frozen=True)
class ChooseWeaponTarget:
    drifter_id: str

    def __post_init__(self):
        if not isinstance(self.drifter_id, str) or not self.drifter_id.strip():
            raise ValueError("drifter_id must be a nonempty string")


class EquipmentOperation(StrEnum):
    EQUIP = "equip"
    UPGRADE = "upgrade"
    ADVANCE_RARITY = "advance_rarity"
    EXTRACT = "extract"
    AFFIX = "affix"
    APPLY_LEARNED_AFFIX = "apply_learned_affix"
    SELL = "sell"
    DISMANTLE = "dismantle"


@dataclass(frozen=True)
class ChooseEquipmentInstance:
    instance_id: str

    def __post_init__(self):
        if not isinstance(self.instance_id, str) or not self.instance_id.strip():
            raise ValueError("instance_id must be a nonempty string")


@dataclass(frozen=True)
class ChooseEquipmentAction:
    target_drifter_id: str
    equipment_instance_id: str
    operation: EquipmentOperation
    modifier_instance_id: str | None = None
    affix_id: str | None = None
    expected_transaction_sequence: int = 0

    def __post_init__(self):
        object.__setattr__(self, "operation", EquipmentOperation(self.operation))
        for name in ("target_drifter_id", "equipment_instance_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string")
        if self.modifier_instance_id is not None and (
            not isinstance(self.modifier_instance_id, str)
            or not self.modifier_instance_id.strip()
        ):
            raise ValueError("modifier_instance_id must be nonempty when provided")
        if self.affix_id is not None and (
            not isinstance(self.affix_id, str) or not self.affix_id.strip()
        ):
            raise ValueError("affix_id must be nonempty when provided")
        if (self.operation is EquipmentOperation.AFFIX) != (
            self.modifier_instance_id is not None
        ):
            raise ValueError("only stored affix actions require a modifier instance")
        if (self.operation is EquipmentOperation.APPLY_LEARNED_AFFIX) != (
            self.affix_id is not None
        ):
            raise ValueError("only learned affix actions require an affix ID")
        if self.modifier_instance_id is not None and self.affix_id is not None:
            raise ValueError("stored and learned affix targets are mutually exclusive")
        _validate_transaction_sequence(self.expected_transaction_sequence)


@dataclass(frozen=True)
class ChooseEquipmentConfirmation:
    confirmed: bool

    def __post_init__(self):
        if not isinstance(self.confirmed, bool):
            raise TypeError("confirmed must be a boolean")


OverworldInput: TypeAlias = Union[
    ChooseOverworldAction,
    ChooseOverworldItem,
    ChooseOverworldHealingTarget,
    ChoosePermanentStatIncrease,
    ChooseAdvancementPurchase,
    ChooseAdvancementEquip,
    ChooseCompanion,
    ChooseFloorTwoBossHelper,
    ChooseActivePair,
    ChooseRegion,
    ChooseDestination,
    ChooseDiscoverySearcher,
    ChooseDiscoveryTarget,
    ChooseExpeditionPlan,
    ChooseExpeditionReport,
    ChooseCharacterTarget,
    ChooseMerchantTarget,
    ChooseHubSupplyAction,
    ChooseHubBuyback,
    ChooseBlacksmithInstallComponent,
    ChooseAlchemyRecipe,
    ChooseMerchantImprove,
    ChooseMerchantDismantle,
    ChooseMerchantCraftComponent,
    ChooseMerchantTierV,
    ChooseWeaponTarget,
    ChooseEquipmentInstance,
    ChooseEquipmentAction,
    ChooseEquipmentConfirmation,
]
