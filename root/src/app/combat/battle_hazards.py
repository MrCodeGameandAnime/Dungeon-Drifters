"""Small execution boundary for encounter-specific environmental hazards."""

from app.presentation.battle_models import BattleEventType, BattleLogEntry


class CaveInHazard:
    def __init__(self, power):
        if isinstance(power, bool) or not isinstance(power, int):
            raise TypeError("cave_in_power must be a positive integer or None")
        if power < 1:
            raise ValueError("cave_in_power must be positive")
        self._power = power
        self._response_seen = False
        self._resolved = False

    def announce(self, presentation_session, record_event=None):
        entry = BattleLogEntry(
            event_type=BattleEventType.HAZARD_WARNING,
            action_name="Cave-in",
            reason="The ceiling groans. A cave-in is imminent.",
        )
        if record_event is not None:
            record_event(entry)
        else:
            presentation_session.record(entry)

    def observe_player_action(self):
        self._response_seen = True

    def resolve_before_enemy_action(
        self,
        *,
        party_members,
        rng,
        resolver,
        combat_state,
        presentation_session,
        display_name_for,
        record_event=None,
    ):
        if self._resolved or not self._response_seen:
            return False
        living_party = tuple(member for member in party_members if member.is_alive())
        if not living_party:
            return False

        target = rng.choice(living_party)
        result = resolver.resolve_environmental_physical_damage(
            target,
            self._power,
            combat_state=combat_state,
        )
        if not result.accepted:
            raise RuntimeError("the authored cave-in damage was rejected")
        self._resolved = True
        entry = BattleLogEntry(
            event_type=BattleEventType.HAZARD_DAMAGE,
            target_name=display_name_for(target),
            action_name="Falling stone",
            accepted=True,
            hit=True,
            amount=result.damage,
        )
        if record_event is not None:
            record_event(entry, target=target, damage=result.damage)
        else:
            presentation_session.record(entry)
        outcomes = combat_state.clear_defeated_combatant(target)
        if outcomes:
            entry = BattleLogEntry(
                event_type=BattleEventType.STATUS,
                actor_name="The cave-in",
                target_name=display_name_for(target),
                outcomes=outcomes,
            )
            if record_event is not None:
                record_event(entry, target=target, outcomes=outcomes)
            else:
                presentation_session.record(entry)
        return True
