"""Persistent shared party and dungeon progress state."""

from enum import StrEnum
from uuid import UUID, uuid4

from app.content.catalog import DRIFTER_SPECS
from app.content.weapon_progression_spec import (
    MAX_CRAFTING_EXPERIENCE,
    crafting_level_for_experience,
)
from app.player.player_state import PlayerState
from app.items.equipment import EquipmentInstance
from app.items.armor_modifier import ArmorModifierInstance
from app.content.hub_economy import get_supply_item
from app.content.vendor_catalog import FIRST_CLEAR_REWARDS
from app.game.floor_two_boss_helper import (
    floor_two_replay_requires_available_helper,
)
from app.game.hub_economy_state import HubEconomyState
from app.game.outing_rewards import (
    OutingRewards,
    floor_five_approach_payout,
    secured_xp_awards as calculate_secured_xp_awards,
    standard_floor_payout,
)
from app.game.run_event_validation import (
    nonnegative_int as _nonnegative,
    run_event_key as _run_event_key,
    valid_run_id as _valid_run_id,
    validate_run_event,
    validate_run_event_history,
)
from app.game.value_validation import item_stacks as _item_stacks
from app.snapshot import to_plain_value


COMPANION_RECRUITMENT_COST = 65
MAX_CARRIED_SUPPLY_UNITS = 6
_FLOOR_ONE_REPLAY_XP_RATES = (50, 40, 30, 20)
_FLOOR_ONE_MINIMUM_REPLAY_XP_RATE = 20


class DungeonPhase(StrEnum):
    OUTSIDE = "outside"
    HUB = "hub"
    PARTY_READY = "party_ready"
    OUTING = "outing"
    EXTRACTION = "extraction"
    COMPLETE = "complete"


