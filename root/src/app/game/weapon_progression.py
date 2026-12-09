"""Authoritative weapon-improvement and dismantling actions."""

from dataclasses import dataclass

import app.randomness as random
from app.iteration import first_or_none
from app.content.catalog import get_weapon_spec
from app.content.weapon_progression_spec import (
    QUALITY_GATES,
    TIER_V_ATTEMPT_SPEC,
    get_dismantle_spec,
    get_improvement_recipe,
    improvement_roll,
    salvage_double_yield_chance,
    get_weapon_component_spec,
    component_required_clear_flag,
)
from app.game.party_state import DungeonPhase
from app.game.game_state import GameState
from app.player.player_state import PlayerState


@dataclass(frozen=True)
class WeaponProgressionResult:
    success: bool
    reason: str | None = None
    slot_progress: int | None = None
    roll: int | None = None
    material_id: str | None = None
    component_id: str | None = None
    slot_id: str | None = None
    crafting_level: int = 1
    _materials: tuple[tuple[str, int], ...] = ()
    attempted: bool = False
    _materials_spent: tuple[tuple[str, int], ...] = ()

    @property
    def materials(self):
        return dict(self._materials)

    @property
    def materials_spent(self):
        return dict(self._materials_spent)


class WeaponProgressionPreview:
    __slots__ = (
        "action",
        "reason",
        "item_id",
        "slot_id",
        "material_id",
        "material_quantity",
        "available_quantity",
        "slot_progress",
        "output_material_ids",
        "maximum_yield",
        "blocked_reason",
    )

    def __init__(
        self,
        action,
        reason=None,
        item_id=None,
        slot_id=None,
        material_id=None,
        material_quantity=0,
        available_quantity=0,
        slot_progress=None,
        output_material_ids=(),
        maximum_yield=0,
        blocked_reason=None,
    ):
        self.action = action
        self.reason = reason
        self.item_id = item_id
        self.slot_id = slot_id
        self.material_id = material_id
        self.material_quantity = material_quantity
        self.available_quantity = available_quantity
        self.slot_progress = slot_progress
        self.output_material_ids = output_material_ids
        self.maximum_yield = maximum_yield
        self.blocked_reason = blocked_reason

    def __setattr__(self, name, value):
        if hasattr(self, name):
            raise AttributeError("WeaponProgressionPreview is immutable")
        object.__setattr__(self, name, value)

    @property
    def can_apply(self):
        return self.reason is None


