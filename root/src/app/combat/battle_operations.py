"""Transient, renderer-neutral combat operation results."""

from app.commands.battle_intent import (
    BattleIntent,
    BattleIntentAction,
    _ImmutableValue,
)
from app.iteration import first_or_none


class CombatantInstance(_ImmutableValue):
    _field_names = (
        "instance_id",
        "side",
        "ordinal",
        "alive",
        "active",
        "content_id",
    )

    def __init__(self, instance_id, side, ordinal, alive, active=False, content_id=None):
        self._initialize((instance_id, side, ordinal, alive, active, content_id))

    def __post_init__(self):
        _nonempty("instance_id", self.instance_id)
        if self.side not in {"drifter", "enemy"}:
            raise ValueError("side must be drifter or enemy")
        _positive_integer("ordinal", self.ordinal)
        _boolean("alive", self.alive)
        _boolean("active", self.active)
        if self.content_id is not None:
            _nonempty("content_id", self.content_id)


class BattleIntentOffer(_ImmutableValue):
    _field_names = (
        "intent",
        "enabled",
        "disabled_reason",
        "move_content_id",
        "resource_type",
    )

    def __init__(
        self,
        intent,
        enabled,
        disabled_reason=None,
        move_content_id=None,
        resource_type=None,
    ):
        self._initialize(
            (intent, enabled, disabled_reason, move_content_id, resource_type)
        )

    def __post_init__(self):
        if not isinstance(self.intent, BattleIntent):
            raise TypeError("intent must be BattleIntent")
        _boolean("enabled", self.enabled)
        if self.disabled_reason is not None:
            _nonempty("disabled_reason", self.disabled_reason)
        if self.enabled and self.disabled_reason is not None:
            raise ValueError("enabled offers cannot have a disabled reason")
        if not self.enabled and self.disabled_reason is None:
            raise ValueError("disabled offers require a reason")
        if self.move_content_id is not None:
            _nonempty("move_content_id", self.move_content_id)
        if self.resource_type is not None:
            from app.combat.move import ResourceType

            if not isinstance(self.resource_type, ResourceType):
                raise TypeError("resource_type must be a ResourceType")
            if self.intent.action is not BattleIntentAction.MOVE:
                raise ValueError("only move offers can have a resource type")


class BattleEligibility(_ImmutableValue):
    _field_names = (
        "battle_id",
        "revision",
        "initialized",
        "complete",
        "action_opportunity",
        "actor_instance_id",
        "super_activation_offered",
        "momentum_position",
        "momentum_enabled",
        "combatants",
        "offers",
        "initiative",
        "combatant_states",
        "route_id",
        "route_node_id",
        "encounter_id",
    )

    def __init__(
        self,
        battle_id,
        revision,
        initialized,
        complete,
        action_opportunity,
        actor_instance_id,
        super_activation_offered,
        momentum_position,
        momentum_enabled,
        combatants,
        offers,
        initiative,
        combatant_states,
        route_id=None,
        route_node_id=None,
        encounter_id=None,
    ):
        self._initialize(
            (
                battle_id,
                revision,
                initialized,
                complete,
                action_opportunity,
                actor_instance_id,
                super_activation_offered,
                momentum_position,
                momentum_enabled,
                combatants,
                offers,
                initiative,
                combatant_states,
                route_id,
                route_node_id,
                encounter_id,
            )
        )

    def __post_init__(self):
        from app.combat.battle_results import (
            BattleInitiativeProjection,
            CombatantStateProjection,
        )

        _nonempty("battle_id", self.battle_id)
        for name in ("route_id", "route_node_id", "encounter_id"):
            value = getattr(self, name)
            if value is not None:
                _nonempty(name, value)
        if self.route_node_id is not None and self.route_id is None:
            raise ValueError("route_node_id requires route_id")
        _nonnegative_integer("revision", self.revision)
        for name in (
            "initialized",
            "complete",
            "action_opportunity",
            "super_activation_offered",
            "momentum_enabled",
        ):
            _boolean(name, getattr(self, name))
        _nonnegative_integer("momentum_position", self.momentum_position)
        if self.momentum_position > 10:
            raise ValueError("momentum_position must not exceed 10")
        if self.actor_instance_id is not None:
            _nonempty("actor_instance_id", self.actor_instance_id)
        if not isinstance(self.combatants, tuple) or not all(
            isinstance(item, CombatantInstance) for item in self.combatants
        ):
            raise TypeError("combatants must be a tuple of CombatantInstance values")
        if not isinstance(self.offers, tuple) or not all(
            isinstance(item, BattleIntentOffer) for item in self.offers
        ):
            raise TypeError("offers must be a tuple of BattleIntentOffer values")
        if not isinstance(self.initiative, BattleInitiativeProjection):
            raise TypeError("initiative must be a BattleInitiativeProjection")
        if not isinstance(self.combatant_states, tuple) or not all(
            isinstance(item, CombatantStateProjection)
            for item in self.combatant_states
        ):
            raise TypeError(
                "combatant_states must be a tuple of CombatantStateProjection values"
            )
        if self.initiative.battle_id != self.battle_id:
            raise ValueError("initiative projection belongs to another battle")
        if tuple(item.instance_id for item in self.combatants) != tuple(
            item.instance_id for item in self.combatant_states
        ):
            raise ValueError("combatant projections must share stable instance order")
        if self.action_opportunity and (
            self.initiative.current_actor_instance_id != self.actor_instance_id
        ):
            raise ValueError("action actor must match the current initiative actor")
        if self.action_opportunity != (self.actor_instance_id is not None):
            raise ValueError("an action opportunity requires exactly one actor")
        if not self.initialized and (self.action_opportunity or self.offers):
            raise ValueError("uninitialized battles cannot offer actions")
        if self.complete and (self.action_opportunity or self.offers):
            raise ValueError("completed battles cannot offer actions")
        if self.super_activation_offered and not self.action_opportunity:
            raise ValueError("Super activation requires an action opportunity")