class PartyState:
    def __init__(self):
        self._companions = ()
        self._active_drifter_ids = ()
        self._equipment_instances = []
        self._modifier_instances = []
        self._shared_gold = 0
        self._shared_items = {}
        self._carried_items = {}
        self._crafting_experience = 0
        self._tutorial_complete = False
        self._phase = DungeonPhase.OUTSIDE
        self._outing_rewards = OutingRewards()
        self._floor_one_cleared = False
        self._floor_one_runs_started_after_clear = 0
        self._outing_xp_multiplier_percent = 100
        self._floor_two_cleared = False
        self._floor_two_runs_started_after_clear = 0
        self._floor_two_run_id = None
        self._floor_two_outing_xp_multiplier_percent = 100
        self._floor_three_cleared = False
        self._floor_three_runs_started_after_clear = 0
        self._floor_three_run_id = None
        self._floor_three_outing_xp_multiplier_percent = 100
        self._floor_four_runs_started_after_clear = 0
        self._floor_four_run_id = None
        self._floor_four_outing_xp_multiplier_percent = 100
        self._floor_four_cleared = False
        self._floor_five_cleared = False
        self._region_two_unlocked = False
        self._floor_five_approach_run_id = None
        self._floor_five_reunion_run_id = None
        self._resolved_run_events = []
        self._hub_economy = HubEconomyState()

    @property
    def companions(self):
        return self._companions

    @property
    def active_drifter_ids(self):
        return self._active_drifter_ids

    @property
    def equipment_instances(self):
        return tuple(self._equipment_instances)

    def add_equipment_instance(self, instance):
        if not isinstance(instance, EquipmentInstance):
            raise TypeError("instance must be an EquipmentInstance")
        if any(
            existing.instance_id == instance.instance_id
            for existing in self._equipment_instances
        ):
            raise ValueError("equipment instance ID is already owned")
        self._equipment_instances.append(instance)
        return instance

    def equipment_instance(self, instance_id):
        for instance in self._equipment_instances:
            if instance.instance_id == instance_id:
                return instance
        raise ValueError(f"equipment instance is not owned: {instance_id}")

    def replace_equipment_instance(self, instance):
        if not isinstance(instance, EquipmentInstance):
            raise TypeError("instance must be an EquipmentInstance")
        for index, existing in enumerate(self._equipment_instances):
            if existing.instance_id == instance.instance_id:
                self._equipment_instances[index] = instance
                return instance
        raise ValueError(f"equipment instance is not owned: {instance.instance_id}")

    @property
    def modifier_instances(self):
        return tuple(self._modifier_instances)

    def add_modifier_instance(self, instance):
        if not isinstance(instance, ArmorModifierInstance):
            raise TypeError("instance must be an ArmorModifierInstance")
        if any(
            existing.instance_id == instance.instance_id
            for existing in self._modifier_instances
        ):
            raise ValueError("modifier instance ID is already owned")
        if any(
            item.instance_id == instance.instance_id
            for item in self._equipment_instances
        ):
            raise ValueError("modifier ID collides with an equipment instance")
        self._modifier_instances.append(instance)
        return instance

    def modifier_instance(self, instance_id):
        for instance in self._modifier_instances:
            if instance.instance_id == instance_id:
                return instance
        raise ValueError(f"modifier instance is not owned: {instance_id}")

    def remove_modifier_instance(self, instance_id):
        for index, instance in enumerate(self._modifier_instances):
            if instance.instance_id == instance_id:
                return self._modifier_instances.pop(index)
        raise ValueError(f"modifier instance is not owned: {instance_id}")

    def remove_equipment_instance(self, instance_id):
        for index, instance in enumerate(self._equipment_instances):
            if instance.instance_id == instance_id:
                return self._equipment_instances.pop(index)
        raise ValueError(f"equipment instance is not owned: {instance_id}")

    def secure_outing_equipment(self):
        if self._phase not in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}:
            return False
        self._secure_unsecured_equipment()
        return True

    @property
    def shared_gold(self):
        return self._shared_gold

    @property
    def shared_items(self):
        return dict(self._shared_items)

    @property
    def carried_items(self):
        return dict(self._carried_items)

    @property
    def carried_item_units(self):
        return sum(self._carried_items.values())

    @property
    def crafting_experience(self):
        return self._crafting_experience

    @property
    def crafting_level(self):
        return crafting_level_for_experience(self.crafting_experience)

    def add_crafting_experience(self, amount):
        amount = _nonnegative("crafting experience", amount)
        old_level = self.crafting_level
        self._crafting_experience = min(
            MAX_CRAFTING_EXPERIENCE,
            self._crafting_experience + amount,
        )
        return self.crafting_level - old_level

    @property
    def tutorial_complete(self):
        return self._tutorial_complete

    @property
    def phase(self):
        return self._phase

    @property
    def outing_rewards(self):
        return self._outing_rewards

    def secured_outing_payout(self, *, partial=False):
        if not isinstance(partial, bool):
            raise TypeError("partial must be a boolean")
        party_size = len(self._active_drifter_ids)
        if self._floor_five_approach_run_id is not None:
            return floor_five_approach_payout(
                self._outing_rewards,
                active_party_size=party_size,
                partial=partial,
            )
        if self._floor_four_run_id is not None:
            multiplier = self._floor_four_outing_xp_multiplier_percent
        elif self._floor_three_run_id is not None:
            multiplier = self._floor_three_outing_xp_multiplier_percent
        elif self._floor_two_run_id is not None:
            multiplier = self._floor_two_outing_xp_multiplier_percent
        else:
            multiplier = self.outing_xp_multiplier_percent
        return standard_floor_payout(
            self._outing_rewards,
            active_party_size=party_size,
            xp_multiplier_percent=multiplier,
            partial=partial,
        )

    @property
    def floor_one_cleared(self):
        return self._floor_one_cleared

    @property
    def floor_one_runs_started_after_clear(self):
        return self._floor_one_runs_started_after_clear

    @property
    def outing_xp_multiplier_percent(self):
        return self._outing_xp_multiplier_percent

    @property
    def floor_two_cleared(self):
        return self._floor_two_cleared

    @property
    def floor_two_runs_started_after_clear(self):
        return self._floor_two_runs_started_after_clear

    @property
    def floor_two_run_id(self):
        return self._floor_two_run_id

    @property
    def floor_two_boss_reward_committed(self):
        return self._floor_two_run_id is not None and any(
            event["run_id"] == self._floor_two_run_id
            and event["node_id"] == "floor_two_battle_10"
            and event["kind"] == "encounter_rewards"
            for event in self._resolved_run_events
        )

    @property
    def floor_two_outing_xp_multiplier_percent(self):
        return self._floor_two_outing_xp_multiplier_percent

    @property
    def floor_three_cleared(self):
        return self._floor_three_cleared

    @property
    def floor_three_runs_started_after_clear(self):
        return self._floor_three_runs_started_after_clear

    @property
    def floor_three_run_id(self):
        return self._floor_three_run_id

    @property
    def floor_three_outing_xp_multiplier_percent(self):
        return self._floor_three_outing_xp_multiplier_percent

    @property
    def floor_four_runs_started_after_clear(self):
        return self._floor_four_runs_started_after_clear

    @property
    def floor_four_run_id(self):
        return self._floor_four_run_id

    @property
    def floor_four_outing_xp_multiplier_percent(self):
        return self._floor_four_outing_xp_multiplier_percent

    @property
    def floor_four_boss_reward_committed(self):
        return self._floor_four_run_id is not None and any(
            event["run_id"] == self._floor_four_run_id
            and event["node_id"] == "floor_four_battle_10"
            and event["kind"] == "encounter_rewards"
            for event in self._resolved_run_events
        )

    @property
    def floor_five_approach_final_reward_committed(self):
        return self._floor_five_approach_run_id is not None and any(
            event["run_id"] == self._floor_five_approach_run_id
            and event["floor_id"] == "floor_five"
            and event["node_id"] == "floor_five_battle_06"
            and event["kind"] == "encounter_rewards"
            for event in self._resolved_run_events
        )

    @property
    def floor_four_cleared(self):
        return self._floor_four_cleared

    @property
    def floor_five_cleared(self):
        return self._floor_five_cleared

    @property
    def region_two_unlocked(self):
        return self._region_two_unlocked

    @property
    def floor_five_approach_run_id(self):
        return self._floor_five_approach_run_id

    @property
    def floor_five_reunion_run_id(self):
        return self._floor_five_reunion_run_id

    @property
    def floor_five_reunion_boss_reward_committed(self):
        return self._floor_five_reunion_run_id is not None and any(
            event["run_id"] == self._floor_five_reunion_run_id
            and event["floor_id"] == "floor_five"
            and event["node_id"] == "floor_five_reunion_battle_01"
            and event["kind"] == "encounter_rewards"
            for event in self._resolved_run_events
        )

    def record_floor_four_clear(self):
        if (
            self._floor_four_cleared
            or not self._floor_three_cleared
            or not self._tutorial_complete
            or len(self._companions) != 3
        ):
            return False
        self._floor_four_cleared = True
        return True

    def record_floor_five_clear(self):
        if self._floor_five_cleared or not self._floor_four_cleared:
            return False
        self._floor_five_cleared = True
        return True

    def unlock_region_two(self):
        if self._region_two_unlocked or not self._floor_five_cleared:
            return False
        self._region_two_unlocked = True
        return True

    @property
    def active_run_id(self):
        return (
            self._floor_five_reunion_run_id
            or self._floor_five_approach_run_id
            or self._floor_four_run_id
            or self._floor_three_run_id
            or self._floor_two_run_id
        )

    @property
    def active_run_floor_id(self):
        if (
            self._floor_five_reunion_run_id is not None
            or self._floor_five_approach_run_id is not None
        ):
            return "floor_five"
        if self._floor_four_run_id is not None:
            return "floor_four"
        if self._floor_three_run_id is not None:
            return "floor_three"
        if self._floor_two_run_id is not None:
            return "floor_two"
        return None

    @property
    def active_run_route_id(self):
        if self._floor_five_reunion_run_id is not None:
            return "floor_five_reunion"
        if self._floor_five_approach_run_id is not None:
            return "floor_five_approach"
        if self._floor_four_run_id is not None:
            return "floor_four"
        if self._floor_three_run_id is not None:
            return "floor_three"
        if self._floor_two_run_id is not None:
            return "floor_two"
        return None

    @property
    def floor_three_boss_reward_committed(self):
        return self._floor_three_run_id is not None and any(
            event["run_id"] == self._floor_three_run_id
            and event["node_id"] == "floor_three_battle_10"
            and event["kind"] == "encounter_rewards"
            for event in self._resolved_run_events
        )

    @property
    def floor_two_boss_helper_id(self):
        run_id = self._floor_two_run_id
        if run_id is None:
            return None
        for event in self._resolved_run_events:
            if (
                event["run_id"] == run_id
                and event["kind"] == "boss_helper_selection"
            ):
                return event["result"]["drifter_id"]
        return None

    @property
    def resolved_run_events(self):
        return tuple(to_plain_value(event, "party.resolved_run_events") for event in self._resolved_run_events)

    @property
    def hub_economy(self):
        return self._hub_economy.snapshot()

    @property
    def hub_economy_state(self):
        return self._hub_economy

    def initialize_vendor_stock(self, recruited_drifter_ids):
        self._hub_economy.initialize_unlocked_stock(
            recruited_drifter_ids=recruited_drifter_ids,
            floor_one_cleared=self.floor_one_cleared,
            floor_two_cleared=self.floor_two_cleared,
            floor_three_cleared=self.floor_three_cleared,
            floor_four_cleared=self.floor_four_cleared,
        )

    def settle_active_outing(self):
        settled = self._hub_economy.settle_outing()
        if settled is None:
            return False
        self._return_to_hub_visit(settled_outing=settled)
        return True

    def _return_to_hub_visit(self, *, settled_outing=None):
        self._hub_economy.begin_hub_visit()
        self.initialize_vendor_stock(
            tuple(
                drifter_id
                for member in self._companions
                if (drifter_id := _optional_drifter_id(member)) is not None
            )
        )
        if settled_outing is not None:
            self._hub_economy.replenish_for_qualifying_return(
                settled_outing,
                recruited_drifter_ids=tuple(
                    drifter_id
                    for member in self._companions
                    if (drifter_id := _optional_drifter_id(member)) is not None
                ),
                floor_one_cleared=self.floor_one_cleared,
                floor_two_cleared=self.floor_two_cleared,
                floor_three_cleared=self.floor_three_cleared,
                floor_four_cleared=self.floor_four_cleared,
            )

    def _settle_outing_for_hub_return(self):
        settled = self._hub_economy.settle_outing()
        self._return_to_hub_visit(settled_outing=settled)

    def _begin_m65_outing(self, floor_id):
        self._hub_economy.begin_outing(floor_id)

    def arrive_at_hub(self, lead):
        _require_player_state(lead, "lead")
        if self._phase is not DungeonPhase.OUTSIDE:
            return False

        route_gold = lead.gold
        if not lead.spend_gold(route_gold):
            return False
        self._shared_gold += route_gold
        self._phase = DungeonPhase.HUB
        self.initialize_vendor_stock(
            tuple(
                drifter_id
                for member in (lead,) + self._companions
                if (drifter_id := _optional_drifter_id(member)) is not None
            )
        )
        self._hub_economy.begin_hub_visit()
        return True

    def recruit_companion(
        self,
        lead,
        companion,
        *,
        cost=COMPANION_RECRUITMENT_COST,
    ):
        _require_player_state(lead, "lead")
        _require_player_state(companion, "companion")
        lead_id = _drifter_id(lead)
        companion_id = _drifter_id(companion)
        cost = _nonnegative("recruitment cost", cost)
        if companion_id == lead_id:
            raise ValueError("the lead Drifter cannot be recruited as a companion")
        if any(_drifter_id(member) == companion_id for member in self._companions):
            raise ValueError("the Drifter was already recruited")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("a companion can only be recruited at the hub")
        if len(self._companions) >= 3:
            raise ValueError("the permanent roster is full")
        if self._shared_gold < cost:
            return False

        first_companion = not self._companions
        self._shared_gold -= cost
        self._companions = self._companions + (companion,)
        self.initialize_vendor_stock(
            (lead_id, companion_id)
            + tuple(_drifter_id(member) for member in self._companions[:-1])
        )
        if first_companion and not self._tutorial_complete:
            self._set_active_drifter_ids((lead_id, companion_id))
            self._phase = DungeonPhase.PARTY_READY
        return True

    def recruit_floor_two_companion(
        self,
        companion,
        *,
        recruited_ids,
        cost=COMPANION_RECRUITMENT_COST,
    ):
        _require_player_state(companion, "companion")
        if self._floor_two_run_id is None or self._phase is not DungeonPhase.OUTING:
            raise ValueError("Floor 2 recruitment requires an active run")
        if not isinstance(recruited_ids, (tuple, list)):
            raise TypeError("recruited_ids must be a sequence of canonical IDs")
        roster_ids = tuple(
            _canonical_id(value, "recruited Drifter ID")
            for value in recruited_ids
        )
        if len(roster_ids) != len(set(roster_ids)):
            raise ValueError("recruited Drifter IDs must be unique")
        companion_id = _drifter_id(companion)
        if companion_id in roster_ids:
            raise ValueError("the Drifter was already recruited")
        if len(roster_ids) >= 4:
            raise ValueError("the permanent roster is full")
        if not set(self._active_drifter_ids).issubset(roster_ids):
            raise ValueError("active Drifters must belong to the recruited roster")
        cost = _nonnegative("recruitment cost", cost)
        if self._shared_gold < cost:
            return False

        self._shared_gold -= cost
        self._companions = self._companions + (companion,)
        self.initialize_vendor_stock(roster_ids + (companion_id,))
        return True

    def select_active_pair(self, drifter_ids, *, recruited_ids):
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("the active pair can only change at the Hub")
        if not isinstance(drifter_ids, (tuple, list)) or len(drifter_ids) != 2:
            raise ValueError("an active pair must contain exactly two Drifters")
        if not isinstance(recruited_ids, (tuple, list)):
            raise TypeError("recruited_ids must be a sequence of canonical IDs")
        selected = tuple(_canonical_id(value, "active Drifter ID") for value in drifter_ids)
        recruited = tuple(
            _canonical_id(value, "recruited Drifter ID")
            for value in recruited_ids
        )
        if len(recruited) != len(set(recruited)):
            raise ValueError("recruited Drifter IDs must be unique")
        if len(selected) != len(set(selected)):
            raise ValueError("an active pair cannot contain the same Drifter twice")
        if any(drifter_id not in recruited for drifter_id in selected):
            raise ValueError("an active Drifter must be recruited")
        self._set_active_drifter_ids(selected)

    def _set_active_drifter_ids(self, drifter_ids):
        values = tuple(_canonical_id(value, "active Drifter ID") for value in drifter_ids)
        if not 1 <= len(values) <= 2:
            raise ValueError("the active party must contain one or two Drifters")
        if len(values) != len(set(values)):
            raise ValueError("active Drifter IDs must be unique")
        self._active_drifter_ids = values

    def add_shared_gold(self, amount):
        self._shared_gold += _nonnegative("gold amount", amount)

    def spend_shared_gold(self, amount):
        amount = _nonnegative("gold amount", amount)
        if self._shared_gold < amount:
            return False
        self._shared_gold -= amount
        return True

    def add_shared_items(self, items):
        additions = _item_stacks(items)
        for item_id, quantity in additions.items():
            self._shared_items[item_id] = (
                self._shared_items.get(item_id, 0) + quantity
            )

    def spend_shared_items(self, costs):
        costs = _item_stacks(costs)
        if any(
            self._shared_items.get(item_id, 0) < quantity
            for item_id, quantity in costs.items()
        ):
            return False
        remaining = dict(self._shared_items)
        for item_id, quantity in costs.items():
            balance = remaining[item_id] - quantity
            if balance:
                remaining[item_id] = balance
            else:
                del remaining[item_id]
        self._shared_items = remaining
        return True

    def load_carried_supplies(self, items):
        if self._phase not in {DungeonPhase.HUB, DungeonPhase.PARTY_READY}:
            return False
        items = _item_stacks(items)
        if any(
            (spec := get_supply_item(item_id)) is None or not spec.carryable
            for item_id in items
        ):
            return False
        if self.carried_item_units + sum(items.values()) > MAX_CARRIED_SUPPLY_UNITS:
            return False
        if not self.spend_shared_items(items):
            return False
        for item_id, quantity in items.items():
            self._carried_items[item_id] = (
                self._carried_items.get(item_id, 0) + quantity
            )
        return True

    def consume_carried_supplies(self, costs):
        costs = _item_stacks(costs)
        if any(
            self._carried_items.get(item_id, 0) < quantity
            for item_id, quantity in costs.items()
        ):
            return False
        remaining = dict(self._carried_items)
        for item_id, quantity in costs.items():
            balance = remaining[item_id] - quantity
            if balance:
                remaining[item_id] = balance
            else:
                del remaining[item_id]
        self._carried_items = remaining
        return True

    def restore_carried_supplies_checkpoint(self, items):
        checkpoint = _item_stacks(items)
        if sum(checkpoint.values()) > MAX_CARRIED_SUPPLY_UNITS:
            raise ValueError("carried supplies exceed the six-unit capacity")
        if any(
            (spec := get_supply_item(item_id)) is None or not spec.carryable
            for item_id in checkpoint
        ):
            raise ValueError("carried supplies must contain only carryable items")
        self._carried_items = checkpoint

    def use_healing_potion(self, target, *, deployed_members):
        if self._phase not in {
            DungeonPhase.HUB,
            DungeonPhase.PARTY_READY,
            DungeonPhase.OUTING,
        }:
            return False
        if not (
            self._is_floor_two_helper_party(deployed_members)
            or self._is_floor_three_boss_party(deployed_members)
            or self._is_floor_five_reunion_boss_party(deployed_members)
        ):
            self._validate_party_members(deployed_members)
        if not isinstance(target, PlayerState) or not any(
            target is member for member in deployed_members
        ):
            return False
        item = get_supply_item("healing_potion")
        if (
            item is None
            or item.healing_percent <= 0
            or not target.health.is_alive()
            or target.health.current >= target.health.maximum
            or self._carried_items.get(item.item_id, 0) < 1
        ):
            return False
        amount = target.health.maximum * item.healing_percent // 100
        if amount <= 0:
            return False
        if not self.consume_carried_supplies({item.item_id: 1}):
            return False
        target.health.heal(amount)
        return True

    def use_mana_potion(self, target, *, deployed_members):
        if self._phase not in {
            DungeonPhase.HUB,
            DungeonPhase.PARTY_READY,
            DungeonPhase.OUTING,
        }:
            return False
        if not (
            self._is_floor_two_helper_party(deployed_members)
            or self._is_floor_three_boss_party(deployed_members)
            or self._is_floor_five_reunion_boss_party(deployed_members)
        ):
            self._validate_party_members(deployed_members)
        if not isinstance(target, PlayerState) or not any(
            target is member for member in deployed_members
        ):
            return False
        item = get_supply_item("mana_potion")
        if (
            item is None
            or item.mana_restore_percent <= 0
            or not target.health.is_alive()
            or target.mana_resource.current >= target.mana_resource.maximum
            or self._carried_items.get(item.item_id, 0) < 1
        ):
            return False
        amount = target.mana_resource.maximum * item.mana_restore_percent // 100
        if amount <= 0:
            return False
        if not self.consume_carried_supplies({item.item_id: 1}):
            return False
        target.mana_resource.restore(amount)
        return True

    def _is_floor_two_helper_party(self, party_members):
        if (
            not isinstance(party_members, tuple)
            or len(party_members) != 3
            or self._phase is not DungeonPhase.OUTING
            or self._floor_two_run_id is None
        ):
            return False
        helper_id = self.floor_two_boss_helper_id
        return (
            helper_id is not None
            and tuple(_drifter_id(member) for member in party_members)
            == self._active_drifter_ids + (helper_id,)
        )

    def _is_floor_three_boss_party(self, party_members):
        if (
            not isinstance(party_members, tuple)
            or len(party_members) != 4
            or self._floor_three_run_id is None
            or self._phase is not DungeonPhase.OUTING
            or len(self._companions) != 3
            or not all(isinstance(member, PlayerState) for member in party_members)
        ):
            return False
        drifter_ids = tuple(_drifter_id(member) for member in party_members)
        expected_ids = {profile.drifter_id for profile in DRIFTER_SPECS}
        return (
            len(set(drifter_ids)) == 4
            and set(drifter_ids) == expected_ids
            and set(self._active_drifter_ids).issubset(drifter_ids)
        )

    def _is_floor_five_reunion_boss_party(self, party_members):
        if (
            not isinstance(party_members, tuple)
            or len(party_members) != 4
            or self._floor_five_reunion_run_id is None
            or self._phase is not DungeonPhase.OUTING
            or len(self._companions) != 3
            or not all(isinstance(member, PlayerState) for member in party_members)
        ):
            return False
        drifter_ids = tuple(_drifter_id(member) for member in party_members)
        expected_ids = {profile.drifter_id for profile in DRIFTER_SPECS}
        return (
            len(set(drifter_ids)) == 4
            and set(drifter_ids) == expected_ids
            and set(self._active_drifter_ids).issubset(drifter_ids)
        )

    def unload_carried_supplies(self, items):
        if self._phase not in {DungeonPhase.HUB, DungeonPhase.PARTY_READY}:
            return False
        items = _item_stacks(items)
        if any(
            (spec := get_supply_item(item_id)) is None or not spec.carryable
            for item_id in items
        ):
            return False
        if not self.consume_carried_supplies(items):
            return False
        for item_id, quantity in items.items():
            self._shared_items[item_id] = self._shared_items.get(item_id, 0) + quantity
        return True

    def return_carried_supplies(self):
        self.add_shared_items(self._carried_items)
        self._carried_items = {}

    def discard_carried_supplies(self):
        self._carried_items = {}

    def begin_outing(self):
        if self._phase is not DungeonPhase.PARTY_READY:
            return False
        self._hub_economy.leave_hub()
        self._outing_rewards = OutingRewards()
        self._phase = DungeonPhase.OUTING
        return True

    def start_floor_one_run(self):
        if not self.tutorial_complete:
            raise ValueError("the tutorial must be complete before Floor 1")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("a Floor 1 run can only start from the Hub")
        if len(self._active_drifter_ids) != 2:
            raise ValueError("a Floor 1 run requires the two-Drifter party")

        self._begin_m65_outing("floor_one")

        rate = 100
        if self.floor_one_cleared:
            rate = _FLOOR_ONE_REPLAY_XP_RATES[
                min(
                    self._floor_one_runs_started_after_clear,
                    len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                )
            ]
            rate = max(rate, _FLOOR_ONE_MINIMUM_REPLAY_XP_RATE)
            self._floor_one_runs_started_after_clear += 1

        self._outing_rewards = OutingRewards()
        self._outing_xp_multiplier_percent = rate
        self._phase = DungeonPhase.OUTING
        return rate

    def start_floor_two_run(self, *, run_id_factory=uuid4):
        if not callable(run_id_factory):
            raise TypeError("run_id_factory must be callable")
        if not self.tutorial_complete or not self.floor_one_cleared:
            raise ValueError("Floor 1 must be cleared before Floor 2")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("a Floor 2 run can only start from the Hub")
        if len(self._active_drifter_ids) != 2:
            raise ValueError("a Floor 2 run requires the two-Drifter party")
        if (
            self.floor_two_cleared
            and floor_two_replay_requires_available_helper(
                self._active_drifter_ids
            )
        ):
            raise ValueError(
                "a Floor 2 replay requires an active pair that leaves D3 or D4 available"
            )
        run_id = run_id_factory()
        if isinstance(run_id, UUID):
            run_id = str(run_id)
        if not _valid_run_id(run_id):
            raise ValueError("run ID must be a non-empty lowercase token")
        self._begin_m65_outing("floor_two")
        rate = 100
        if self.floor_two_cleared:
            rate = _FLOOR_ONE_REPLAY_XP_RATES[
                min(
                    self._floor_two_runs_started_after_clear,
                    len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                )
            ]
            rate = max(rate, _FLOOR_ONE_MINIMUM_REPLAY_XP_RATE)
            self._floor_two_runs_started_after_clear += 1

        self._floor_two_run_id = run_id
        self._floor_two_outing_xp_multiplier_percent = rate
        self._outing_rewards = OutingRewards()
        self._phase = DungeonPhase.OUTING
        return rate

    def start_floor_three_run(self, *, run_id_factory=uuid4):
        if not callable(run_id_factory):
            raise TypeError("run_id_factory must be callable")
        if not self.tutorial_complete or not self.floor_two_cleared:
            raise ValueError("Floor 2 must be cleared before Floor 3")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("a Floor 3 run can only start from the Hub")
        if len(self._active_drifter_ids) != 2:
            raise ValueError("a Floor 3 run requires the two-Drifter active pair")
        if len(self._companions) != 3:
            raise ValueError("Floor 3 requires four permanent Drifters")
        run_id = run_id_factory()
        if isinstance(run_id, UUID):
            run_id = str(run_id)
        if not _valid_run_id(run_id):
            raise ValueError("run ID must be a non-empty lowercase token")
        self._begin_m65_outing("floor_three")
        rate = 100
        if self.floor_three_cleared:
            rate = _FLOOR_ONE_REPLAY_XP_RATES[
                min(
                    self._floor_three_runs_started_after_clear,
                    len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                )
            ]
            rate = max(rate, _FLOOR_ONE_MINIMUM_REPLAY_XP_RATE)
            self._floor_three_runs_started_after_clear += 1

        self._floor_three_run_id = run_id
        self._floor_three_outing_xp_multiplier_percent = rate
        self._outing_rewards = OutingRewards()
        self._resolved_run_events = []
        self._phase = DungeonPhase.OUTING
        return rate

    def start_floor_four_run(self, *, run_id_factory=uuid4):
        if not callable(run_id_factory):
            raise TypeError("run_id_factory must be callable")
        if not self.tutorial_complete or not self.floor_three_cleared:
            raise ValueError("Floor 3 must be cleared before Floor 4")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("a Floor 4 run can only start from the Hub")
        if len(self._active_drifter_ids) != 2:
            raise ValueError("a Floor 4 run requires the two-Drifter active pair")
        if len(self._companions) != 3:
            raise ValueError("Floor 4 requires four permanent Drifters")
        run_id = run_id_factory()
        if isinstance(run_id, UUID):
            run_id = str(run_id)
        if not _valid_run_id(run_id):
            raise ValueError("run ID must be a non-empty lowercase token")
        self._begin_m65_outing("floor_four")
        rate = 100
        if self.floor_four_cleared:
            rate = _FLOOR_ONE_REPLAY_XP_RATES[
                min(
                    self._floor_four_runs_started_after_clear,
                    len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                )
            ]
            rate = max(rate, _FLOOR_ONE_MINIMUM_REPLAY_XP_RATE)
            self._floor_four_runs_started_after_clear += 1
        self._floor_four_run_id = run_id
        self._floor_four_outing_xp_multiplier_percent = rate
        self._outing_rewards = OutingRewards()
        self._resolved_run_events = []
        self._phase = DungeonPhase.OUTING
        return rate

    def start_floor_five_approach_run(self, *, run_id_factory=uuid4):
        if not callable(run_id_factory):
            raise TypeError("run_id_factory must be callable")
        if not self.tutorial_complete or not self.floor_four_cleared:
            raise ValueError("Floor 4 must be cleared before the Floor 5 approach")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("the Floor 5 approach can only start from the Hub")
        if len(self._active_drifter_ids) != 2:
            raise ValueError("the Floor 5 approach requires the two-Drifter active pair")
        if len(self._companions) != 3:
            raise ValueError("the Floor 5 approach requires four permanent Drifters")
        run_id = run_id_factory()
        if isinstance(run_id, UUID):
            run_id = str(run_id)
        if not _valid_run_id(run_id):
            raise ValueError("run ID must be a non-empty lowercase token")
        self._begin_m65_outing("floor_five_approach")
        self._floor_five_approach_run_id = run_id
        self._outing_rewards = OutingRewards()
        self._resolved_run_events = []
        self._phase = DungeonPhase.OUTING
        return 100

    def start_floor_five_reunion_run(self, *, run_id_factory=uuid4):
        if not callable(run_id_factory):
            raise TypeError("run_id_factory must be callable")
        if not self.tutorial_complete or not self.floor_four_cleared:
            raise ValueError("Floor 4 must be cleared before the reunion")
        if self._phase is not DungeonPhase.HUB:
            raise ValueError("the reunion can only start from the Hub")
        if len(self._active_drifter_ids) != 2:
            raise ValueError("the reunion requires the two-Drifter active pair")
        if len(self._companions) != 3:
            raise ValueError("the reunion requires four permanent Drifters")
        run_id = run_id_factory()
        if isinstance(run_id, UUID):
            run_id = str(run_id)
        if not _valid_run_id(run_id):
            raise ValueError("run ID must be a non-empty lowercase token")
        self._begin_m65_outing("floor_five_reunion")
        self._floor_five_reunion_run_id = run_id
        self._outing_rewards = OutingRewards()
        self._resolved_run_events = []
        self._phase = DungeonPhase.OUTING
        return run_id

    def add_floor_two_rewards(self, *, experience, gold, items=None):
        if self._floor_two_run_id is None or self._phase is not DungeonPhase.OUTING:
            raise ValueError("Floor 2 rewards require an active Floor 2 run")
        self._add_outing_rewards(experience=experience, gold=gold, items=items)

    def add_floor_three_rewards(self, *, experience, gold, items=None):
        if self._floor_three_run_id is None or self._phase is not DungeonPhase.OUTING:
            raise ValueError("Floor 3 rewards require an active Floor 3 run")
        self._add_outing_rewards(experience=experience, gold=gold, items=items)

    def add_floor_four_rewards(self, *, experience, gold, items=None):
        if self._floor_four_run_id is None or self._phase is not DungeonPhase.OUTING:
            raise ValueError("Floor 4 rewards require an active Floor 4 run")
        self._add_outing_rewards(experience=experience, gold=gold, items=items)

    def add_floor_five_approach_rewards(self, *, experience, gold, items=None):
        if (
            self._floor_five_approach_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            raise ValueError("Floor 5 rewards require an active approach run")
        self._add_outing_rewards(experience=experience, gold=gold, items=items)

    def add_floor_five_reunion_rewards(self, *, experience, gold, items=None):
        if (
            self._floor_five_reunion_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            raise ValueError("Floor 5 rewards require an active reunion run")
        self._add_outing_rewards(experience=experience, gold=gold, items=items)

    def add_active_run_rewards(self, *, experience, gold, items=None):
        if self._floor_five_reunion_run_id is not None:
            return self.add_floor_five_reunion_rewards(
                experience=experience,
                gold=gold,
                items=items,
            )
        if self._floor_five_approach_run_id is not None:
            return self.add_floor_five_approach_rewards(
                experience=experience,
                gold=gold,
                items=items,
            )
        if self._floor_four_run_id is not None:
            return self.add_floor_four_rewards(
                experience=experience,
                gold=gold,
                items=items,
            )
        if self._floor_three_run_id is not None:
            return self.add_floor_three_rewards(
                experience=experience,
                gold=gold,
                items=items,
            )
        return self.add_floor_two_rewards(
            experience=experience,
            gold=gold,
            items=items,
        )

    def _mark_encounter_progress(self):
        return self._hub_economy.mark_encounter_progress()

    def record_run_event(self, event):
        normalized = validate_run_event(event)
        if (
            normalized["run_id"] != self.active_run_id
            or normalized["floor_id"] != self.active_run_floor_id
        ):
            raise ValueError("run event must belong to the active floor run")
        existing = self.run_event(normalized["event_key"])
        if existing is not None:
            if existing != normalized:
                raise ValueError("run event key was reused with a different outcome")
            return False
        candidate_events = list(self._resolved_run_events)
        candidate_events.append(normalized)
        validate_run_event_history(
            candidate_events,
            active_drifter_ids=self._active_drifter_ids,
            active_run_id=self.active_run_id,
            active_floor_id=self.active_run_floor_id,
            active_route_id=self.active_run_route_id,
            require_complete=False,
        )
        self._resolved_run_events.append(normalized)
        return True

    def run_event(self, event_key):
        for event in self._resolved_run_events:
            if event["event_key"] == event_key:
                return to_plain_value(event, "party.run_event")
        return None

    def select_floor_two_boss_helper(self, drifter_id, *, node_id):
        if self._floor_two_run_id is None or self._phase is not DungeonPhase.OUTING:
            raise ValueError("a Floor 2 helper requires an active outing")
        if node_id != "floor_two_pre_boss_rest":
            raise ValueError("a Floor 2 helper must be selected at the pre-boss Rest")
        event = {
            "event_key": _run_event_key(
                self._floor_two_run_id,
                node_id,
                "boss_helper_selection",
            ),
            "run_id": self._floor_two_run_id,
            "floor_id": "floor_two",
            "node_id": node_id,
            "kind": "boss_helper_selection",
            "position": None,
            "result": {"drifter_id": drifter_id},
        }
        return self.record_run_event(event)

    def fail_floor_two_run(self, party_members, *, recruited_members=None):
        if self._floor_two_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        self._discard_unsecured_equipment(equipment_members)
        self._outing_rewards = OutingRewards()
        self.discard_carried_supplies()
        self._restore_party(party_members)
        self._floor_two_run_id = None
        self._floor_two_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def fail_floor_three_run(self, party_members, *, recruited_members=None):
        if self._floor_three_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        if len(party_members) != 2 or tuple(
            _drifter_id(member) for member in party_members
        ) != self._active_drifter_ids:
            raise ValueError("Floor 3 defeat must use the active pair")
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        self._discard_unsecured_equipment(equipment_members)
        self._outing_rewards = OutingRewards()
        self.discard_carried_supplies()
        self._restore_party(party_members)
        self._floor_three_run_id = None
        self._floor_three_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def fail_floor_four_run(self, party_members, *, recruited_members=None):
        if self._floor_four_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        self._discard_unsecured_equipment(equipment_members)
        self._outing_rewards = OutingRewards()
        self.discard_carried_supplies()
        self._restore_party(party_members)
        self._floor_four_run_id = None
        self._floor_four_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def fail_floor_five_approach_run(self, party_members, *, recruited_members=None):
        if (
            self._floor_five_approach_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            return False
        if len(party_members) != 2 or tuple(
            _drifter_id(member) for member in party_members
        ) != self._active_drifter_ids:
            raise ValueError("Floor 5 defeat must use the active pair")
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        self._discard_unsecured_equipment(equipment_members)
        self._outing_rewards = OutingRewards()
        self.discard_carried_supplies()
        self._restore_party(party_members)
        self._floor_five_approach_run_id = None
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def fail_floor_five_reunion_run(self, party_members, *, recruited_members=None):
        if (
            self._floor_five_reunion_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            return False
        if not self._is_floor_five_reunion_boss_party(party_members):
            raise ValueError("reunion defeat must use all four permanent Drifters")
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        self._discard_unsecured_equipment(equipment_members)
        self._outing_rewards = OutingRewards()
        self.discard_carried_supplies()
        self._restore_party(party_members)
        self._floor_five_reunion_run_id = None
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_two_boss(self, party_members):
        if self._floor_two_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        rewards = self._outing_rewards
        party_size = len(self._active_drifter_ids)
        experience_each = (
            rewards.experience
            * self._floor_two_outing_xp_multiplier_percent
            // (100 * party_size)
        )
        payout = OutingRewards(
            experience=experience_each * party_size,
            gold=rewards.gold,
            items=rewards.items,
        )
        self._bank_rewards(party_members, payout)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        if not self._floor_two_cleared:
            self._grant_first_clear_rewards("floor_two")
        self._floor_two_cleared = True
        self._outing_rewards = OutingRewards()
        self._floor_two_run_id = None
        self._floor_two_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_three_boss(self, party_members, *, boss_experience):
        if self._floor_three_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        if not isinstance(party_members, tuple) or len(party_members) != 4:
            raise TypeError("Floor 3 boss requires four permanent Drifters")
        if not all(isinstance(member, PlayerState) for member in party_members):
            raise TypeError("party_members must contain PlayerState values")
        drifter_ids = tuple(_drifter_id(member) for member in party_members)
        if len(set(drifter_ids)) != 4 or not set(self._active_drifter_ids).issubset(
            drifter_ids
        ):
            raise ValueError("Floor 3 boss participants must include the active pair")
        boss_experience = _nonnegative("boss_experience", boss_experience)
        boss_event = self.run_event(
            _run_event_key(
                self._floor_three_run_id,
                "floor_three_battle_10",
                "encounter_rewards",
                floor_id="floor_three",
            )
        )
        if (
            boss_event is None
            or boss_event["result"]["experience"] != boss_experience
            or self._outing_rewards.experience < boss_experience
        ):
            raise ValueError("Floor 3 boss experience must match committed evidence")

        pre_boss_experience = self._outing_rewards.experience - boss_experience
        replay_rate = self._floor_three_outing_xp_multiplier_percent
        pre_boss_share = pre_boss_experience * replay_rate // (100 * 2)
        boss_share = boss_experience * replay_rate // (100 * 4)
        active_members = tuple(
            member
            for drifter_id in self._active_drifter_ids
            for member in party_members
            if _drifter_id(member) == drifter_id
        )
        if len(active_members) != 2:
            raise ValueError("Floor 3 active pair is missing from boss participants")
        pre_boss_awards = self.secured_xp_awards(
            active_members,
            pre_boss_share * 2,
        )
        boss_awards = self.secured_xp_awards(
            party_members,
            boss_share * 4,
        )
        awards_by_id = dict(zip(self._active_drifter_ids, pre_boss_awards))
        for member, award in zip(party_members, boss_awards):
            drifter_id = _drifter_id(member)
            awards_by_id[drifter_id] = awards_by_id.get(drifter_id, 0) + award
        experience_awards = tuple(
            awards_by_id[_drifter_id(member)] for member in party_members
        )

        self._bank_rewards(
            party_members,
            OutingRewards(gold=self._outing_rewards.gold, items=self._outing_rewards.items),
            experience_awards=experience_awards,
        )
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        if not self._floor_three_cleared:
            self._grant_first_clear_rewards("floor_three")
        self._floor_three_cleared = True
        self._outing_rewards = OutingRewards()
        self._floor_three_run_id = None
        self._floor_three_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_four_boss(self, party_members, *, boss_experience):
        if self._floor_four_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        boss_experience = _nonnegative("boss_experience", boss_experience)
        boss_event = self.run_event(
            _run_event_key(
                self._floor_four_run_id,
                "floor_four_battle_10",
                "encounter_rewards",
                floor_id="floor_four",
            )
        )
        if (
            boss_event is None
            or boss_event["result"]["experience"] != boss_experience
            or self._outing_rewards.experience < boss_experience
        ):
            raise ValueError("Floor 4 boss experience must match committed evidence")
        party_size = len(self._active_drifter_ids)
        experience_each = (
            self._outing_rewards.experience
            * self._floor_four_outing_xp_multiplier_percent
            // (100 * party_size)
        )
        payout = OutingRewards(
            experience=experience_each * party_size,
            gold=self._outing_rewards.gold,
            items=self._outing_rewards.items,
        )
        self._bank_rewards(party_members, payout)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        if not self._floor_four_cleared:
            self._grant_first_clear_rewards("floor_four")
        self._floor_four_cleared = True
        self._outing_rewards = OutingRewards()
        self._floor_four_run_id = None
        self._floor_four_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_five_approach(self, party_members):
        if (
            self._floor_five_approach_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            return False
        self._validate_party_members(party_members)
        party_size = len(self._active_drifter_ids)
        experience_each = self._outing_rewards.experience // party_size
        payout = OutingRewards(
            experience=experience_each * party_size,
            gold=self._outing_rewards.gold,
            items=self._outing_rewards.items,
        )
        self._bank_rewards(party_members, payout)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        self._outing_rewards = OutingRewards()
        self._floor_five_approach_run_id = None
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_five_reunion_boss(self, party_members, *, boss_experience):
        if (
            self._floor_five_reunion_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            return False
        if not self._is_floor_five_reunion_boss_party(party_members):
            raise ValueError("the reunion boss requires four permanent Drifters")
        boss_experience = _nonnegative("boss_experience", boss_experience)
        boss_event = self.run_event(
            _run_event_key(
                self._floor_five_reunion_run_id,
                "floor_five_reunion_battle_01",
                "encounter_rewards",
                floor_id="floor_five",
            )
        )
        if (
            boss_event is None
            or boss_event["result"]["experience"] != boss_experience
            or self._outing_rewards.experience != boss_experience
        ):
            raise ValueError("reunion XP must match the committed boss evidence")

        experience_awards = self.secured_xp_awards(
            party_members,
            boss_experience,
        )
        self._bank_rewards(
            party_members,
            OutingRewards(
                gold=self._outing_rewards.gold,
                items=self._outing_rewards.items,
            ),
            experience_awards=experience_awards,
        )
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        if not self._floor_five_cleared:
            if not self.record_floor_five_clear() or not self.unlock_region_two():
                raise ValueError("Floor V clear could not unlock Region 2")
            self._grant_first_clear_rewards("floor_five")
        self._outing_rewards = OutingRewards()
        self._floor_five_reunion_run_id = None
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def begin_floor_two_extraction(self, *, partial):
        if not isinstance(partial, bool):
            raise TypeError("partial must be a boolean")
        if self._floor_two_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        if len(self._active_drifter_ids) != 2:
            raise ValueError("Floor 2 extraction requires the two-Drifter party")
        self._outing_rewards = self.secured_outing_payout(partial=partial)
        self._phase = DungeonPhase.EXTRACTION
        return True

    def begin_floor_three_extraction(self, *, partial):
        if not isinstance(partial, bool):
            raise TypeError("partial must be a boolean")
        if self._floor_three_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        if len(self._active_drifter_ids) != 2:
            raise ValueError("Floor 3 extraction requires the two-Drifter pair")
        self._outing_rewards = self.secured_outing_payout(partial=partial)
        self._phase = DungeonPhase.EXTRACTION
        return True

    def begin_floor_four_extraction(self, *, partial):
        if not isinstance(partial, bool):
            raise TypeError("partial must be a boolean")
        if self._floor_four_run_id is None or self._phase is not DungeonPhase.OUTING:
            return False
        if len(self._active_drifter_ids) != 2:
            raise ValueError("Floor 4 extraction requires the two-Drifter pair")
        self._outing_rewards = self.secured_outing_payout(partial=partial)
        self._phase = DungeonPhase.EXTRACTION
        return True

    def begin_floor_five_approach_extraction(self, *, partial):
        if not isinstance(partial, bool):
            raise TypeError("partial must be a boolean")
        if (
            self._floor_five_approach_run_id is None
            or self._phase is not DungeonPhase.OUTING
        ):
            return False
        if len(self._active_drifter_ids) != 2:
            raise ValueError("Floor 5 extraction requires the two-Drifter pair")
        self._outing_rewards = self.secured_outing_payout(partial=partial)
        self._phase = DungeonPhase.EXTRACTION
        return True

    def complete_floor_two_extraction(
        self,
        party_members,
    ):
        if (
            self._floor_two_run_id is None
            or self._phase is not DungeonPhase.EXTRACTION
        ):
            return False
        self._validate_party_members(party_members)
        self._bank_rewards(party_members, self._outing_rewards)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        self._outing_rewards = OutingRewards()
        self._floor_two_run_id = None
        self._floor_two_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_three_extraction(self, party_members):
        if (
            self._floor_three_run_id is None
            or self._phase is not DungeonPhase.EXTRACTION
        ):
            return False
        self._validate_party_members(party_members)
        self._bank_rewards(party_members, self._outing_rewards)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        self._outing_rewards = OutingRewards()
        self._floor_three_run_id = None
        self._floor_three_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_four_extraction(self, party_members):
        if (
            self._floor_four_run_id is None
            or self._phase is not DungeonPhase.EXTRACTION
        ):
            return False
        self._validate_party_members(party_members)
        self._bank_rewards(party_members, self._outing_rewards)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        self._outing_rewards = OutingRewards()
        self._floor_four_run_id = None
        self._floor_four_outing_xp_multiplier_percent = 100
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def complete_floor_five_approach_extraction(self, party_members):
        if (
            self._floor_five_approach_run_id is None
            or self._phase is not DungeonPhase.EXTRACTION
        ):
            return False
        self._validate_party_members(party_members)
        self._bank_rewards(party_members, self._outing_rewards)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        self._outing_rewards = OutingRewards()
        self._floor_five_approach_run_id = None
        self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def _add_outing_rewards(self, *, experience, gold, items=None):
        additions = OutingRewards(experience, gold, items)
        current = self._outing_rewards
        combined_items = current.items
        for item_id, quantity in additions.items.items():
            combined_items[item_id] = combined_items.get(item_id, 0) + quantity
        updated_rewards = OutingRewards(
            current.experience + additions.experience,
            current.gold + additions.gold,
            combined_items,
        )
        self._outing_rewards = updated_rewards

    def add_floor_one_rewards(self, *, experience, gold, items=None):
        if not self.tutorial_complete or self._phase is not DungeonPhase.OUTING:
            raise ValueError("Floor 1 rewards require an active dangerous run")
        rewards = OutingRewards(experience, gold, items)
        current = self._outing_rewards
        combined_items = current.items
        for item_id, quantity in rewards.items.items():
            combined_items[item_id] = combined_items.get(item_id, 0) + quantity
        updated_rewards = OutingRewards(
            current.experience + rewards.experience,
            current.gold + rewards.gold,
            combined_items,
        )
        self._outing_rewards = updated_rewards

    def begin_floor_one_extraction(self, *, partial):
        if not isinstance(partial, bool):
            raise TypeError("partial must be a boolean")
        if not self.tutorial_complete or self._phase is not DungeonPhase.OUTING:
            return False

        if len(self._active_drifter_ids) != 2:
            raise ValueError("Floor 1 extraction requires the two-Drifter party")
        self._outing_rewards = self.secured_outing_payout(partial=partial)
        self._phase = DungeonPhase.EXTRACTION
        return True

    def complete_floor_one_boss(self, party_members):
        if not self.tutorial_complete or self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        floor_two_extraction = self._floor_two_run_id is not None
        rewards = self.secured_outing_payout()
        self._bank_rewards(party_members, rewards)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        first_clear_floor = "floor_two" if floor_two_extraction else "floor_one"
        already_cleared = (
            self._floor_two_cleared
            if floor_two_extraction
            else self._floor_one_cleared
        )
        if not already_cleared:
            self._grant_first_clear_rewards(first_clear_floor)
        self._floor_one_cleared = True
        self._outing_rewards = OutingRewards()
        self._outing_xp_multiplier_percent = 100
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def fail_floor_one_run(self, party_members, *, recruited_members=None):
        if not self.tutorial_complete or self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        self._discard_unsecured_equipment(equipment_members)
        self._outing_rewards = OutingRewards()
        self.discard_carried_supplies()
        self._restore_party(party_members)
        self._outing_xp_multiplier_percent = 100
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def cancel_outing_start(self):
        if self._phase is not DungeonPhase.OUTING:
            return False
        self._outing_rewards = OutingRewards()
        self._phase = DungeonPhase.PARTY_READY
        self._hub_economy.cancel_outing()
        return True

    def begin_extraction(self, *, experience, gold, items=None):
        if self._phase is not DungeonPhase.OUTING:
            return False
        rewards = OutingRewards(experience, gold, items)
        party_size = len(self._active_drifter_ids)
        if party_size < 1 or rewards.experience % party_size:
            raise ValueError("outing experience must divide evenly across the party")
        self._outing_rewards = rewards
        self._phase = DungeonPhase.EXTRACTION
        return True

    def complete_extraction(self, party_members):
        if self._phase is not DungeonPhase.EXTRACTION:
            return False
        self._validate_party_members(party_members)

        rewards = self._outing_rewards
        self._bank_rewards(party_members, rewards)
        self._secure_unsecured_equipment()
        self.return_carried_supplies()
        self._tutorial_complete = True
        self._outing_rewards = OutingRewards()
        self._outing_xp_multiplier_percent = 100
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def return_with_talisman(self, party_members, *, recruited_members=None):
        if (
            not self.tutorial_complete
            or self._phase is not DungeonPhase.OUTING
            or self._carried_items.get("return_talisman", 0) < 1
        ):
            return False
        self._validate_party_members(party_members)
        floor_two_run = self._floor_two_run_id is not None
        floor_three_run = self._floor_three_run_id is not None
        floor_four_run = self._floor_four_run_id is not None
        floor_five_approach_run = self._floor_five_approach_run_id is not None
        rewards = self.secured_outing_payout()
        experience_awards = self.secured_xp_awards(
            party_members,
            rewards.experience,
        )
        equipment_members = self._equipment_members(
            party_members,
            recruited_members,
        )
        if not self.consume_carried_supplies({"return_talisman": 1}):
            return False

        self._discard_unsecured_equipment(equipment_members)
        self._bank_rewards(
            party_members,
            OutingRewards(experience=rewards.experience, gold=0, items={}),
            experience_awards=experience_awards,
        )
        self.return_carried_supplies()
        self._outing_rewards = OutingRewards()
        self._outing_xp_multiplier_percent = 100
        if floor_two_run:
            self._floor_two_run_id = None
            self._floor_two_outing_xp_multiplier_percent = 100
            self._resolved_run_events = []
        if floor_three_run:
            self._floor_three_run_id = None
            self._floor_three_outing_xp_multiplier_percent = 100
            self._resolved_run_events = []
        if floor_four_run:
            self._floor_four_run_id = None
            self._floor_four_outing_xp_multiplier_percent = 100
            self._resolved_run_events = []
        if floor_five_approach_run:
            self._floor_five_approach_run_id = None
            self._resolved_run_events = []
        self._phase = DungeonPhase.HUB
        self._settle_outing_for_hub_return()
        return True

    def reset_failed_tutorial(self, party_members):
        if self._phase is not DungeonPhase.OUTING:
            return False
        self._validate_party_members(party_members)
        self._outing_rewards = OutingRewards()
        self._restore_party(party_members)
        self._phase = DungeonPhase.PARTY_READY
        self._hub_economy.cancel_outing()
        return True

    @classmethod
    def from_snapshot(
        cls,
        snapshot,
        *,
        companions,
        active_drifter_ids=None,
        require_active_run_scope=True,
    ):
        state = cls()
        state._companions = tuple(companions)
        raw_equipment = snapshot.get("equipment_instances", [])
        if not isinstance(raw_equipment, list):
            raise TypeError("equipment_instances must be a list")
        state._equipment_instances = [
            EquipmentInstance.from_snapshot(item)
            for item in raw_equipment
        ]
        instance_ids = tuple(
            item.instance_id for item in state._equipment_instances
        )
        if len(instance_ids) != len(set(instance_ids)):
            raise ValueError("equipment instance IDs must be unique")
        raw_modifiers = snapshot.get("modifier_instances", [])
        if not isinstance(raw_modifiers, list):
            raise TypeError("modifier_instances must be a list")
        state._modifier_instances = [
            ArmorModifierInstance.from_snapshot(item)
            for item in raw_modifiers
        ]
        modifier_ids = tuple(item.instance_id for item in state._modifier_instances)
        if len(modifier_ids) != len(set(modifier_ids)):
            raise ValueError("modifier instance IDs must be unique")
        if set(instance_ids) & set(modifier_ids):
            raise ValueError("equipment and modifier instance IDs must be unique")
        if active_drifter_ids is None:
            active_drifter_ids = snapshot.get("active_drifter_ids")
        if active_drifter_ids is not None:
            state._set_active_drifter_ids(active_drifter_ids)
        state._shared_gold = _nonnegative("shared_gold", snapshot["shared_gold"])
        state._shared_items = _item_stacks(snapshot["shared_items"])
        state._hub_economy = HubEconomyState(snapshot.get("hub_economy"))
        state._carried_items = _item_stacks(snapshot.get("carried_items", {}))
        if sum(state._carried_items.values()) > MAX_CARRIED_SUPPLY_UNITS:
            raise ValueError("carried supplies exceed the six-unit capacity")
        if any(
            (spec := get_supply_item(item_id)) is None or not spec.carryable
            for item_id in state._carried_items
        ):
            raise ValueError("carried supplies must contain only carryable items")
        state._crafting_experience = _nonnegative(
            "crafting_experience",
            snapshot.get("crafting_experience", 0),
        )
        if state._crafting_experience > MAX_CRAFTING_EXPERIENCE:
            raise ValueError("crafting experience exceeds the level-100 cap")
        state._tutorial_complete = snapshot["tutorial_complete"]
        state._phase = DungeonPhase(snapshot["phase"])
        state._outing_rewards = OutingRewards.from_snapshot(
            snapshot["outing_rewards"]
        )
        state._floor_one_cleared = snapshot.get("floor_one_cleared", False)
        if not isinstance(state._floor_one_cleared, bool):
            raise ValueError("floor_one_cleared must be a boolean")
        state._floor_one_runs_started_after_clear = _nonnegative(
            "floor_one_runs_started_after_clear",
            snapshot.get("floor_one_runs_started_after_clear", 0),
        )
        if (
            state._floor_one_runs_started_after_clear
            and not state._floor_one_cleared
        ):
            raise ValueError("Floor 1 replay runs require a cleared floor")
        state._outing_xp_multiplier_percent = _nonnegative(
            "outing_xp_multiplier_percent",
            snapshot.get("outing_xp_multiplier_percent", 100),
        )
        if state._outing_xp_multiplier_percent not in {20, 30, 40, 50, 100}:
            raise ValueError("outing XP multiplier is not an authored rate")
        state._floor_two_cleared = snapshot.get("floor_two_cleared", False)
        if not isinstance(state._floor_two_cleared, bool):
            raise ValueError("floor_two_cleared must be a boolean")
        state._floor_two_runs_started_after_clear = _nonnegative(
            "floor_two_runs_started_after_clear",
            snapshot.get("floor_two_runs_started_after_clear", 0),
        )
        if state._floor_two_runs_started_after_clear and not state._floor_two_cleared:
            raise ValueError("Floor 2 replay runs require a cleared floor")
        state._floor_two_run_id = snapshot.get("floor_two_run_id")
        if state._floor_two_run_id is not None and not _valid_run_id(
            state._floor_two_run_id
        ):
            raise ValueError("floor_two_run_id is invalid")
        state._floor_two_outing_xp_multiplier_percent = _nonnegative(
            "floor_two_outing_xp_multiplier_percent",
            snapshot.get("floor_two_outing_xp_multiplier_percent", 100),
        )
        if state._floor_two_outing_xp_multiplier_percent not in {20, 30, 40, 50, 100}:
            raise ValueError("Floor 2 outing XP multiplier is not an authored rate")
        state._floor_three_cleared = snapshot.get("floor_three_cleared", False)
        if not isinstance(state._floor_three_cleared, bool):
            raise ValueError("floor_three_cleared must be a boolean")
        if state._floor_three_cleared and not state._floor_two_cleared:
            raise ValueError("Floor 3 cannot be cleared before Floor 2")
        state._floor_four_cleared = snapshot.get("floor_four_cleared", False)
        if not isinstance(state._floor_four_cleared, bool):
            raise ValueError("floor_four_cleared must be a boolean")
        if state._floor_four_cleared and (
            not state._floor_three_cleared
            or not state._tutorial_complete
            or len(state._companions) != 3
        ):
            raise ValueError(
                "Floor 4 clear requires Floor 3 and four permanent Drifters"
            )
        state._floor_five_cleared = snapshot.get("floor_five_cleared", False)
        if not isinstance(state._floor_five_cleared, bool):
            raise ValueError("floor_five_cleared must be a boolean")
        if state._floor_five_cleared and not state._floor_four_cleared:
            raise ValueError("Floor 5 cannot be cleared before Floor 4")
        state._region_two_unlocked = snapshot.get("region_two_unlocked", False)
        if not isinstance(state._region_two_unlocked, bool):
            raise ValueError("region_two_unlocked must be a boolean")
        if state._region_two_unlocked and not state._floor_five_cleared:
            raise ValueError("Region 2 unlock requires the Floor 5 clear")
        state._floor_five_approach_run_id = snapshot.get(
            "floor_five_approach_run_id"
        )
        if (
            state._floor_five_approach_run_id is not None
            and not _valid_run_id(state._floor_five_approach_run_id)
        ):
            raise ValueError("floor_five_approach_run_id is invalid")
        state._floor_five_reunion_run_id = snapshot.get(
            "floor_five_reunion_run_id"
        )
        if (
            state._floor_five_reunion_run_id is not None
            and not _valid_run_id(state._floor_five_reunion_run_id)
        ):
            raise ValueError("floor_five_reunion_run_id is invalid")
        state._floor_three_runs_started_after_clear = _nonnegative(
            "floor_three_runs_started_after_clear",
            snapshot.get("floor_three_runs_started_after_clear", 0),
        )
        if (
            state._floor_three_runs_started_after_clear
            and not state._floor_three_cleared
        ):
            raise ValueError("Floor 3 replay runs require a cleared floor")
        state._floor_three_run_id = snapshot.get("floor_three_run_id")
        if state._floor_three_run_id is not None and not _valid_run_id(
            state._floor_three_run_id
        ):
            raise ValueError("floor_three_run_id is invalid")
        if state._floor_two_run_id is not None and state._floor_three_run_id is not None:
            raise ValueError("only one floor run may be active")
        state._floor_three_outing_xp_multiplier_percent = _nonnegative(
            "floor_three_outing_xp_multiplier_percent",
            snapshot.get("floor_three_outing_xp_multiplier_percent", 100),
        )
        if state._floor_three_outing_xp_multiplier_percent not in {20, 30, 40, 50, 100}:
            raise ValueError("Floor 3 outing XP multiplier is not an authored rate")
        state._floor_four_runs_started_after_clear = _nonnegative(
            "floor_four_runs_started_after_clear",
            snapshot.get("floor_four_runs_started_after_clear", 0),
        )
        if state._floor_four_runs_started_after_clear and not state._floor_four_cleared:
            raise ValueError("Floor 4 replay runs require a cleared floor")
        state._floor_four_run_id = snapshot.get("floor_four_run_id")
        if state._floor_four_run_id is not None and not _valid_run_id(
            state._floor_four_run_id
        ):
            raise ValueError("floor_four_run_id is invalid")
        run_ids = tuple(
            run_id
            for run_id in (
                state._floor_two_run_id,
                state._floor_three_run_id,
                state._floor_four_run_id,
                state._floor_five_approach_run_id,
                state._floor_five_reunion_run_id,
            )
            if run_id is not None
        )
        if len(run_ids) > 1:
            raise ValueError("only one floor run may be active")
        state._floor_four_outing_xp_multiplier_percent = _nonnegative(
            "floor_four_outing_xp_multiplier_percent",
            snapshot.get("floor_four_outing_xp_multiplier_percent", 100),
        )
        if state._floor_four_outing_xp_multiplier_percent not in {20, 30, 40, 50, 100}:
            raise ValueError("Floor 4 outing XP multiplier is not an authored rate")
        raw_events = snapshot.get("resolved_run_events", [])
        if not isinstance(raw_events, list):
            raise TypeError("resolved_run_events must be a list")
        state._resolved_run_events = [validate_run_event(event) for event in raw_events]
        validate_run_event_history(
            state._resolved_run_events,
            active_drifter_ids=state._active_drifter_ids,
            active_run_id=state.active_run_id,
            active_floor_id=state.active_run_floor_id,
            active_route_id=state.active_run_route_id,
            require_active_run_scope=require_active_run_scope,
        )
        if not require_active_run_scope:
            if state.active_run_id is None:
                state._resolved_run_events = []
            else:
                state._resolved_run_events = [
                    event
                    for event in state._resolved_run_events
                    if event["run_id"] == state.active_run_id
                ]
        active_floor_two_run = state._floor_two_run_id is not None
        if active_floor_two_run:
            if not state._floor_two_cleared and state._floor_two_runs_started_after_clear:
                raise ValueError("active Floor 2 run has inconsistent replay state")
            if state._phase not in {
                DungeonPhase.OUTING,
                DungeonPhase.EXTRACTION,
            } or not state.tutorial_complete:
                raise ValueError(
                    "active Floor 2 run must be an outing or extraction after tutorial"
                )
            expected_rate = 100
            if state._floor_two_cleared:
                expected_rate = _FLOOR_ONE_REPLAY_XP_RATES[
                    min(
                        max(state._floor_two_runs_started_after_clear - 1, 0),
                        len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                    )
                ]
            if state._floor_two_outing_xp_multiplier_percent != expected_rate:
                raise ValueError("active Floor 2 run has an inconsistent XP rate")
        elif state._floor_two_outing_xp_multiplier_percent != 100:
            raise ValueError("inactive Floor 2 runs must use the default XP rate")
        active_floor_three_run = state._floor_three_run_id is not None
        if active_floor_three_run:
            if not state._floor_two_cleared or len(state._companions) != 3:
                raise ValueError("Floor 3 run requires its unlock and four permanent Drifters")
            if state._phase not in {
                DungeonPhase.OUTING,
                DungeonPhase.EXTRACTION,
            } or not state.tutorial_complete:
                raise ValueError(
                    "active Floor 3 run must be an outing or extraction after tutorial"
                )
            expected_rate = 100
            if state._floor_three_cleared:
                expected_rate = _FLOOR_ONE_REPLAY_XP_RATES[
                    min(
                        max(state._floor_three_runs_started_after_clear - 1, 0),
                        len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                    )
                ]
            if state._floor_three_outing_xp_multiplier_percent != expected_rate:
                raise ValueError("active Floor 3 run has an inconsistent XP rate")
        elif state._floor_three_outing_xp_multiplier_percent != 100:
            raise ValueError("inactive Floor 3 runs must use the default XP rate")
        active_floor_four_run = state._floor_four_run_id is not None
        if active_floor_four_run:
            if not state._floor_three_cleared or len(state._companions) != 3:
                raise ValueError("Floor 4 run requires its unlock and four permanent Drifters")
            if state._phase not in {
                DungeonPhase.OUTING,
                DungeonPhase.EXTRACTION,
            } or not state.tutorial_complete:
                raise ValueError(
                    "active Floor 4 run must be an outing or extraction after tutorial"
                )
            expected_rate = 100
            if state._floor_four_cleared:
                expected_rate = _FLOOR_ONE_REPLAY_XP_RATES[
                    min(
                        max(state._floor_four_runs_started_after_clear - 1, 0),
                        len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                    )
                ]
            if state._floor_four_outing_xp_multiplier_percent != expected_rate:
                raise ValueError("active Floor 4 run has an inconsistent XP rate")
        elif state._floor_four_outing_xp_multiplier_percent != 100:
            raise ValueError("inactive Floor 4 runs must use the default XP rate")
        active_floor_five_approach_run = (
            state._floor_five_approach_run_id is not None
        )
        if active_floor_five_approach_run:
            if not state._floor_four_cleared or len(state._companions) != 3:
                raise ValueError(
                    "Floor 5 approach requires its unlock and four permanent Drifters"
                )
            if state._phase not in {
                DungeonPhase.OUTING,
                DungeonPhase.EXTRACTION,
            } or not state.tutorial_complete:
                raise ValueError(
                    "active Floor 5 approach must be an outing or extraction"
                )
        active_floor_five_reunion_run = (
            state._floor_five_reunion_run_id is not None
        )
        if active_floor_five_reunion_run:
            if not state._floor_four_cleared or len(state._companions) != 3:
                raise ValueError(
                    "Floor 5 reunion requires its unlock and four permanent Drifters"
                )
            if state._phase is not DungeonPhase.OUTING or not state.tutorial_complete:
                raise ValueError("active Floor 5 reunion must be an outing")
        active_floor_one_run = (
            state._tutorial_complete
            and state._phase in {DungeonPhase.OUTING, DungeonPhase.EXTRACTION}
            and state._floor_two_run_id is None
            and state._floor_three_run_id is None
            and state._floor_four_run_id is None
            and state._floor_five_approach_run_id is None
            and state._floor_five_reunion_run_id is None
        )
        if active_floor_one_run:
            expected_rate = 100
            if state._floor_one_cleared:
                expected_rate = _FLOOR_ONE_REPLAY_XP_RATES[
                    min(
                        max(state._floor_one_runs_started_after_clear - 1, 0),
                        len(_FLOOR_ONE_REPLAY_XP_RATES) - 1,
                    )
                ]
            if state._outing_xp_multiplier_percent != expected_rate:
                raise ValueError("active Floor 1 run has an inconsistent XP rate")
        elif state._outing_xp_multiplier_percent != 100:
            raise ValueError("inactive Floor 1 runs must use the default XP rate")
        snapshot_party_size = (
            len(state._active_drifter_ids)
            if state._active_drifter_ids
            else 1 + len(state._companions)
        )
        if state._phase is DungeonPhase.EXTRACTION and (
            state._outing_rewards.experience % snapshot_party_size
        ):
            raise ValueError("outing experience must divide evenly across the party")
        return state

    def snapshot(self):
        snapshot = {
            "companions": [member.snapshot() for member in self.companions],
            "equipment_instances": [
                item.snapshot() for item in self.equipment_instances
            ],
            "modifier_instances": [
                item.snapshot() for item in self.modifier_instances
            ],
            "active_drifter_ids": list(self.active_drifter_ids),
            "shared_gold": self.shared_gold,
            "shared_items": self.shared_items,
            "carried_items": self.carried_items,
            "crafting_experience": self.crafting_experience,
            "tutorial_complete": self.tutorial_complete,
            "phase": self.phase.value,
            "outing_rewards": self.outing_rewards.snapshot(),
            "floor_one_cleared": self.floor_one_cleared,
            "floor_one_runs_started_after_clear": (
                self.floor_one_runs_started_after_clear
            ),
            "outing_xp_multiplier_percent": (
                self.outing_xp_multiplier_percent
            ),
            "floor_two_cleared": self.floor_two_cleared,
            "floor_two_runs_started_after_clear": (
                self.floor_two_runs_started_after_clear
            ),
            "floor_two_run_id": self.floor_two_run_id,
            "floor_two_outing_xp_multiplier_percent": (
                self.floor_two_outing_xp_multiplier_percent
            ),
            "floor_three_cleared": self.floor_three_cleared,
            "floor_three_runs_started_after_clear": (
                self.floor_three_runs_started_after_clear
            ),
            "floor_three_run_id": self.floor_three_run_id,
            "floor_three_outing_xp_multiplier_percent": (
                self.floor_three_outing_xp_multiplier_percent
            ),
            "floor_four_runs_started_after_clear": (
                self.floor_four_runs_started_after_clear
            ),
            "floor_four_run_id": self.floor_four_run_id,
            "floor_four_outing_xp_multiplier_percent": (
                self.floor_four_outing_xp_multiplier_percent
            ),
            "floor_four_cleared": self.floor_four_cleared,
            "floor_five_cleared": self.floor_five_cleared,
            "region_two_unlocked": self.region_two_unlocked,
            "floor_five_approach_run_id": self.floor_five_approach_run_id,
            "floor_five_reunion_run_id": self.floor_five_reunion_run_id,
            "resolved_run_events": list(self.resolved_run_events),
            "hub_economy": self.hub_economy,
        }
        return snapshot

    def _validate_party_members(self, party_members):
        if not isinstance(party_members, tuple) or len(party_members) != 2:
            raise TypeError("Floor 1 requires the two-member tutorial party")
        if not all(isinstance(member, PlayerState) for member in party_members):
            raise TypeError("party_members must contain PlayerState values")
        if tuple(_drifter_id(member) for member in party_members) != self._active_drifter_ids:
            raise ValueError("party_members do not match the active party")

    secured_xp_awards = staticmethod(calculate_secured_xp_awards)

    def _bank_rewards(self, party_members, rewards, *, experience_awards=None):
        if experience_awards is None:
            experience_awards = self.secured_xp_awards(
                party_members,
                rewards.experience,
            )
        elif len(experience_awards) != len(party_members):
            raise ValueError("secured XP awards must match eligible Drifters")
        for member, award in zip(party_members, experience_awards):
            member.exp_state.validate_gain_amount(award)
        for member, award in zip(party_members, experience_awards):
            member.gain_experience(award)
        self._restore_party(party_members)
        self._shared_gold += rewards.gold
        for item_id, quantity in rewards.items.items():
            self._shared_items[item_id] = self._shared_items.get(item_id, 0) + quantity

    def _grant_first_clear_rewards(self, floor_id):
        for reward in FIRST_CLEAR_REWARDS:
            if reward.floor_id == floor_id:
                self._shared_items[reward.item_id] = (
                    self._shared_items.get(reward.item_id, 0) + reward.quantity
                )

    def _secure_unsecured_equipment(self):
        self._equipment_instances = [
            item if item.secured else item.with_security(secured=True)
            for item in self._equipment_instances
        ]

    def _discard_unsecured_equipment(self, members):
        lost_ids = {
            item.instance_id
            for item in self._equipment_instances
            if not item.secured
        }
        if not lost_ids:
            return
        for member in members:
            refs = member.equipped_equipment_ids
            changed = False
            for slot_id, instance_id in refs.items():
                if instance_id in lost_ids:
                    refs[slot_id] = None
                    changed = True
            if changed:
                member.set_equipped_equipment_ids(refs)
        self._equipment_instances = [
            item
            for item in self._equipment_instances
            if item.instance_id not in lost_ids
        ]

    def _equipment_members(self, party_members, recruited_members):
        if recruited_members is None:
            members = tuple(party_members) + self._companions
        else:
            if not isinstance(recruited_members, (tuple, list)):
                raise TypeError("recruited_members must be a sequence")
            members = tuple(recruited_members)
        if any(not isinstance(member, PlayerState) for member in members):
            raise TypeError("recruited_members must contain PlayerState values")
        unique = []
        seen = set()
        for member in members:
            identity = id(member)
            if identity not in seen:
                seen.add(identity)
                unique.append(member)
        if any(id(member) not in seen for member in party_members):
            raise ValueError("recruited_members must include the active party")
        return tuple(unique)

    @staticmethod
    def _restore_party(party_members):
        for member in party_members:
            member.health.heal(member.health.maximum)
            member.mana_resource.restore(member.mana_resource.maximum)


def _require_player_state(value, name):
    if not isinstance(value, PlayerState):
        raise TypeError(f"{name} must be a PlayerState")


def _drifter_id(player_state):
    profile = player_state.character.profile
    drifter_id = getattr(profile, "drifter_id", None)
    if drifter_id is None:
        raise ValueError("party members must have canonical Drifter profiles")
    return _canonical_id(drifter_id, "Drifter ID")


def _optional_drifter_id(player_state):
    profile = player_state.character.profile
    drifter_id = getattr(profile, "drifter_id", None)
    return None if drifter_id is None else _canonical_id(drifter_id, "Drifter ID")


def _canonical_id(value, name):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string")
    return value


__all__ = [
    "COMPANION_RECRUITMENT_COST",
    "MAX_CARRIED_SUPPLY_UNITS",
    "DungeonPhase",
    "OutingRewards",
    "PartyState",
    "validate_run_event",
    "validate_run_event_history",
]
