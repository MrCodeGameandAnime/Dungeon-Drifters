"""On-demand typed combat projections and ordered result batches."""

from enum import StrEnum

from app.commands.battle_intent import _ImmutableValue
from app.iteration import first_or_none


class CombatResourceType(StrEnum):
    HEALTH = "health"
    MANA = "mana"
    SUPER = "super"


class CombatEffectType(StrEnum):
    DEFENDING = "defending"
    BRACE_PROTECTION = "brace_protection"
    BRACE_FOLLOW_UP = "brace_follow_up"
    ARCANE_OVERCHARGE = "arcane_overcharge"
    ARCANE_INSTABILITY = "arcane_instability"
    GRAVEMANTLE_BREAK = "gravemantle_break"
    HEAL_COOLDOWN = "heal_cooldown"


class CombatResourceChange(_ImmutableValue):
    _field_names = ("combatant_instance_id", "resource_type", "amount")

    def __init__(self, combatant_instance_id, resource_type, amount):
        self._initialize((combatant_instance_id, resource_type, amount))

    def __post_init__(self):
        _nonempty("combatant_instance_id", self.combatant_instance_id)
        object.__setattr__(self, "resource_type", CombatResourceType(self.resource_type))
        if isinstance(self.amount, bool) or not isinstance(self.amount, int):
            raise TypeError("resource change amount must be an integer")
        if self.amount == 0:
            raise ValueError("resource change amount must not be zero")


class CombatEffectProjection(_ImmutableValue):
    _field_names = ("kind", "value")

    def __init__(self, kind, value=0):
        self._initialize((kind, value))

    def __post_init__(self):
        object.__setattr__(self, "kind", CombatEffectType(self.kind))
        _nonnegative_integer("value", self.value)


class CombatantStateProjection(_ImmutableValue):
    _field_names = (
        "instance_id",
        "side",
        "health_current",
        "health_maximum",
        "mana_current",
        "mana_maximum",
        "super_current",
        "super_maximum",
        "statuses",
        "effects",
    )

    def __init__(
        self,
        instance_id,
        side,
        health_current,
        health_maximum,
        mana_current,
        mana_maximum,
        super_current,
        super_maximum,
        statuses,
        effects,
    ):
        self._initialize(
            (
                instance_id,
                side,
                health_current,
                health_maximum,
                mana_current,
                mana_maximum,
                super_current,
                super_maximum,
                statuses,
                effects,
            )
        )

    def __post_init__(self):
        _nonempty("instance_id", self.instance_id)
        if self.side not in {"drifter", "enemy"}:
            raise ValueError("side must be drifter or enemy")
        for resource in ("health", "mana", "super"):
            current = getattr(self, resource + "_current")
            maximum = getattr(self, resource + "_maximum")
            _nonnegative_integer(resource + "_current", current)
            _nonnegative_integer(resource + "_maximum", maximum)
            if current > maximum:
                raise ValueError(resource + " current cannot exceed maximum")
        from app.combat.status_state import StatusKind

        if not isinstance(self.statuses, tuple) or any(
            not isinstance(item, StatusKind) for item in self.statuses
        ):
            raise TypeError("statuses must be a tuple of status kinds")
        if not isinstance(self.effects, tuple) or not all(
            isinstance(item, CombatEffectProjection) for item in self.effects
        ):
            raise TypeError("effects must be a tuple of CombatEffectProjection values")


class BattleInitiativeProjection(_ImmutableValue):
    _field_names = (
        "battle_id",
        "action_revision",
        "current_actor_instance_id",
        "order_instance_ids",
    )

    def __init__(
        self,
        battle_id,
        action_revision,
        current_actor_instance_id,
        order_instance_ids,
    ):
        self._initialize(
            (
                battle_id,
                action_revision,
                current_actor_instance_id,
                order_instance_ids,
            )
        )

    def __post_init__(self):
        _nonempty("battle_id", self.battle_id)
        _nonnegative_integer("action_revision", self.action_revision)
        if self.current_actor_instance_id is not None:
            _nonempty("current_actor_instance_id", self.current_actor_instance_id)
        _instance_id_tuple("order_instance_ids", self.order_instance_ids)
        if self.current_actor_instance_id is not None and (
            not self.order_instance_ids
            or self.order_instance_ids[0] != self.current_actor_instance_id
        ):
            raise ValueError("current actor must lead the authoritative initiative order")
        if len(set(self.order_instance_ids)) != len(self.order_instance_ids):
            raise ValueError("initiative actor identities must be unique")


