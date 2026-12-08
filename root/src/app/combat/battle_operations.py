"""Transient, renderer-neutral combat operation results."""

from app.commands.battle_intent import (
    BattleIntent,
    BattleIntentAction,
    _ImmutableValue,
)
from app.iteration import first_or_none


class CombatantInstance(_ImmutableValue):
    _field_names = ("instance_id", "side", "ordinal", "alive", "active")

    def __init__(self, instance_id, side, ordinal, alive, active=False):
        self._initialize((instance_id, side, ordinal, alive, active))

    def __post_init__(self):
        _nonempty("instance_id", self.instance_id)
        if self.side not in {"drifter", "enemy"}:
            raise ValueError("side must be drifter or enemy")
        _positive_integer("ordinal", self.ordinal)
        _boolean("alive", self.alive)
        _boolean("active", self.active)


class BattleIntentOffer(_ImmutableValue):
    _field_names = ("intent", "enabled", "disabled_reason")

    def __init__(self, intent, enabled, disabled_reason=None):
        self._initialize((intent, enabled, disabled_reason))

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


class BattleEligibility(_ImmutableValue):
    _field_names = (
        "battle_id",
        "revision",
        "initialized",
        "complete",
        "action_opportunity",
        "actor_instance_id",
        "super_activation_offered",
        "combatants",
        "offers",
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
        combatants,
        offers,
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
                combatants,
                offers,
            )
        )

    def __post_init__(self):
        _nonempty("battle_id", self.battle_id)
        _nonnegative_integer("revision", self.revision)
        for name in (
            "initialized",
            "complete",
            "action_opportunity",
            "super_activation_offered",
        ):
            _boolean(name, getattr(self, name))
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
        if self.action_opportunity != (self.actor_instance_id is not None):
            raise ValueError("an action opportunity requires exactly one actor")
        if not self.initialized and (self.action_opportunity or self.offers):
            raise ValueError("uninitialized battles cannot offer actions")
        if self.complete and (self.action_opportunity or self.offers):
            raise ValueError("completed battles cannot offer actions")
        if self.super_activation_offered and not self.action_opportunity:
            raise ValueError("Super activation requires an action opportunity")


class BattleIntentResult(_ImmutableValue):
    _field_names = ("accepted", "rejection_reason")

    def __init__(self, accepted, rejection_reason=None):
        self._initialize((accepted, rejection_reason))

    def __post_init__(self):
        _boolean("accepted", self.accepted)
        if self.rejection_reason is not None:
            _nonempty("rejection_reason", self.rejection_reason)
        if self.accepted and self.rejection_reason is not None:
            raise ValueError("accepted intents cannot have a rejection reason")
        if not self.accepted and self.rejection_reason is None:
            raise ValueError("rejected intents require a reason")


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


def get_battle_eligibility(battle):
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
                )
            )
    super_offered = bool(actor is not None and _super_activation_offered(actor))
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
        combatants=tuple(combatants),
        offers=(action_offers(battle, actor) if actor is not None else ()),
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
    from app.combat.move import ResourceType, TargetType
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
                reason = _move_rejection_reason(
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


def _move_rejection_reason(
    actor,
    target,
    move_name,
    *,
    combat_state=None,
    character_run_state=None,
):
    from app.combat.resolver import (
        _can_afford,
        _capture_passive_context,
        _effective_resource_cost,
        _is_valid_combatant,
        _is_valid_optional_combat_state,
        _is_valid_target_type,
        _resolve_owned_move,
        authored_move_rejection_reason,
    )
    from app.combat.combat_state import CombatState
    from app.combat.move import MoveKind
    from app.player.character_run_state import (
        CharacterRunState,
        PreparedPayloadId,
    )
    from app.combat.resolver import INFUSED_BARB_MECHANIC

    if not _is_valid_combatant(actor):
        return "invalid_actor"
    if not actor.is_alive():
        return "actor_defeated"
    if not _is_valid_combatant(target):
        return "invalid_target"
    if not target.is_alive():
        return "target_defeated"
    if not _is_valid_optional_combat_state(combat_state):
        return "invalid_combat_state"

    move, reason = _resolve_owned_move(actor, move_name)
    if reason is not None:
        return reason
    authored_rejection = authored_move_rejection_reason(move)
    if authored_rejection is not None:
        return authored_rejection
    if move.is_spell and not isinstance(combat_state, CombatState):
        return "invalid_combat_state"
    if not _is_valid_target_type(actor, target, move):
        return "invalid_target_type"
    if move.kind == MoveKind.UTILITY and not isinstance(combat_state, CombatState):
        return "invalid_combat_state"
    if (
        move.mechanic == INFUSED_BARB_MECHANIC
        and not isinstance(combat_state, CombatState)
    ):
        return "invalid_combat_state"

    actor_effect_context = _capture_passive_context(
        actor,
        target,
        move,
        combat_state,
    )
    resource_cost = _effective_resource_cost(
        actor,
        target,
        move,
        combat_state,
        actor_effect_context,
    )
    affordable, insufficient_reason = _can_afford(actor, move, resource_cost)
    if not affordable:
        return insufficient_reason
    if move.mechanic == INFUSED_BARB_MECHANIC:
        if not isinstance(character_run_state, CharacterRunState):
            return "invalid_character_run_state"
        if (
            not character_run_state.supports_payload(PreparedPayloadId.INFUSED_BARB)
            or character_run_state.prepared_infusion() is None
        ):
            return "infused_barb_unprepared"
    return None


def submit_battle_intent(battle, intent):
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
    return execute_battle_intent(battle, actor, intent)


def execute_battle_intent(battle, actor, intent):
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
        battle.presentation_session.record(
            _escape_log_entry(battle, actor, BattleEventType)
        )
        battle._winner_result = "escaped"
        battle._action_state = battle.ACTION_OPPORTUNITY_CLOSED
        battle.interaction_phase = InteractionPhase.COMPLETE
        battle._clear_inventory_navigation()
        battle._clear_move_target_navigation()
        battle.combat_state.momentum.reset()
        battle._final_view = battle._build_view()
        for hazard in battle._environmental_hazards:
            hazard.observe_player_action()
        return BattleIntentResult(True)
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
    return BattleIntentResult(True)


def _offer(
    battle,
    action,
    *,
    enabled_reason,
    move_key=None,
    target_instance_id=None,
    item_id=None,
    inventory_action_id=None,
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


def _escape_log_entry(battle, actor, event_types):
    from app.presentation.battle_models import BattleLogEntry

    return BattleLogEntry(
        event_type=event_types.ESCAPE,
        actor_name=actor.display_name,
        action_name="Smoke Bomb",
        accepted=True,
    )