class BattleIntentResult(_ImmutableValue):
    _field_names = ("accepted", "rejection_reason", "result_batch")

    def __init__(self, accepted, rejection_reason=None, result_batch=None):
        self._initialize((accepted, rejection_reason, result_batch))

    def __post_init__(self):
        _boolean("accepted", self.accepted)
        if self.rejection_reason is not None:
            _nonempty("rejection_reason", self.rejection_reason)
        if self.accepted and self.rejection_reason is not None:
            raise ValueError("accepted intents cannot have a rejection reason")
        if not self.accepted and self.rejection_reason is None:
            raise ValueError("rejected intents require a reason")
        if self.result_batch is not None:
            from app.combat.battle_results import BattleResultBatch

            if not isinstance(self.result_batch, BattleResultBatch):
                raise TypeError("result_batch must be a BattleResultBatch")
        if self.result_batch is not None and not self.accepted:
            raise ValueError("rejected intents cannot include a result batch")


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


def _current_player_action_actor(battle):
    if not battle._started or battle.is_complete:
        return None
    if battle._party_mode:
        sequence = battle._party_turn_sequence
        actor = sequence.current_actor if sequence.has_turns else None
        if actor is battle.player_state and battle._is_party_member(actor):
            return actor if actor.is_alive() else None
        return None
    if battle._player_side_turn and battle.player_state.is_alive():
        return battle.player_state
    return None


def _battle_id(battle):
    return "battle-%s" % battle._battle_number


def battle_id_for(battle):
    return _battle_id(battle)


def get_battle_eligibility(
    battle,
    *,
    route_id=None,
    route_node_id=None,
    encounter_id=None,
):
    from app.combat.battle_results import (
        battle_initiative_projection,
        combatant_state_projections,
    )
    from app.combat.battle_content_identity import combatant_content_id

    actor = _current_player_action_actor(battle)
    action_opportunity = (
        actor is not None
        and battle._action_state == battle.ACTION_OPPORTUNITY_OPEN
    )
    if not action_opportunity:
        actor = None
    combatants = []
    for side, members in (("drifter", battle.party_states), ("enemy", battle.enemies)):
        for ordinal, member in enumerate(members, start=1):
            combatants.append(
                CombatantInstance(
                    instance_id=combatant_instance_id(battle, member),
                    side=side,
                    ordinal=ordinal,
                    alive=member.is_alive(),
                    active=member is actor,
                    content_id=combatant_content_id(member),
                )
            )
    super_offered = bool(actor is not None and _super_activation_offered(actor))
    initiative = battle_initiative_projection(battle)
    return BattleEligibility(
        battle_id=_battle_id(battle),
        revision=battle._action_revision,
        initialized=battle._started,
        complete=battle.is_complete,
        action_opportunity=action_opportunity,
        actor_instance_id=(
            combatant_instance_id(battle, actor) if actor is not None else None
        ),
        super_activation_offered=super_offered,
        momentum_position=battle.combat_state.momentum.position,
        momentum_enabled=battle.combat_state.momentum.enabled,
        combatants=tuple(combatants),
        offers=(action_offers(battle, actor) if actor is not None else ()),
        initiative=initiative,
        combatant_states=combatant_state_projections(battle),
        route_id=route_id,
        route_node_id=route_node_id,
        encounter_id=encounter_id,
    )


