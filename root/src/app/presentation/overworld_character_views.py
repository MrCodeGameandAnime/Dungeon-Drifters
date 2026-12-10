"""Renderer-neutral characterview view projections."""

from app.content.advancement_combat_spec import get_advancement_move
from app.content.advancement_spec import AdvancementSkillKind, get_drifter_advancement_skills
from app.content.catalog import get_weapon_spec
from app.content.weapon_progression_spec import derive_weapon_identities, get_weapon_component_spec
from app.items.weapon import Weapon
from app.player.advancement_state import move_id_for_name
from app.presentation.overworld_models import AdvancementSkillOptionView, CharacterOverviewView, MerchantTargetView, OverworldAvailabilityReason, SkillLoadoutSlotView, SkillMoveView, SkillsView, StatBonusView, StatRowView, WeaponComponentSlotView, WeaponView

from app.presentation.overworld_view_support import (
    STAT_ORDER,
    _component_effect_summary,
    _member_drifter_spec,
)


class CharacterViewBuilder:
    def _character_view(self, game_state, selected_target_id):
        player, selected_target_id, targets = self._selected_party_member(
            game_state,
            selected_target_id,
        )
        level = player.level_state
        exp = player.exp_state
        threshold = level.next_threshold
        fill_bps = (
            10_000
            if threshold is None
            else min(10_000, exp.current * 10_000 // threshold)
        )
        return CharacterOverviewView(
            display_name=player.character.full_display_name,
            archetype_label=player.character.archetype_name,
            stats=self._stats(player),
            level=level.current,
            exp_current=exp.current,
            exp_threshold=threshold,
            exp_fill_bps=fill_bps,
            hp_current=player.health.current,
            hp_maximum=player.health.maximum,
            mana_current=player.mana_resource.current,
            mana_maximum=player.mana_resource.maximum,
            super_current=player.super_resource.current,
            super_maximum=player.super_resource.maximum,
            targets=targets,
            selected_target_id=selected_target_id,
        )

    def _skills_view(
        self,
        game_state,
        selected_target_id,
        *,
        respec_available=False,
        now=None,
    ):
        player, selected_target_id, targets = self._selected_party_member(
            game_state,
            selected_target_id,
        )
        growth_points = player.growth_points
        advancement_specs = get_drifter_advancement_skills(player.drifter_id)
        purchased_ids = set(
            player.purchased_passive_skill_ids
            + player.purchased_active_skill_ids
        )
        level = player.level_state.current
        skill_options = []
        for skill in advancement_specs:
            purchased = skill.skill_id in purchased_ids
            unlocked = level >= skill.minimum_level
            if purchased:
                blocked_reason = "Already purchased"
            elif not unlocked:
                blocked_reason = f"Requires level {skill.minimum_level}"
            elif growth_points < skill.gp_cost:
                blocked_reason = "Insufficient Growth Points"
            else:
                blocked_reason = None
            skill_options.append(
                AdvancementSkillOptionView(
                    skill_id=skill.skill_id,
                    name=skill.name,
                    purpose=skill.purpose,
                    tier=skill.tier,
                    kind=skill.kind.value,
                    gp_cost=skill.gp_cost,
                    minimum_level=skill.minimum_level,
                    purchased=purchased,
                    unlocked=unlocked,
                    can_purchase=blocked_reason is None,
                    blocked_reason=blocked_reason,
                )
            )

        current_moves = player.combat_moves
        move_ids_by_name = {
            move.name: move_id_for_name(player.drifter_id, move.name)
            for move in current_moves
            if move_id_for_name(player.drifter_id, move.name)
            in (
                player.available_normal_move_ids
                + player.available_super_move_ids
            )
        }
        for skill in advancement_specs:
            if skill.kind is AdvancementSkillKind.PASSIVE:
                continue
            move = get_advancement_move(skill.skill_id)
            move_ids_by_name[move.name] = skill.skill_id

        def move_view(move, move_id):
            return SkillMoveView(
                name=move.name,
                description=move.description,
                power=move.power,
                accuracy=move.accuracy,
                resource_type=move.resource_type.value,
                resource_cost=move.resource_cost,
                damage_type=move.damage_type.value,
                move_id=move_id,
            )

        current_move_views = tuple(
            move_view(move, move_ids_by_name.get(move.name))
            for move in current_moves
        )
        available_move_by_id = {
            move_id_for_name(player.drifter_id, move.name): move
            for move in player.character.combat_moves
            if move_id_for_name(player.drifter_id, move.name)
            in player.available_normal_move_ids
        }
        for move in current_moves:
            move_id = move_ids_by_name.get(move.name)
            if move_id in player.available_normal_move_ids:
                available_move_by_id[move_id] = move
        for move_id in player.available_normal_move_ids:
            if move_id not in available_move_by_id:
                available_move_by_id[move_id] = get_advancement_move(move_id)
        available_move_views = tuple(
            move_view(available_move_by_id[move_id], move_id)
            for move_id in player.available_normal_move_ids
        )
        equipped_move_by_id = {
            move.move_id: move for move in available_move_views
        }
        return SkillsView(
            growth_points_available=growth_points,
            growth_message=(
                "Spend 1 Growth Point to increase one permanent stat by 1."
                if growth_points
                else "Earn Growth Points by leveling up."
            ),
            stats=self._stats(player, increase_controls=True),
            moves=current_move_views,
            targets=targets,
            selected_target_id=selected_target_id,
            advancement_options=tuple(skill_options),
            loadout=tuple(
                SkillLoadoutSlotView(slot, equipped_move_by_id[move_id])
                for slot, move_id in enumerate(player.equipped_normal_move_ids)
            ),
            available_moves=available_move_views,
            respec_available=respec_available,
        )

    @staticmethod
    def _selected_party_member(game_state, selected_target_id):
        members = game_state.members_available_to_party
        member_specs = tuple((member, _member_drifter_spec(member)) for member in members)
        target_ids = {spec.drifter_id for _member, spec in member_specs}
        if selected_target_id is None:
            selected_target_id = member_specs[0][1].drifter_id
        elif selected_target_id not in target_ids:
            raise ValueError("selected Drifter is not available in this phase")
        targets = tuple(
            MerchantTargetView(
                drifter_id=spec.drifter_id,
                display_name=member.character.full_display_name,
                selected=spec.drifter_id == selected_target_id,
            )
            for member, spec in member_specs
        )
        member = next(
            member
            for member, spec in member_specs
            if spec.drifter_id == selected_target_id
        )
        return member, selected_target_id, targets

    @staticmethod
    def _stats(player, *, increase_controls=False):
        values = player.character.permanent_stats.as_dict()
        return tuple(
            StatRowView(
                stat_name=name,
                label=label,
                value=values[name],
                increase_visible=increase_controls,
                increase_enabled=(
                    increase_controls
                    and values[name] < player.character.permanent_stats.MAXIMUM
                    and player.growth_points > 0
                ),
                disabled_reason=(
                    None
                    if not increase_controls
                    or (
                        values[name] < player.character.permanent_stats.MAXIMUM
                        and player.growth_points > 0
                    )
                    else (
                        OverworldAvailabilityReason.STAT_AT_MAXIMUM
                        if values[name] >= player.character.permanent_stats.MAXIMUM
                        else OverworldAvailabilityReason.NO_GROWTH_POINTS
                    )
                ),
            )
            for name, label in STAT_ORDER
        )

    def _weapon_view(self, game_state, selected_target_id):
        members = game_state.members_available_to_party
        target_specs = tuple(
            (member, _member_drifter_spec(member))
            for member in members
        )
        target_ids = {spec.drifter_id for _member, spec in target_specs}
        if selected_target_id is None:
            selected_target_id = target_specs[0][1].drifter_id
        elif selected_target_id not in target_ids:
            raise ValueError("selected Drifter is not available in this phase")
        target_member = next(
            member
            for member, spec in target_specs
            if spec.drifter_id == selected_target_id
        )
        weapon = target_member.get_equipped("weapon")
        if not isinstance(weapon, Weapon):
            raise ValueError("the selected Drifter has no equipped signature weapon")
        weapon_spec = get_weapon_spec(weapon.item_id)
        progression = weapon_spec.progression
        component_state = target_member.signature_weapon_state
        bonuses = tuple(
            StatBonusView(label, weapon.stat_bonuses[name])
            for name, label in STAT_ORDER
            if name in weapon.stat_bonuses
        )
        targets = tuple(
            MerchantTargetView(
                drifter_id=spec.drifter_id,
                display_name=member.character.full_display_name,
                selected=spec.drifter_id == selected_target_id,
            )
            for member, spec in target_specs
        )
        component_slots = []
        for slot in progression.slots:
            installed_id = component_state.components[slot.slot_id]
            installed = get_weapon_component_spec(progression, installed_id)
            component_slots.append(
                WeaponComponentSlotView(
                    slot_id=slot.slot_id,
                    label=slot.label,
                    installed_component_id=installed_id,
                    installed_component_name=installed.display_name,
                    installed_effect_summary=_component_effect_summary(installed),
                )
            )
        physical_identity, mystical_identity = derive_weapon_identities(
            progression,
            component_state.components,
        )
        return WeaponView(
            name=weapon.name,
            weapon_type=weapon.weapon_type,
            intended_wielder=weapon.intended_wielder,
            bonuses=bonuses,
            description=weapon.description,
            targets=targets,
            selected_target_id=selected_target_id,
            components=tuple(component_slots),
            physical_identity=physical_identity,
            mystical_identity=mystical_identity,
        )
