"""Renderer-neutral expeditionview view projections."""

from app.content.equipment_spec import get_equipment_template
from app.content.hub_economy import get_supply_item
from app.content.weapon_progression_spec import get_material_spec
from app.game.expedition_state import ASSIGNMENT_CATEGORIES, EXPEDITION_LAUNCH_COST, FLOOR_FIVE_APPROACH_OUTING_ID, category_unavailable_reason, is_expeditions_unlocked
from app.presentation.overworld_models import ExpeditionChoiceView, ExpeditionConfirmationView, ExpeditionReportView, ExpeditionStatusView

from app.presentation.overworld_view_support import (
    _member_drifter_spec,
)


class ExpeditionViewBuilder:
    @staticmethod
    def _floor_label(floor_id):
        return {
            "floor_one": "Floor I",
            "floor_two": "Floor II",
            "floor_three": "Floor III",
            "floor_four": "Floor IV",
            "floor_five": "Floor V",
            FLOOR_FIVE_APPROACH_OUTING_ID: "Floor V Approach",
        }.get(floor_id, floor_id.replace("_", " ").title())

    @staticmethod
    def _category_label(category):
        return {
            "training": "Training",
            "material": "Material",
            "equipment": "Equipment",
            "recovery": "Recovery",
            "scouting": "Scouting",
            "story": "Story",
            "elite": "Elite",
        }.get(category, category.replace("_", " ").title())

    def _expedition_status(self, game_state, now):
        assignment = game_state.expedition_state.active_assignment
        if assignment is None:
            return None
        names = tuple(
            game_state.member_for_drifter_id(drifter_id).character.full_display_name
            for drifter_id in assignment["expedition_drifter_ids"]
        )
        return ExpeditionStatusView(
            destination_floor_label=self._floor_label(
                assignment["destination_floor_id"]
            ),
            category_label=self._category_label(assignment["category"]),
            expedition_member_names=names,
            remaining_seconds=game_state.expedition_state.assignment_remaining_seconds(
                now
            ),
        )

    def _expedition_choices(self, game_state, now):
        if not is_expeditions_unlocked(game_state):
            return ()
        eligible = tuple(
            floor_id
            for floor_id, completed in (
                ("floor_one", game_state.party_state.floor_one_cleared),
                ("floor_two", game_state.party_state.floor_two_cleared),
                ("floor_three", game_state.party_state.floor_three_cleared),
                ("floor_four", game_state.party_state.floor_four_cleared),
                ("floor_five", game_state.party_state.floor_five_cleared),
            )
            if completed
        )
        energy = game_state.expedition_state.preview_energy(now)
        choices = []
        for floor_id in eligible:
            for category in ASSIGNMENT_CATEGORIES:
                reason = category_unavailable_reason(
                    floor_id,
                    category,
                    game_state=game_state,
                )
                if reason is None and energy < EXPEDITION_LAUNCH_COST:
                    reason = f"Requires {EXPEDITION_LAUNCH_COST} energy to launch."
                choices.append(
                    ExpeditionChoiceView(
                        destination_floor_id=floor_id,
                        destination_floor_label=self._floor_label(floor_id),
                        category=category,
                        category_label=self._category_label(category),
                        enabled=reason is None,
                        disabled_reason=reason,
                    )
                )
        return tuple(choices)

    def _expedition_reports(self, game_state):
        members = {
            _member_drifter_spec(member).drifter_id: member
            for member in game_state.recruited_members
        }
        reports = []
        for report in game_state.expedition_state.reports:
            if report["category"] == "training":
                summary = "Training XP: " + ", ".join(
                    f"{members[drifter_id].character.profile.short_name} +{amount}"
                    for drifter_id, amount in report["experience_awards"].items()
                )
            elif report["reward_item_id"] is not None:
                if report["category"] == "recovery":
                    from app.content.hub_economy import get_supply_item

                    display_name = get_supply_item(
                        report["reward_item_id"]
                    ).display_name
                else:
                    display_name = get_material_spec(
                        report["reward_item_id"]
                    ).display_name
                summary = (
                    f"{report['reward_quantity']} "
                    f"{display_name}"
                )
            elif report["category"] == "equipment":
                from app.content.equipment_spec import get_equipment_template

                instance = report["frozen_outcome"]["equipment_instance"]
                summary = "Unique " + get_equipment_template(
                    instance["definition_id"]
                ).name
            elif report["category"] == "scouting":
                summary = "Confirms the three Drowned Reliquary and Ashen Vault facts"
            else:
                summary = "Records the optional Reliquary Echo event"
            reports.append(
                ExpeditionReportView(
                    report_id=report["report_id"],
                    destination_floor_label=self._floor_label(
                        report["destination_floor_id"]
                    ),
                    category_label=self._category_label(report["category"]),
                    reward_summary=summary,
                    claimed=report["claimed"],
                )
            )
        return tuple(reports)

    def _expedition_confirmation(
        self,
        game_state,
        outing_floor_id,
        pending,
        now,
    ):
        if pending is None or outing_floor_id is None:
            return None
        active_ids = tuple(game_state.party_state.active_drifter_ids)
        roster_ids = tuple(
            _member_drifter_spec(member).drifter_id
            for member in game_state.recruited_members
        )
        expedition_ids = tuple(
            drifter_id for drifter_id in roster_ids if drifter_id not in active_ids
        )
        names = tuple(
            game_state.member_for_drifter_id(drifter_id).character.full_display_name
            for drifter_id in expedition_ids
        )
        return ExpeditionConfirmationView(
            destination_floor_label=self._floor_label(
                pending["destination_floor_id"]
            ),
            outing_floor_label=self._floor_label(outing_floor_id),
            category_label=self._category_label(pending["category"]),
            expedition_member_names=names,
            energy_cost=EXPEDITION_LAUNCH_COST,
            current_energy=game_state.expedition_state.preview_energy(now),
        )