def combatant_instance_id(battle, combatant):
    battle_id = _battle_id(battle)
    for index, member in enumerate(battle.party_states, start=1):
        if member is combatant:
            return "%s:drifter:%s" % (battle_id, index)
    for index, enemy in enumerate(battle.enemies, start=1):
        if enemy is combatant:
            return "%s:enemy:%s" % (battle_id, index)
    raise ValueError("combatant does not belong to this Battle")


def combatant_for_instance_id(battle, instance_id):
    for member in battle.party_states:
        if combatant_instance_id(battle, member) == instance_id:
            return member
    for enemy in battle.enemies:
        if combatant_instance_id(battle, enemy) == instance_id:
            return enemy
    return None


def legacy_target_id(battle, instance_id):
    from app.content.drifter_identity import canonical_drifter_id

    for member in battle.party_states:
        if combatant_instance_id(battle, member) == instance_id:
            return "drifter_%s" % canonical_drifter_id(member.character.profile)
    for index, enemy in enumerate(battle.enemies, start=1):
        if combatant_instance_id(battle, enemy) == instance_id:
            return battle.enemy_target_ids[index - 1]
    return None


def action_offers(battle, actor):
    from app.combat.battle_content_identity import authored_move_content_id_for
    from app.combat.move import ResourceType, TargetType
    from app.combat.resolver import CombatResolver
    from app.player.character_run_state import InventoryActionId
    from app.player.run_items import INVENTORY_RECIPES

    offers = []
    for move in actor.combat_moves:
        if move.target is TargetType.SELF:
            targets = (actor,)
        else:
            targets = tuple(enemy for enemy in battle.enemies if enemy.is_alive())
        for target in targets:
            reason = None
            if move.resource_type is ResourceType.SUPER and not _super_activation_offered(actor):
                reason = "super_unavailable"
            else:
                reason = CombatResolver.move_rejection_reason(
                    actor,
                    target,
                    move.name,
                    combat_state=battle.combat_state,
                    character_run_state=actor.character_run_state,
                )
            offers.append(
                _offer(
                    battle,
                    BattleIntentAction.MOVE,
                    enabled_reason=reason,
                    move_key=move.name,
                    target_instance_id=combatant_instance_id(battle, target),
                    move_content_id=authored_move_content_id_for(actor, move.name),
                    resource_type=move.resource_type,
                )
            )

    offers.append(
        _offer(
            battle,
            BattleIntentAction.DEFEND,
            enabled_reason=None if actor.can_defend else "defend_not_available",
        )
    )
    if actor.health.current >= actor.health.maximum:
        heal_reason = "full_hp"
    elif battle.combat_state.heal_cooldown_remaining(actor) > 0:
        heal_reason = "heal_cooldown"
    else:
        heal_reason = None
    offers.append(
        _offer(battle, BattleIntentAction.HEAL, enabled_reason=heal_reason)
    )

    for item_id in ("healing_potion", "mana_potion"):
        for target in battle.party_states:
            reason = _potion_rejection_reason(battle, item_id, target)
            offers.append(
                _offer(
                    battle,
                    BattleIntentAction.POTION,
                    enabled_reason=reason,
                    item_id=item_id,
                    target_instance_id=combatant_instance_id(battle, target),
                )
            )

    carried = (
        battle._party_state.carried_items
        if battle._party_state is not None
        else {}
    )
    if not battle._smoke_escape_allowed:
        escape_reason = "not_implemented"
    elif not carried.get("smoke_bomb", 0):
        escape_reason = "no_carried_supply"
    else:
        escape_reason = None
    offers.append(
        _offer(battle, BattleIntentAction.ESCAPE, enabled_reason=escape_reason)
    )

    for recipe in INVENTORY_RECIPES:
        reason = _inventory_rejection_reason(recipe, actor.character_run_state)
        offers.append(
            _offer(
                battle,
                BattleIntentAction.INVENTORY,
                enabled_reason=(reason.value if reason is not None else None),
                inventory_action_id=recipe.action_id.value,
            )
        )
    return tuple(offers)