class BattleResultEvent(_ImmutableValue):
    _field_names = (
        "event_id",
        "sequence",
        "event_type",
        "actor_instance_id",
        "target_instance_id",
        "action_key",
        "accepted",
        "hit",
        "critical",
        "damage",
        "healing",
        "resource_spent",
        "resource_changes",
        "statuses_applied",
        "outcomes",
        "initiative_order",
        "action_name",
        "action_content_id",
        "action_resource_type",
    )

    def __init__(
        self,
        event_id,
        sequence,
        event_type,
        actor_instance_id=None,
        target_instance_id=None,
        action_key=None,
        accepted=None,
        hit=None,
        critical=False,
        damage=0,
        healing=0,
        resource_spent=0,
        resource_changes=(),
        statuses_applied=(),
        outcomes=(),
        initiative_order=(),
        action_name=None,
        action_content_id=None,
        action_resource_type=None,
    ):
        if action_name is not None and action_name != action_key:
            _nonempty("action_name", action_name)
            object.__setattr__(self, "_resolved_action_name", action_name)
        object.__setattr__(self, "action_content_id", action_content_id)
        object.__setattr__(self, "action_resource_type", action_resource_type)
        self._initialize(
            (
                event_id,
                sequence,
                event_type,
                actor_instance_id,
                target_instance_id,
                action_key,
                accepted,
                hit,
                critical,
                damage,
                healing,
                resource_spent,
                resource_changes,
                statuses_applied,
                outcomes,
                initiative_order,
            )
        )

    @property
    def action_name(self):
        return getattr(self, "_resolved_action_name", self.action_key)

    def __post_init__(self):
        from app.combat.result import CombatOutcome

        _nonempty("event_id", self.event_id)
        _positive_integer("sequence", self.sequence)
        _nonempty("event_type", self.event_type)
        for name in (
            "actor_instance_id",
            "target_instance_id",
            "action_key",
            "action_name",
            "action_content_id",
            "action_resource_type",
        ):
            value = getattr(self, name)
            if value is not None:
                _nonempty(name, value)
        for name in ("accepted", "hit", "critical"):
            value = getattr(self, name)
            if value is not None or name == "critical":
                _boolean(name, value)
        for name in ("damage", "healing", "resource_spent"):
            _nonnegative_integer(name, getattr(self, name))
        if not isinstance(self.resource_changes, tuple) or not all(
            isinstance(item, CombatResourceChange) for item in self.resource_changes
        ):
            raise TypeError("resource_changes must be a tuple of CombatResourceChange values")
        if not isinstance(self.statuses_applied, tuple) or any(
            not isinstance(item, str) for item in self.statuses_applied
        ):
            raise TypeError("statuses_applied must be a tuple of strings")
        if not isinstance(self.outcomes, tuple) or not all(
            isinstance(item, CombatOutcome) for item in self.outcomes
        ):
            raise TypeError("outcomes must be a tuple of CombatOutcome values")
        if not isinstance(self.initiative_order, tuple):
            raise TypeError("initiative_order must be a tuple")
        for instance_id in self.initiative_order:
            _nonempty("initiative instance ID", instance_id)


class BattleResultBatch(_ImmutableValue):
    _field_names = ("battle_id", "batch_id", "action_revision", "events")

    def __init__(self, battle_id, batch_id, action_revision, events):
        self._initialize((battle_id, batch_id, action_revision, events))

    def __post_init__(self):
        _nonempty("battle_id", self.battle_id)
        _nonempty("batch_id", self.batch_id)
        _nonnegative_integer("action_revision", self.action_revision)
        if not isinstance(self.events, tuple) or not all(
            isinstance(item, BattleResultEvent) for item in self.events
        ):
            raise TypeError("events must be a tuple of BattleResultEvent values")
        if tuple(event.sequence for event in self.events) != tuple(
            range(1, len(self.events) + 1)
        ):
            raise ValueError("result event sequence must be contiguous")
        if len({event.event_id for event in self.events}) != len(self.events):
            raise ValueError("result event IDs must be unique within a batch")


