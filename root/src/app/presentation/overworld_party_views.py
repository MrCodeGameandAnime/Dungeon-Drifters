"""Renderer-neutral partychoice view projections."""

from app.content.catalog import get_drifter_spec
from app.content.region_progression_spec import M8_KNOWLEDGE_FACT_LABELS
from app.game.recruitment import available_recruitment_event
from app.presentation.overworld_models import CompanionChoiceView, DiscoveryDrifterChoiceView, KnowledgeFactView, OverworldAvailabilityReason, PartyPairChoiceView, TemporaryBossHelperChoiceView

from app.presentation.overworld_view_support import (
    _member_drifter_spec,
)


class PartyChoiceBuilder:
    @staticmethod
    def _knowledge_fact_views(game_state):
        values = []
        for fact_id, label in M8_KNOWLEDGE_FACT_LABELS:
            status = game_state.story_state.knowledge_status(fact_id)
            if status.value != "unknown":
                values.append(
                    KnowledgeFactView(
                        fact_id=fact_id,
                        label=label,
                        status=status.value,
                    )
                )
        return tuple(values)

    @staticmethod
    def _companion_choices(game_state):
        event = available_recruitment_event(game_state)
        if event is None:
            raise ValueError("no recruitment event is currently available")
        recruited_ids = {
            member.character.profile.drifter_id
            for member in game_state.recruited_members
        }
        shared_gold = game_state.party_state.shared_gold
        return tuple(
            CompanionChoiceView(
                event_id=event.event_id,
                drifter_id=spec.drifter_id,
                display_name=spec.display_name,
                archetype_label=spec.archetype_name,
                summary=spec.selection_summary,
                cost=event.cost,
                enabled=shared_gold >= event.cost,
                disabled_reason=(
                    None
                    if shared_gold >= event.cost
                    else OverworldAvailabilityReason.INSUFFICIENT_SHARED_GOLD
                ),
            )
            for spec in (
                get_drifter_spec(drifter_id)
                for drifter_id in event.candidate_drifter_ids
                if drifter_id not in recruited_ids
            )
        )

    @staticmethod
    def _active_party_choices(game_state):
        members = game_state.recruited_members
        active_ids = game_state.party_state.active_drifter_ids
        choices = []
        for first in members:
            first_id = _member_drifter_spec(first).drifter_id
            for second in members:
                second_id = _member_drifter_spec(second).drifter_id
                if first_id == second_id:
                    continue
                choices.append(
                    PartyPairChoiceView(
                        drifter_ids=(first_id, second_id),
                        display_names=(
                            first.character.full_display_name,
                            second.character.full_display_name,
                        ),
                        selected=(first_id, second_id) == active_ids,
                    )
                )
        return tuple(choices)

    @staticmethod
    def _temporary_helper_choices(game_state):
        from app.game.floor_two_boss_helper import available_floor_two_boss_helper_ids

        helper_ids = available_floor_two_boss_helper_ids(
            game_state.party_state.active_drifter_ids
        )
        if not helper_ids:
            return ()
        level = min(
            member.level_state.current
            for member in game_state.active_party_members
        )
        return tuple(
            TemporaryBossHelperChoiceView(
                drifter_id=spec.drifter_id,
                display_name=spec.display_name,
                archetype_label=spec.archetype_name,
                level=level,
            )
            for spec in (get_drifter_spec(helper_id) for helper_id in helper_ids)
        )

    @staticmethod
    def _discovery_choices(game_state):
        return tuple(
            DiscoveryDrifterChoiceView(
                drifter_id=member.character.profile.drifter_id,
                display_name=member.character.full_display_name,
            )
            for member in game_state.active_party_members
        )