def submit_battle_intent(battle, intent, *, include_result_batch=True):
    if not isinstance(intent, BattleIntent):
        return BattleIntentResult(False, "invalid_intent")
    if not battle._started:
        return BattleIntentResult(False, "battle_not_initialized")
    if battle.is_complete:
        return BattleIntentResult(False, "battle_complete")
    if intent.battle_id != _battle_id(battle):
        return BattleIntentResult(False, "wrong_battle")
    if intent.expected_revision != battle._action_revision:
        return BattleIntentResult(False, "stale_revision")
    actor = _current_player_action_actor(battle)
    if (
        actor is None
        or battle._action_state != battle.ACTION_OPPORTUNITY_OPEN
        or intent.actor_instance_id != combatant_instance_id(battle, actor)
    ):
        return BattleIntentResult(False, "wrong_actor")
    eligibility = get_battle_eligibility(battle)
    offer = first_or_none(
        item for item in eligibility.offers if item.intent == intent
    )
    if offer is None:
        return BattleIntentResult(False, "invalid_intent")
    if not offer.enabled:
        return BattleIntentResult(False, offer.disabled_reason)
    prior_state = battle._result_capture_state
    prior_snapshot = None if prior_state is None else tuple(prior_state)
    if prior_state is None:
        battle._result_capture_state = [0, 0, [], None]
    result = execute_battle_intent(
        battle,
        actor,
        intent,
        include_result_batch=include_result_batch,
    )
    if not result.accepted:
        if prior_state is None:
            battle._result_capture_state = None
        else:
            prior_state[:] = prior_snapshot
            battle._result_capture_state = prior_state
    return result


def execute_battle_intent(
    battle,
    actor,
    intent,
    *,
    include_result_batch=True,
):
    from app.combat.battle_item_interactions import (
        consume_smoke_bomb_for_escape,
        use_battle_potion,
    )
    from app.presentation.battle_models import (
        BattleEventType,
        InteractionPhase,
    )

    result = None
    presentation_target = None
    reduce_heal_cooldown = True
    action = intent.action
    if action is BattleIntentAction.MOVE:
        move = first_or_none(
            move for move in actor.combat_moves if move.name == intent.move_key
        )
        target = combatant_for_instance_id(battle, intent.target_instance_id)
        if move is None or target is None or not target.is_alive():
            return BattleIntentResult(False, "invalid_intent")
        result = battle._resolve_player_move(move, target)
        presentation_target = target if move.target.value == "enemy" else None
    elif action is BattleIntentAction.HEAL:
        result = battle.resolver.resolve_heal(
            actor,
            combat_state=battle.combat_state,
        )
        if result.accepted:
            battle.presentation_session.begin_player_turn()
        battle._record_move_result(result, actor=actor)
        reduce_heal_cooldown = False
    elif action is BattleIntentAction.DEFEND:
        result = battle.resolver.resolve_defend(actor, battle.combat_state)
        if result.accepted:
            battle.presentation_session.begin_player_turn()
        battle._record_move_result(
            result,
            actor=actor,
            event_type=(
                BattleEventType.DEFEND
                if result.accepted
                else BattleEventType.ACTION_REJECTED
            ),
        )
    elif action is BattleIntentAction.POTION:
        target_id = legacy_target_id(battle, intent.target_instance_id)
        potion_use = use_battle_potion(
            battle._party_state,
            battle.party_states,
            item_id=intent.item_id,
            target_id=target_id,
        )
        if potion_use is None:
            return BattleIntentResult(
                False,
                _potion_rejection_reason(
                    battle,
                    intent.item_id,
                    combatant_for_instance_id(
                        battle,
                        intent.target_instance_id,
                    ),
                ) or "invalid_intent",
            )
        target, result = potion_use
        presentation_target = target
        battle.presentation_session.begin_player_turn()
        battle._record_move_result(
            result,
            actor=actor,
            target=target,
            event_type=(
                BattleEventType.HEALING
                if intent.item_id == "healing_potion"
                else BattleEventType.MANA_RESTORATION
            ),
        )
        battle._selected_healing_item_id = None
    elif action is BattleIntentAction.INVENTORY:
        result = battle.inventory_action_resolver.resolve(
            intent.inventory_action_id,
            actor.character_run_state,
        )
        if result.accepted:
            battle.presentation_session.begin_player_turn()
        battle._record_inventory_action_result(result)
        if not result.accepted:
            return BattleIntentResult(False, result.reason.value)
    elif action is BattleIntentAction.ESCAPE:
        if not consume_smoke_bomb_for_escape(
            battle._party_state,
            allowed=battle._smoke_escape_allowed,
        ):
            return BattleIntentResult(False, "no_carried_supply")
        battle._record_escape_event(actor)
        battle._winner_result = "escaped"
        battle._action_state = battle.ACTION_OPPORTUNITY_CLOSED
        battle.interaction_phase = InteractionPhase.COMPLETE
        battle._clear_inventory_navigation()
        battle._clear_move_target_navigation()
        battle.combat_state.momentum.reset()
        battle._final_view = battle._build_view()
        for hazard in battle._environmental_hazards:
            hazard.observe_player_action()
        return BattleIntentResult(
            True,
            result_batch=(battle.result_batch if include_result_batch else None),
        )
    else:
        return BattleIntentResult(False, "invalid_intent")

    if not result.accepted:
        return BattleIntentResult(False, result.reason or "invalid_intent")
    battle._complete_accepted_action(
        actor,
        battle.enemies,
        result,
        reduce_heal_cooldown=reduce_heal_cooldown,
        presentation_target=presentation_target,
    )
    battle._selected_healing_item_id = None
    battle.interaction_phase = InteractionPhase.ACTIONS
    battle._clear_inventory_navigation()
    battle._clear_move_target_navigation()
    battle._action_state = battle.ACCEPTED_ACTION_PENDING
    battle.advance()
    return BattleIntentResult(
        True,
        result_batch=(battle.result_batch if include_result_batch else None),
    )