def record_result_event(
    battle,
    event_type,
    *,
    actor=None,
    target=None,
    action_key=None,
    action_name=None,
    accepted=None,
    hit=None,
    critical=False,
    damage=0,
    healing=0,
    resource_spent=0,
    super_gained=0,
    statuses_applied=(),
    outcomes=(),
    initiative_order=(),
    mana_restoration=False,
):
    from app.combat.result import CombatOutcomeTarget, CombatOutcomeType

    state = battle._result_capture_state
    if state is None:
        return
    if not state[0]:
        battle._begin_result_batch()
    event_type_value = getattr(event_type, "value", event_type)
    resource_changes = []
    if damage:
        resource_changes.append(
            (target if target is not None else actor, "health", -damage)
        )
    if healing:
        recipient = target if target is not None else actor
        resource_changes.append(
            (recipient, "mana" if mana_restoration else "health", healing)
        )
    if resource_spent and actor is not None:
        from app.combat.move import ResourceType

        move = first_or_none(
            current for current in actor.combat_moves if current.name == action_key
        )
        if move is not None and move.resource_type in {
            ResourceType.MANA,
            ResourceType.SUPER,
        }:
            resource_changes.append((actor, move.resource_type.value, -resource_spent))
    if super_gained and actor is not None:
        resource_changes.append((actor, "super", super_gained))
    for outcome in outcomes:
        if not outcome.amount:
            continue
        affected = actor if outcome.target is CombatOutcomeTarget.ACTOR else target
        if affected is not None and outcome.outcome_type in {
            CombatOutcomeType.BACKLASH_DAMAGE,
            CombatOutcomeType.BURN_TICK,
            CombatOutcomeType.POISON_TICK,
            CombatOutcomeType.FROSTBITE_TICK,
        }:
            resource_changes.append((affected, "health", -outcome.amount))

    state = battle._result_capture_state
    recorded = (
        event_type_value,
        actor,
        target,
        action_key,
        accepted,
        hit,
        critical,
        damage,
        healing,
        resource_spent,
        tuple(resource_changes),
        tuple(statuses_applied),
        tuple(outcomes),
        tuple(initiative_order),
    )
    if action_name is not None and action_name != action_key:
        recorded += (action_name,)
    state[2].append(recorded)
    state[3] = None


def build_result_batch(battle):
    from app.combat.battle_operations import (
        battle_id_for,
        combatant_instance_id,
    )
    from app.combat.battle_content_identity import authored_move_content_id_for

    battle_id = battle_id_for(battle)
    state = battle._result_capture_state
    batch_id = "%s:result:%s" % (battle_id, state[0])
    events = []
    for sequence, recorded in enumerate(state[2], start=1):
        actor = recorded[1]
        target = recorded[2]
        move = first_or_none(
            (move for move in actor.combat_moves if move.name == recorded[3]),
        ) if actor is not None and recorded[3] is not None else None
        actor_id = combatant_instance_id(battle, actor) if actor is not None else None
        target_id = combatant_instance_id(battle, target) if target is not None else None
        resource_changes = tuple(
            CombatResourceChange(
                combatant_instance_id(battle, change[0]),
                change[1],
                change[2],
            )
            for change in recorded[10]
        )
        initiative_order = tuple(
            combatant_instance_id(battle, member) for member in recorded[13]
        )
        events.append(
            BattleResultEvent(
                "%s:%s" % (batch_id, sequence),
                sequence,
                recorded[0],
                actor_id,
                target_id,
                *recorded[3:10],
                resource_changes=resource_changes,
                statuses_applied=recorded[11],
                outcomes=recorded[12],
                initiative_order=initiative_order,
                action_name=(recorded[14] if len(recorded) > 14 else None),
                action_content_id=(
                    authored_move_content_id_for(actor, recorded[3])
                    if actor is not None and recorded[3] is not None
                    else None
                ),
                action_resource_type=move.resource_type.value if move is not None else None,
            )
        )
    return BattleResultBatch(
        battle_id=battle_id,
        batch_id=batch_id,
        action_revision=state[1],
        events=tuple(events),
    )


