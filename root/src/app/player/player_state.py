"""Persistent player state for one playthrough."""

from dataclasses import dataclass

from app.items.weapon import Weapon
from app.combat.move import DamageType
from app.content.weapon_progression_spec import (
    project_component_move_effects,
    project_weapon_stat_bonuses,
)
from app.player import resources
from app.player import progression
from app.player import scaling
from app.snapshot import to_plain_value
from app.player.character import Character
from app.player.character_run_state import (
    CharacterRunCheckpoint,
    CharacterRunState,
)
from app.player.advancement_state import (
    AdvancementState,
    move_id_for_name,
    move_ids_for_kit,
)
from app.player.inventory import Inventory
from app.player.signature_weapon_state import SignatureWeaponState


@dataclass(frozen=True)
class PlayerBattleCheckpoint:
    health_current: int
    mana_current: int
    super_current: int
    character_run_state: CharacterRunCheckpoint


class PlayerState:
    EQUIPMENT_REFERENCE_SLOTS = (
        "helm",
        "chest",
        "gloves",
        "boots",
        "ring",
        "pendant",
    )
    EQUIPMENT_SLOTS = (
        "weapon",
        "off_hand",
        "head",
        "body",
        "accessory",
    )

    def __init__(self, character: Character, gold: int = 0):
        if not isinstance(character, Character):
            raise TypeError("character must be a Character instance")

        self._character = character
        self._drifter_id = self._resolve_drifter_id(character)
        self._gold = self._validate_gold_amount(gold)
        self._growth_points = 0
        self._discovery_growth_points_awarded = 0
        self._inventory = Inventory()
        self._character_run_state = CharacterRunState(
            inventory=character.starting_run_inventory,
            prepared_payloads=character.starting_prepared_payloads,
        )
        self._super_resource = resources.Super()
        self._equipment = {
            slot: None
            for slot in self.EQUIPMENT_SLOTS
        }
        self._equipped_equipment_ids = {
            slot: None
            for slot in self.EQUIPMENT_REFERENCE_SLOTS
        }
        self._equipment_stat_bonuses = {}
        self._equipment_combat_effects = ()
        for slot, item in getattr(character, "starting_equipment", {}).items():
            self._validate_equipment_slot(slot)
            self._equipment[slot] = item
        signature_weapon = self._equipment["weapon"]
        if not isinstance(signature_weapon, Weapon):
            raise ValueError("a Drifter must start with a signature weapon")
        from app.content.catalog import get_weapon_spec

        weapon_spec = get_weapon_spec(signature_weapon.item_id)
        self._signature_weapon_state = SignatureWeaponState(
            signature_weapon.item_id,
            weapon_spec.progression,
        )
        normal_move_ids, super_move_ids = move_ids_for_kit(
            self._drifter_id,
            character.combat_moves,
        )
        self._advancement_state = AdvancementState(
            self._drifter_id,
            normal_move_ids,
            super_move_ids,
        )

    @property
    def character(self):
        return self._character

    @property
    def inventory(self):
        return self._inventory

    @property
    def signature_weapon_state(self):
        return self._signature_weapon_state

    @property
    def drifter_id(self):
        return self._drifter_id

    @property
    def advancement_state(self):
        return self._advancement_state

    @property
    def purchased_passive_skill_ids(self):
        return self._advancement_state.purchased_passive_skill_ids

    @property
    def purchased_active_skill_ids(self):
        return self._advancement_state.purchased_active_skill_ids

    @property
    def available_normal_move_ids(self):
        return self._advancement_state.available_normal_move_ids

    @property
    def available_super_move_ids(self):
        return self._advancement_state.available_super_move_ids

    @property
    def equipped_normal_move_ids(self):
        return self._advancement_state.equipped_normal_move_ids

    @property
    def character_run_state(self):
        return self._character_run_state

    @property
    def gold(self):
        return self._gold

    @property
    def equipment(self):
        return dict(self._equipment)

    @property
    def equipped_equipment_ids(self):
        return dict(self._equipped_equipment_ids)

    @property
    def health(self):
        return self.character.health

    @property
    def mana_resource(self):
        return self.character.mana_resource

    @property
    def super_resource(self):
        return self._super_resource

    @property
    def generates_super(self):
        return True

    @property
    def can_defend(self):
        return True

    @property
    def level_state(self):
        return self.character.level_state

    @property
    def exp_state(self):
        return self.character.exp_state

    @property
    def growth_points(self):
        return self._growth_points

    @property
    def purchased_stat_points(self):
        return self._advancement_state.purchased_stat_points

    @property
    def respec_count(self):
        return self._advancement_state.respec_count

    @property
    def permanent_discovery_bonuses(self):
        return {
            "max_hp": self.character.permanent_max_hp_bonus,
            "max_mana": self.character.permanent_max_mana_bonus,
            "growth_points_awarded": self._discovery_growth_points_awarded,
        }

    @property
    def stats(self):
        return self.character.stats

    @property
    def combat_moves(self):
        from app.content.advancement_combat_spec import get_advancement_move

        character_moves = self.character.combat_moves
        starting_ids = (
            self._advancement_state.starting_normal_move_ids
            + self._advancement_state.starting_super_move_ids
        )
        character_move_ids = {
            move_id_for_name(self.drifter_id, move.name)
            for move in character_moves
        }
        if (
            not self.purchased_active_skill_ids
            and self.equipped_normal_move_ids
            == self._advancement_state.starting_normal_move_ids
            and set(starting_ids).issubset(character_move_ids)
        ):
            weapon = self.get_equipped("weapon")
            if not isinstance(weapon, Weapon) or weapon.item_id != self.signature_weapon_state.weapon_id:
                return character_moves
            from app.content.catalog import get_weapon_spec

            progression = get_weapon_spec(weapon.item_id).progression
            return project_component_move_effects(
                progression,
                self.signature_weapon_state.components,
                character_moves,
            )

        starting_moves = {
            move_id_for_name(self.drifter_id, move.name): move
            for move in character_moves
        }
        normal_moves = []
        for move_id in self.equipped_normal_move_ids:
            move = starting_moves.get(move_id)
            if move is None:
                if move_id in self._advancement_state.starting_normal_move_ids:
                    continue
                move = get_advancement_move(move_id)
            normal_moves.append(move)

        super_moves = []
        for move_id in self.available_super_move_ids:
            move = starting_moves.get(move_id)
            if move is None:
                if move_id in self._advancement_state.starting_super_move_ids:
                    continue
                move = get_advancement_move(move_id)
            super_moves.append(move)

        tracked_ids = set(
            self._advancement_state.starting_normal_move_ids
            + self._advancement_state.starting_super_move_ids
            + self.purchased_active_skill_ids
        )
        legacy_extension_moves = tuple(
            move
            for move in character_moves
            if move_id_for_name(self.drifter_id, move.name) not in tracked_ids
        )
        moves = tuple(normal_moves) + tuple(super_moves) + legacy_extension_moves
        weapon = self.get_equipped("weapon")
        if not isinstance(weapon, Weapon):
            return moves
        if weapon.item_id != self.signature_weapon_state.weapon_id:
            return moves
        from app.content.catalog import get_weapon_spec

        progression = get_weapon_spec(weapon.item_id).progression
        return project_component_move_effects(
            progression,
            self.signature_weapon_state.components,
            moves,
        )

    @property
    def combat_passive_effects(self):
        from app.content.advancement_combat_spec import (
            get_advancement_passive_effects,
        )

        return (
            get_advancement_passive_effects(self.purchased_passive_skill_ids)
            + self._equipment_combat_effects
        )

    @property
    def class_mechanic(self):
        return self.character.class_mechanic

    @property
    def display_name(self):
        return self.character.display_name

    def effective_stat(self, name):
        base_value = self.stats.effective_stat(name)
        equipment_bonus = self._equipment_stat_bonuses.get(name, 0)
        weapon = self.get_equipped("weapon")
        if isinstance(weapon, Weapon):
            if weapon.item_id == self.signature_weapon_state.weapon_id:
                from app.content.catalog import get_weapon_spec

                progression = get_weapon_spec(weapon.item_id).progression
                if progression is not None:
                    bonuses = project_weapon_stat_bonuses(
                        progression,
                        weapon.stat_bonuses,
                        self.signature_weapon_state.slot_progress,
                        tier_v_success=self.signature_weapon_state.tier_v_success,
                    )
                    return (
                        base_value
                        + equipment_bonus
                        + bonuses.get(name, 0)
                    )
            return base_value + equipment_bonus + weapon.stat_bonuses.get(name, 0)

        return base_value + equipment_bonus

    def defend_reduction_percent(self, damage_type):
        if damage_type == DamageType.PHYSICAL:
            return min(70, 30 + self.effective_stat("strength"))
        if damage_type == DamageType.MAGICAL:
            return min(60, 20 + self.effective_stat("spirit"))
        if damage_type == DamageType.HYBRID:
            return min(50, 10 + self.effective_stat("dexterity"))

        return 0

    def is_alive(self):
        return self.health.is_alive()

    def gain_experience(self, amount):
        amount = self.exp_state.validate_gain_amount(amount)
        levels_gained = self.exp_state.gain(amount)
        if levels_gained:
            self._growth_points += (
                levels_gained * progression.GROWTH_POINTS_PER_LEVEL
            )
            self._recalculate_resource_maximums(
                increase_current=True,
            )

        return levels_gained

    def apply_encounter_reward(self, exp_reward, gold_reward):
        exp_reward = self.exp_state.validate_gain_amount(exp_reward)
        gold_reward = self._validate_gold_amount(gold_reward)

        levels_gained = self.gain_experience(exp_reward)
        self._gold += gold_reward
        return levels_gained

    def increase_permanent_stat(self, stat_name):
        current_value = self.character.permanent_stats.get_stat(stat_name)
        if self._growth_points <= 0:
            raise ValueError("no Growth Points available")
        if current_value >= self.character.permanent_stats.MAXIMUM:
            raise ValueError("stat is already at its maximum")

        new_value = self.character.permanent_stats.increase_stat(
            stat_name,
            1,
        )
        self._advancement_state.record_stat_point(stat_name)
        self._growth_points -= 1
        if stat_name in {"constitution", "spirit"}:
            self._recalculate_resource_maximums(
                increase_current=True,
            )

        return new_value

    def respec_advancement(self):
        stat_points = self._advancement_state.purchased_stat_points
        profile = self.character.profile
        if profile is None:
            raise ValueError("respec requires a canonical Drifter profile")
        for stat_name, amount in stat_points.items():
            current = self.character.permanent_stats.get_stat(stat_name)
            starting = getattr(profile.stats, stat_name)
            if amount > current - starting:
                raise ValueError(
                    f"purchased {stat_name} points exceed the current stat"
                )

        refund = self._advancement_state.complete_respec()
        for stat_name, amount in stat_points.items():
            if amount:
                self.character.permanent_stats.decrease_stat(stat_name, amount)
        self._growth_points += refund
        self._recalculate_resource_maximums()
        return refund

    def increase_permanent_max_hp(self, amount):
        amount = self._validate_discovery_bonus(amount)
        if amount == 0:
            return self.health.maximum
        self.character.permanent_max_hp_bonus += amount
        self._recalculate_resource_maximums()
        return self.health.maximum

    def increase_permanent_max_mana(self, amount):
        amount = self._validate_discovery_bonus(amount)
        if amount == 0:
            return self.mana_resource.maximum
        self.character.permanent_max_mana_bonus += amount
        self._recalculate_resource_maximums()
        return self.mana_resource.maximum

    def gain_permanent_discovery_growth_points(self, amount):
        amount = self._validate_discovery_bonus(amount)
        self._growth_points += amount
        self._discovery_growth_points_awarded += amount
        return self.growth_points

    def purchase_advancement(self, skill_id):
        skill = self._advancement_state.validate_purchase(
            skill_id,
            level=self.level_state.current,
            growth_points=self.growth_points,
        )
        self._growth_points -= skill.gp_cost
        self._advancement_state.record_purchase(skill)
        return skill

    def equip_normal_move(self, move_id, *, slot):
        return self._advancement_state.equip_normal_move(move_id, slot=slot)

    def set_equipped_equipment_ids(self, values):
        if (
            not isinstance(values, dict)
            or set(values) != set(self.EQUIPMENT_REFERENCE_SLOTS)
            or any(
                value is not None and (not isinstance(value, str) or not value)
                for value in values.values()
            )
        ):
            raise ValueError("equipment references must map every slot to an ID or null")
        self._equipped_equipment_ids = dict(values)

    def apply_equipment_projection(self, stat_bonuses, combat_effects):
        if not isinstance(stat_bonuses, dict):
            raise TypeError("equipment stat bonuses must be a mapping")
        if any(
            name not in self.character.permanent_stats.STAT_NAMES
            for name in stat_bonuses
        ):
            raise ValueError("equipment contains an unknown stat bonus")
        if any(
            isinstance(value, bool) or not isinstance(value, int)
            for value in stat_bonuses.values()
        ):
            raise TypeError("equipment stat bonuses must be integers")
        from app.combat.passive_effect import PassiveCombatEffect

        if not isinstance(combat_effects, tuple) or any(
            not isinstance(effect, PassiveCombatEffect)
            for effect in combat_effects
        ):
            raise TypeError("equipment combat effects must be passive effects")
        self._equipment_stat_bonuses = dict(stat_bonuses)
        self._equipment_combat_effects = combat_effects
        self._recalculate_resource_maximums()

    def _recalculate_resource_maximums(self, *, increase_current=False):
        health_maximum = scaling.maximum_hp_from_constitution(
            self.stats.effective_stat("constitution")
            + self._equipment_stat_bonuses.get("constitution", 0),
            level=self.level_state.current,
        ) + self.character.permanent_max_hp_bonus
        mana_maximum = scaling.maximum_mana_from_spirit(
            self.stats.effective_stat("spirit")
            + self._equipment_stat_bonuses.get("spirit", 0),
            level=self.level_state.current,
        ) + self.character.permanent_max_mana_bonus
        self.character._set_resource_maximum(
            self.health,
            health_maximum,
            increase_current=increase_current,
        )
        self.character._set_resource_maximum(
            self.mana_resource,
            mana_maximum,
            increase_current=increase_current,
        )

    def add_gold(self, amount):
        self._gold += self._validate_gold_amount(amount)
        return self.gold

    def can_afford(self, amount):
        amount = self._validate_gold_amount(amount)
        return self.gold >= amount

    def spend_gold(self, amount):
        amount = self._validate_gold_amount(amount)
        if not self.can_afford(amount):
            return False

        self._gold -= amount
        return True

    def equip(self, slot, item):
        self._validate_equipment_slot(slot)
        if item is None:
            raise ValueError("item must not be None")
        if not self.inventory.contains(item):
            raise ValueError("item must be in inventory before it can be equipped")

        removed = self.inventory.remove_item(item)
        if not removed:
            raise ValueError("item must be in inventory before it can be equipped")

        previous_item = self._equipment[slot]
        self._equipment[slot] = item

        if previous_item is not None:
            self.inventory.add_item(previous_item)

        return previous_item

    def unequip(self, slot):
        self._validate_equipment_slot(slot)
        equipped_item = self._equipment[slot]
        if equipped_item is None:
            return None

        self._equipment[slot] = None
        self.inventory.add_item(equipped_item)
        return equipped_item

    def get_equipped(self, slot):
        self._validate_equipment_slot(slot)
        return self._equipment[slot]

    def create_battle_checkpoint(self):
        return PlayerBattleCheckpoint(
            health_current=self.health.current,
            mana_current=self.mana_resource.current,
            super_current=self.super_resource.current,
            character_run_state=self.character_run_state.create_checkpoint(),
        )

    def restore_battle_checkpoint(self, checkpoint):
        if not isinstance(checkpoint, PlayerBattleCheckpoint):
            raise TypeError("checkpoint must be a PlayerBattleCheckpoint")
        self.health.current = self.health.clamp(checkpoint.health_current)
        self.mana_resource.current = self.mana_resource.clamp(
            checkpoint.mana_current
        )
        self.super_resource.current = self.super_resource._validate_current(
            checkpoint.super_current
        )
        self.character_run_state.restore_checkpoint(
            checkpoint.character_run_state
        )

    def clone(self):
        profile = self.character.profile
        if profile is None:
            raise ValueError("player state cannot be cloned without a profile")
        return self.from_persistent_snapshot(
            profile.create_character(),
            self.snapshot(),
            inventory_items=self.inventory.items,
            equipment_items=self.equipment,
            run_checkpoint=self.character_run_state.create_checkpoint(),
        )

    @classmethod
    def from_persistent_snapshot(
        cls,
        character,
        snapshot,
        *,
        inventory_items,
        equipment_items,
        run_checkpoint,
    ):
        player_state = cls(character, gold=snapshot["gold"])
        for stat_name, value in snapshot["attributes"].items():
            character.permanent_stats.set_stat(stat_name, value)
        character.level = snapshot["progression"]["level"]
        player_state._recalculate_resource_maximums()
        character.exp_state.current = snapshot["progression"]["exp"]
        player_state._growth_points = snapshot["progression"]["growth_points"]
        discovery_bonuses = snapshot.get(
            "permanent_discovery_bonuses",
            {"max_hp": 0, "max_mana": 0, "growth_points_awarded": 0},
        )
        character.permanent_max_hp_bonus = discovery_bonuses["max_hp"]
        character.permanent_max_mana_bonus = discovery_bonuses["max_mana"]
        player_state._discovery_growth_points_awarded = discovery_bonuses[
            "growth_points_awarded"
        ]
        player_state._recalculate_resource_maximums()
        if "advancement" in snapshot:
            normal_move_ids, super_move_ids = move_ids_for_kit(
                player_state.drifter_id,
                character.combat_moves,
            )
            player_state._advancement_state = AdvancementState.from_snapshot(
                player_state.drifter_id,
                normal_move_ids,
                super_move_ids,
                snapshot["advancement"],
                level=character.level_state.current,
            )
        character.health.current = snapshot["resources"]["health"]["current"]
        character.mana_resource.current = snapshot["resources"]["mana"]["current"]
        player_state.super_resource.current = snapshot["resources"]["super"]["current"]
        player_state._inventory._items = list(inventory_items)
        player_state._equipment = dict(equipment_items)
        equipment_refs = snapshot.get(
            "equipment_refs",
            {slot: None for slot in cls.EQUIPMENT_REFERENCE_SLOTS},
        )
        if (
            not isinstance(equipment_refs, dict)
            or set(equipment_refs) != set(cls.EQUIPMENT_REFERENCE_SLOTS)
            or any(
                value is not None and (not isinstance(value, str) or not value)
                for value in equipment_refs.values()
            )
        ):
            raise ValueError("equipment_refs must map every equipment slot to an ID or null")
        player_state._equipped_equipment_ids = dict(equipment_refs)
        signature_snapshot = snapshot.get("signature_weapon")
        if signature_snapshot is not None:
            from app.content.catalog import get_weapon_spec

            weapon_spec = get_weapon_spec(signature_snapshot["weapon_id"])
            player_state._signature_weapon_state = SignatureWeaponState.from_snapshot(
                signature_snapshot,
                weapon_spec.progression,
            )
        player_state.character_run_state.restore_checkpoint(run_checkpoint)
        return player_state

    def snapshot(self):
        profile = self._snapshot_profile()
        snapshot = {
            "identity": {
                "display_name": self.character.display_name,
                "full_display_name": self.character.full_display_name,
                "archetype_name": self.character.archetype_name,
                "profile": profile,
            },
            "attributes": self.character.permanent_stats.as_dict(),
            "resources": {
                "health": {
                    "current": self.health.current,
                    "maximum": self.health.maximum,
                },
                "mana": {
                    "current": self.mana_resource.current,
                    "maximum": self.mana_resource.maximum,
                },
                "super": {
                    "current": self.super_resource.current,
                    "maximum": self.super_resource.maximum,
                },
            },
            "progression": {
                "level": self.level_state.current,
                "exp": self.exp_state.current,
                "growth_points": self.growth_points,
            },
            "permanent_discovery_bonuses": self.permanent_discovery_bonuses,
            "advancement": self._advancement_state.snapshot(),
            "gold": self.gold,
            "signature_weapon": self.signature_weapon_state.snapshot(),
            "inventory": [
                self._snapshot_item(item, f"player.inventory[{index}]")
                for index, item in enumerate(self.inventory.items)
            ],
            "run_state": self.character_run_state.snapshot(),
            "equipment": {
                slot: self._snapshot_item(item, f"player.equipment.{slot}")
                for slot, item in self.equipment.items()
            },
            "equipment_refs": self.equipped_equipment_ids,
            "combat": {
                "moves": [
                    self._snapshot_move(move)
                    for move in self.combat_moves
                ],
                "class_mechanic": to_plain_value(
                    self.class_mechanic,
                    "player.combat.class_mechanic",
                ),
            },
        }
        return to_plain_value(snapshot, "player")

    @staticmethod
    def _resolve_drifter_id(character):
        profile = character.profile
        if profile is not None:
            return profile.drifter_id

        from app.content.catalog import DRIFTER_SPECS

        for spec in DRIFTER_SPECS:
            if spec.archetype_name == character.archetype_name:
                return spec.drifter_id
        return "unregistered_drifter"

    @staticmethod
    def _validate_gold_amount(amount):
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise TypeError("gold amount must be an integer")
        if amount < 0:
            raise ValueError("gold amount must not be negative")

        return amount

    @staticmethod
    def _validate_discovery_bonus(amount):
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise TypeError("discovery bonus must be an integer")
        if amount < 0:
            raise ValueError("discovery bonus must not be negative")
        return amount

    def _validate_equipment_slot(self, slot):
        if slot not in self.EQUIPMENT_SLOTS:
            raise ValueError(f"invalid equipment slot: {slot}")

    def _snapshot_profile(self):
        profile = self.character.profile
        if profile is None:
            return None

        return {
            "choice": profile.choice,
            "short_name": profile.short_name,
            "display_name": profile.display_name,
        }

    def _snapshot_move(self, move):
        return to_plain_value(
            {
                "name": move.name,
                "kind": move.kind.value,
                "resource_type": move.resource_type.value,
                "resource_cost": move.resource_cost,
                "power": move.power,
                "scales_with": [
                    attribute.value
                    for attribute in move.scales_with
                ],
                "accuracy": move.accuracy,
                "target": move.target.value,
                "damage_type": move.damage_type.value,
                "mechanic": move.mechanic,
                "description": move.description,
            },
            f"player.combat.moves.{move.name}",
        )

    def _snapshot_item(self, item, path):
        if item is None:
            return None

        if self._is_supported_weapon_item(item):
            return to_plain_value(
                {
                    "type": item.persistence_key,
                    "name": item.name,
                    "weapon_type": item.weapon_type,
                    "intended_wielder": item.intended_wielder,
                    "stat_bonuses": item.stat_bonuses,
                    "value": item.value,
                    "description": item.description,
                },
                path,
            )

        return to_plain_value(item, path)

    @staticmethod
    def _is_supported_weapon_item(item):
        return isinstance(item, Weapon)