def _offer(
    battle,
    action,
    *,
    enabled_reason,
    move_key=None,
    target_instance_id=None,
    item_id=None,
    inventory_action_id=None,
    move_content_id=None,
    resource_type=None,
):
    actor = _current_player_action_actor(battle)
    intent = BattleIntent(
        battle_id=_battle_id(battle),
        expected_revision=battle._action_revision,
        actor_instance_id=combatant_instance_id(battle, actor),
        action=action,
        move_key=move_key,
        target_instance_id=target_instance_id,
        item_id=item_id,
        inventory_action_id=inventory_action_id,
    )
    return BattleIntentOffer(
        intent=intent,
        enabled=enabled_reason is None,
        disabled_reason=enabled_reason,
        move_content_id=move_content_id,
        resource_type=resource_type,
    )


def _super_activation_offered(actor):
    from app.combat.move import ResourceType

    return any(
        move.resource_type is ResourceType.SUPER
        and actor.super_resource.can_afford(move.resource_cost)
        for move in actor.combat_moves
    )


def _potion_rejection_reason(battle, item_id, target):
    party = battle._party_state
    if party is None or target is None:
        return "party_unavailable"
    try:
        from app.content.hub_economy import get_supply_item
        from app.game.party_state import DungeonPhase
        from app.player.player_state import PlayerState

        if item_id not in ("healing_potion", "mana_potion"):
            return "unsupported_item"
        if party._phase not in {
            DungeonPhase.HUB,
            DungeonPhase.PARTY_READY,
            DungeonPhase.OUTING,
        }:
            return "wrong_phase"
        deployed = battle.party_states
        special_party = (
            party._is_floor_two_helper_party(deployed)
            or party._is_floor_three_boss_party(deployed)
            or party._is_floor_five_reunion_boss_party(deployed)
        )
        if not special_party:
            party._validate_party_members(deployed)
        if not isinstance(target, PlayerState) or not any(
            target is member for member in deployed
        ):
            return "target_unavailable"
        item = get_supply_item(item_id)
        if item is None:
            return "item_unavailable"
        if item_id == "healing_potion":
            resource = target.health
            effect_percent = item.healing_percent
        else:
            resource = target.mana_resource
            effect_percent = item.mana_restore_percent
        if (
            effect_percent <= 0
            or not target.health.is_alive()
            or resource.current >= resource.maximum
        ):
            return "target_unavailable"
        if party._carried_items.get(item.item_id, 0) < 1:
            return "no_carried_supply"
        if resource.maximum * effect_percent // 100 <= 0:
            return "zero_effect"
        return None
    except (TypeError, ValueError):
        return "party_unavailable"


def _inventory_rejection_reason(recipe, character_run_state):
    from app.player.inventory_action import InventoryActionRejectionReason

    if not character_run_state.supports_payload("infused_barb"):
        return InventoryActionRejectionReason.ACTION_UNAVAILABLE
    if character_run_state.prepared_infusion() is not None:
        return InventoryActionRejectionReason.ALREADY_PREPARED
    requirements = {item_id: 1 for item_id in recipe.ingredient_ids}
    if not character_run_state.has_items(requirements):
        return InventoryActionRejectionReason.MISSING_INGREDIENTS
    return None