class WeaponProgressionService:
    def __init__(self, game_state, *, rng=random):
        if not isinstance(game_state, GameState):
            raise TypeError("game_state must be a GameState")
        if not callable(getattr(rng, "randint", None)):
            raise TypeError("rng must provide randint")
        if not callable(getattr(rng, "choice", None)):
            raise TypeError("rng must provide choice")
        self._game_state = game_state
        self._rng = rng

    def improve_slot(self, *, target_drifter_id, slot_id):
        preview = self.preview_improve_slot(
            target_drifter_id=target_drifter_id,
            slot_id=slot_id,
        )
        if not preview.can_apply:
            return self._failure(preview.reason, preview.slot_progress)
        player = self._target_at_hub(target_drifter_id)
        state = player.signature_weapon_state
        current = preview.slot_progress
        recipe = get_improvement_recipe(preview.material_id)
        next_gate = next(gate for gate in QUALITY_GATES if current < gate)

        roll = improvement_roll(
            self._game_state.party_state.crafting_level,
            self._rng,
        )
        new_progress = min(next_gate, current + roll)

        party = self._game_state.party_state
        if not party.spend_shared_items(
            {preview.material_id: preview.material_quantity}
        ):
            return self._failure("insufficient_materials", current)
        state.set_slot_progress(preview.slot_id, new_progress)
        party.add_crafting_experience(recipe.crafting_award)
        return WeaponProgressionResult(
            success=True,
            slot_progress=new_progress,
            roll=roll,
            material_id=preview.material_id,
            crafting_level=party.crafting_level,
        )

    def preview_improve_slot(self, *, target_drifter_id, slot_id):
        player = self._target_at_hub(target_drifter_id)
        state = player.signature_weapon_state
        weapon_spec = get_weapon_spec(state.weapon_id)
        slot = first_or_none(
            candidate
            for candidate in weapon_spec.progression.slots
            if candidate.slot_id == slot_id
        )
        if slot is None:
            raise ValueError(f"unknown signature weapon slot: {slot_id}")

        current = state.slot_progress[slot.slot_id]
        grade = min(4, current // 25 + 1)
        material_id = f"grade_{('i', 'ii', 'iii', 'iv')[grade - 1]}_{slot.material_family}"
        recipe = get_improvement_recipe(material_id)
        reason = None
        if current >= 100:
            reason = "maximum_progress"
        else:
            previous_gate = current // 25 * 25
            if previous_gate and not self._tier_is_unlocked(state, previous_gate):
                reason = "tier_locked"
            elif self._game_state.party_state.shared_items.get(material_id, 0) < recipe.material_cost:
                reason = "insufficient_materials"
        available = self._game_state.party_state.shared_items.get(material_id, 0)
        return WeaponProgressionPreview(
            "improve_slot",
            reason,
            slot_id=slot_id,
            material_id=material_id,
            material_quantity=recipe.material_cost,
            available_quantity=available,
            slot_progress=current,
        )

    def dismantle(self, *, target_drifter_id, item_id, quantity=1):
        preview = self.preview_dismantle(
            target_drifter_id=target_drifter_id,
            item_id=item_id,
            quantity=quantity,
        )
        if not preview.can_apply:
            return self._failure(preview.reason)
        party = self._game_state.party_state

        outputs = {}
        chance = salvage_double_yield_chance(party.crafting_level)
        for _ in range(quantity):
            material_id = self._rng.choice(preview.output_material_ids)
            yield_count = 1
            if (
                preview.maximum_yield > 1
                and self._rng.randint(1, 100) <= chance
            ):
                yield_count = 2
            outputs[material_id] = outputs.get(material_id, 0) + yield_count

        if not party.spend_shared_items({item_id: quantity}):
            return self._failure("insufficient_items")
        party.add_shared_items(outputs)
        return WeaponProgressionResult(
            success=True,
            crafting_level=party.crafting_level,
            _materials=tuple(sorted(outputs.items())),
        )

    def preview_dismantle(self, *, target_drifter_id, item_id, quantity=1):
        self._target_at_hub(target_drifter_id)
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise TypeError("quantity must be an integer")
        if quantity < 1:
            raise ValueError("quantity must be positive")
        spec = get_dismantle_spec(item_id)
        available = self._game_state.party_state.shared_items.get(item_id, 0)
        return WeaponProgressionPreview(
            "dismantle",
            None if available >= quantity else "insufficient_items",
            item_id=item_id,
            material_quantity=quantity,
            available_quantity=available,
            output_material_ids=spec.output_material_ids,
            maximum_yield=spec.maximum_yield,
        )

    def craft_component(self, *, target_drifter_id, component_id):
        preview = self.preview_craft_component(
            target_drifter_id=target_drifter_id,
            component_id=component_id,
        )
        if not preview.can_apply:
            return self._failure(preview.reason)
        player = self._target_at_hub(target_drifter_id)
        state = player.signature_weapon_state
        progression = get_weapon_spec(state.weapon_id).progression
        component = get_weapon_component_spec(progression, component_id)

        party = self._game_state.party_state
        if not party.spend_shared_items(
            {component.recipe_material_id: component.recipe_cost}
        ):
            return self._failure("insufficient_materials")
        state.install_component(component.slot_id, component_id)
        party.add_crafting_experience(component.crafting_award)
        return WeaponProgressionResult(
            success=True,
            material_id=component.recipe_material_id,
            component_id=component.component_id,
            slot_id=component.slot_id,
            crafting_level=party.crafting_level,
        )

    def preview_craft_component(self, *, target_drifter_id, component_id):
        player = self._target_at_hub(target_drifter_id)
        state = player.signature_weapon_state
        progression = get_weapon_spec(state.weapon_id).progression
        try:
            component = get_weapon_component_spec(progression, component_id)
        except (TypeError, ValueError):
            return WeaponProgressionPreview("craft_component", "unknown_component", item_id=component_id)
        if component.is_starting or component.recipe_material_id is None:
            return WeaponProgressionPreview("craft_component", "not_craftable", item_id=component_id)
        required_clear_flag = component_required_clear_flag(component)
        if (
            required_clear_flag is not None
            and not getattr(self._game_state.party_state, required_clear_flag)
        ):
            return WeaponProgressionPreview(
                "craft_component",
                "tier_locked",
                item_id=component_id,
                blocked_reason=f"requires_{required_clear_flag}",
            )
        if component.slot_id not in state.components:
            return WeaponProgressionPreview("craft_component", "wrong_slot", item_id=component_id)
        if state.components[component.slot_id] == component_id:
            return WeaponProgressionPreview("craft_component", "already_installed", item_id=component_id, slot_id=component.slot_id)
        available = self._game_state.party_state.shared_items.get(component.recipe_material_id, 0)
        return WeaponProgressionPreview(
            "craft_component",
            None if available >= component.recipe_cost else "insufficient_materials",
            item_id=component_id,
            slot_id=component.slot_id,
            material_id=component.recipe_material_id,
            material_quantity=component.recipe_cost,
            available_quantity=available,
        )

    def attempt_tier_v(self, *, target_drifter_id):
        preview = self.preview_tier_v(target_drifter_id=target_drifter_id)
        if not preview.can_apply:
            return self._failure(preview.reason)
        player = self._target_at_hub(target_drifter_id)
        state = player.signature_weapon_state
        party = self._game_state.party_state
        costs = dict(TIER_V_ATTEMPT_SPEC.material_costs)
        succeeded = (
            self._rng.randint(1, 100)
            <= TIER_V_ATTEMPT_SPEC.success_chance_percent
        )
        if not party.spend_shared_items(costs):
            return self._failure("insufficient_materials")

        attempted = True
        if succeeded:
            state.mark_tier_v_success()
            return WeaponProgressionResult(
                success=True,
                attempted=attempted,
                _materials_spent=tuple(sorted(costs.items())),
                crafting_level=party.crafting_level,
            )
        return WeaponProgressionResult(
            success=False,
            reason="tier_v_failed",
            attempted=attempted,
            _materials_spent=tuple(sorted(costs.items())),
            crafting_level=party.crafting_level,
        )

    def preview_tier_v(self, *, target_drifter_id):
        player = self._target_at_hub(target_drifter_id)
        state = player.signature_weapon_state
        party = self._game_state.party_state
        reason = (
            "tier_v_already_complete"
            if state.tier_v_success
            else "tier_locked"
            if any(progress < 100 for progress in state.slot_progress.values())
            or party.crafting_level < 100
            else "insufficient_materials"
            if any(
                party.shared_items.get(item_id, 0) < quantity
                for item_id, quantity in TIER_V_ATTEMPT_SPEC.material_costs
            )
            else None
        )
        return WeaponProgressionPreview(
            "tier_v",
            reason,
            available_quantity=0,
        )

    def _target_at_hub(self, target_drifter_id):
        if not isinstance(target_drifter_id, str) or not target_drifter_id:
            raise ValueError("target_drifter_id must identify a current party member")
        party = self._game_state.party_state
        if party.phase not in {DungeonPhase.HUB, DungeonPhase.PARTY_READY}:
            raise ValueError("weapon progression is only available at the Hub")
        try:
            return self._game_state.member_for_drifter_id(target_drifter_id)
        except ValueError as error:
            raise ValueError("target Drifter is not in the current party") from error

    def _tier_is_unlocked(self, state, gate):
        return (
            all(progress >= gate for progress in state.slot_progress.values())
            and self._game_state.party_state.crafting_level >= gate
        )

    def _failure(self, reason, slot_progress=None):
        return WeaponProgressionResult(
            success=False,
            reason=reason,
            slot_progress=slot_progress,
            crafting_level=self._game_state.party_state.crafting_level,
        )


__all__ = (
    "WeaponProgressionPreview",
    "WeaponProgressionResult",
    "WeaponProgressionService",
)