def battle_initiative_projection(battle):
    from app.combat.battle_operations import battle_id_for, combatant_instance_id

    if not battle._started or battle.is_complete:
        order = ()
    elif battle._party_mode:
        order = tuple(
            actor
            for actor in battle._party_turn_sequence.actors
            if actor.is_alive()
        )
    elif battle._player_side_turn:
        order = tuple(
            actor
            for actor in (battle.player_state,) + battle.enemies
            if actor.is_alive()
        )
    else:
        order = tuple(
            actor
            for actor in battle.enemies + (battle.player_state,)
            if actor.is_alive()
        )
    order_ids = tuple(combatant_instance_id(battle, actor) for actor in order)
    return BattleInitiativeProjection(
        battle_id=battle_id_for(battle),
        action_revision=battle._action_revision,
        current_actor_instance_id=(order_ids[0] if order_ids else None),
        order_instance_ids=order_ids,
    )


def combatant_state_projections(battle):
    from app.combat.battle_operations import combatant_instance_id
    from app.combat.status_state import StatusKind

    projections = []
    for side, members in (("drifter", battle.party_states), ("enemy", battle.enemies)):
        for member in members:
            effects = _combat_effect_projections(battle, member)
            statuses = tuple(
                StatusKind(kind)
                for kind in battle.combat_state.active_status_kinds(member)
            )
            projections.append(
                CombatantStateProjection(
                    instance_id=combatant_instance_id(battle, member),
                    side=side,
                    health_current=member.health.current,
                    health_maximum=member.health.maximum,
                    mana_current=member.mana_resource.current,
                    mana_maximum=member.mana_resource.maximum,
                    super_current=member.super_resource.current,
                    super_maximum=member.super_resource.maximum,
                    statuses=statuses,
                    effects=effects,
                )
            )
    return tuple(projections)


def _combat_effect_projections(battle, combatant):
    from app.combat.brace import BRACE_RULES
    from app.combat.move import DamageType

    state = battle.combat_state
    effects = []
    if state.is_defending(combatant):
        effects.append(CombatEffectProjection(CombatEffectType.DEFENDING))
    brace_protection = state.brace_incoming_reduction_percent(
        combatant,
        DamageType.PHYSICAL,
    )
    if brace_protection:
        effects.append(
            CombatEffectProjection(
                CombatEffectType.BRACE_PROTECTION,
                brace_protection,
            )
        )
    brace_follow_up = state.brace_follow_up_damage_bonus_percent(
        combatant,
        BRACE_RULES.follow_up_mechanic,
    )
    if brace_follow_up:
        effects.append(
            CombatEffectProjection(CombatEffectType.BRACE_FOLLOW_UP, brace_follow_up)
        )
    if state.arcane_overcharge_active(combatant):
        effects.append(
            CombatEffectProjection(
                CombatEffectType.ARCANE_OVERCHARGE,
                state.arcane_overcharge_bonus_percent(combatant),
            )
        )
    if state.arcane_instability_active(combatant):
        effects.append(
            CombatEffectProjection(
                CombatEffectType.ARCANE_INSTABILITY,
                state.arcane_instability_physical_vulnerability_percent(combatant),
            )
        )
    if state.gravemantle_break_active(combatant):
        effects.append(CombatEffectProjection(CombatEffectType.GRAVEMANTLE_BREAK))
    cooldown = state.heal_cooldown_remaining(combatant)
    if cooldown:
        effects.append(CombatEffectProjection(CombatEffectType.HEAL_COOLDOWN, cooldown))
    return tuple(effects)


def _nonempty(name, value):
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value.strip():
        raise ValueError(f"{name} must not be empty")


def _boolean(name, value):
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a boolean")


def _nonnegative_integer(name, value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value < 0:
        raise ValueError(f"{name} must not be negative")


def _positive_integer(name, value):
    _nonnegative_integer(name, value)
    if value < 1:
        raise ValueError(f"{name} must be positive")


def _instance_id_tuple(name, values):
    if not isinstance(values, tuple):
        raise TypeError(f"{name} must be a tuple")
    for value in values:
        _nonempty(name, value)
