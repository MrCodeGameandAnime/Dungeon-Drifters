import app.randomness as random
from collections.abc import Sequence

from app.combat.battle_interaction import (
    back_navigation_transition,
    input_rejection_reason,
)
from app.combat.battle_turn_sequence import BattleTurnSequence
from app.combat.combat_state import CombatState
from app.combat.combatant import is_enemy_combatant
from app.combat.battle_targeting import (
    enemy_for_target_id,
    enemy_target_for_move,
    living_enemies,
    player_target_for_move,
)
from app.combat.move import ResourceType, TargetType
from app.combat.resolver import CombatResolver
from app.iteration import first_or_none
from app.commands.battle import (
    ActionIntent,
    BattleInput,
    ChooseAction,
    ChooseHealingTarget,
    ChooseInventoryCommand,
    ChooseInventoryCompanion,
    ChooseInventoryItem,
    ChooseMove,
    ChooseTarget,
    ConfirmInventoryUse,
    GoBack,
)
from app.presentation.battle_models import (
    BattleEventType,
    BattleLogEntry,
    BattleView,
    InputRejectionReason,
    InteractionPhase,
)
from app.presentation.battle_presenter import BattlePresenter
from app.presentation.battle_session import BattlePresentationSession
from app.player.inventory_action import InventoryActionResolver
from app.player.player_state import PlayerState
from app.player.run_items import InventoryCommand
_MISSING_UI = object()


def select_enemy_move(enemy, rng=random):
    """Choose uniformly from the enemy's currently affordable moves."""
    eligible_moves = tuple(
        move
        for move in enemy.combat_moves
        if move.resource_type is ResourceType.NONE
        or (
            move.resource_type is ResourceType.MANA
            and enemy.mana_resource.can_afford(move.resource_cost)
        )
    )
    if not eligible_moves:
        raise ValueError("enemy has no legal affordable moves")
    return rng.choice(eligible_moves)


class Battle:
    _identity_sequence = 0
    ACTION_OPPORTUNITY_CLOSED = 0
    ACTION_OPPORTUNITY_OPEN = 1
    ACCEPTED_ACTION_PENDING = 2

    def __init__(
        self,
        player_state,
        enemies,
        ui=_MISSING_UI,
        resolver=None,
        rng=random,
        encounter_label=None,
        presenter=None,
        presentation_session=None,
        inventory_action_resolver=None,
        party=(),
        party_state=None,
        smoke_escape_allowed=False,
        cave_in_power=None,
        defer_start=False,
        environmental_hazards=(),
        enemy_damage_retained_percent=100,
        momentum_enabled=True,
        capture_opening_results=False,
    ):
        Battle._identity_sequence += 1
        self._battle_number = Battle._identity_sequence
        self._action_revision = 0
        self._action_state = self.ACTION_OPPORTUNITY_CLOSED
        if not isinstance(player_state, PlayerState):
            raise TypeError("player_state must be a PlayerState")
        self.player_state = player_state
        if not isinstance(party, Sequence) or isinstance(
            party,
            (str, bytes, bytearray),
        ):
            raise TypeError("party must be an ordered player-state sequence")
        if party:
            party_members = (player_state,) + tuple(party)
            if not all(isinstance(member, PlayerState) for member in party_members):
                raise TypeError("party must contain PlayerState values")
            drifter_ids = tuple(self._drifter_id(member) for member in party_members)
            if len(set(drifter_ids)) != len(drifter_ids):
                raise ValueError("party Drifter IDs must be unique")
            self._party_members = party_members
        if party_state is not None and not callable(
            getattr(party_state, "consume_carried_supplies", None)
        ):
            raise TypeError("party_state must provide carried-supply operations")
        if not isinstance(smoke_escape_allowed, bool):
            raise TypeError("smoke_escape_allowed must be a boolean")
        if not isinstance(defer_start, bool):
            raise TypeError("defer_start must be a boolean")
        if not isinstance(environmental_hazards, Sequence) or isinstance(
            environmental_hazards,
            (str, bytes, bytearray),
        ):
            raise TypeError("environmental_hazards must be a sequence")
        hazards = tuple(environmental_hazards)
        for hazard in hazards:
            if not all(
                callable(getattr(hazard, method, None))
                for method in (
                    "announce",
                    "observe_player_action",
                    "resolve_before_enemy_action",
                )
            ):
                raise TypeError(
                    "environmental hazards must provide the battle hazard operations"
                )
        if cave_in_power is not None:
            from app.combat.battle_hazards import CaveInHazard

            hazards += (CaveInHazard(cave_in_power),)
        self._party_state = party_state
        self._smoke_escape_allowed = smoke_escape_allowed
        self._environmental_hazards = hazards
        if not isinstance(capture_opening_results, bool):
            raise TypeError("capture_opening_results must be a boolean")
        self.player = player_state.character
        self._enemies = self._normalize_enemies(enemies)
        self._enemy_target_ids = tuple(
            f"enemy_{index}" for index in range(1, len(self._enemies) + 1)
        )
        self._enemy_display_labels = self._build_enemy_display_labels(
            self._enemies
        )
        self.encounter_label = encounter_label or self._enemy_group_label()
        if not callable(getattr(rng, "randint", None)):
            raise TypeError("rng must provide randint")
        if not callable(getattr(rng, "choice", None)):
            raise TypeError("rng must provide choice")
        self.rng = rng
        if party:
            self._party_turn_sequence = BattleTurnSequence(self.rng)
        self.combat_state = CombatState(
            enemy_damage_retained_percent=enemy_damage_retained_percent,
            momentum_enabled=momentum_enabled,
        )
        self.resolver = resolver or CombatResolver(rng=self.rng)
        self._step_driven = ui is None
        self.ui = None if ui is _MISSING_UI else ui
        self.presenter = presenter or BattlePresenter()
        self.presentation_session = presentation_session or BattlePresentationSession()
        self.inventory_action_resolver = (
            inventory_action_resolver or InventoryActionResolver()
        )
        self.interaction_phase = InteractionPhase.ACTIONS
        self._selected_inventory_item_id = None
        self._selected_inventory_companion_id = None
        self._selected_healing_item_id = None
        self._selected_move_key = None
        self._originating_move_phase = None
        self._started = False
        self._turn_start_actor = None
        self._player_side_turn = None
        self._winner_result = None
        self._final_view = None
        self._result_capture_state = None
        if capture_opening_results:
            self._capture_opening_results = True
        if self._step_driven and not defer_start:
            self._ensure_started()

    @staticmethod
    def _normalize_enemies(enemies):
        if is_enemy_combatant(enemies):
            normalized = (enemies,)
        elif isinstance(enemies, Sequence) and not isinstance(
            enemies,
            (str, bytes, bytearray),
        ):
            normalized = tuple(enemies)
        else:
            raise TypeError(
                "enemies must be an enemy combatant or an ordered enemy sequence"
            )

        if not normalized:
            raise ValueError("Battle requires at least one enemy")
        if len(normalized) > 4:
            raise ValueError("Battle supports at most four enemies")
        if not all(is_enemy_combatant(enemy) for enemy in normalized):
            raise TypeError("all Battle enemies must be enemy combatants")
        if len({id(enemy) for enemy in normalized}) != len(normalized):
            raise ValueError("the same EnemyState cannot appear more than once")
        return normalized

    @staticmethod
    def _build_enemy_display_labels(enemies):
        counts = {}
        for enemy in enemies:
            name = enemy.display_name
            counts[name] = counts.get(name, 0) + 1

        positions = {}
        labels = []
        for enemy in enemies:
            name = enemy.display_name
            if counts[name] == 1:
                labels.append(name)
                continue
            position = positions.get(name, 0) + 1
            positions[name] = position
            labels.append(f"{name} {position}")
        return tuple(labels)

    @property
    def enemies(self):
        return self._enemies

    @property
    def active_player_id(self):
        if not self._party_mode:
            return None
        return self._drifter_id(self.player_state)

    @property
    def party(self):
        return self.party_states

    @property
    def party_states(self):
        party_members = getattr(self, "_party_members", None)
        return party_members if party_members is not None else (self.player_state,)

    @property
    def _party_mode(self):
        return getattr(self, "_party_members", None) is not None

    @property
    def foe(self):
        if len(self.enemies) != 1:
            raise ValueError("Battle.foe is available only for single-enemy battles")
        return self.enemies[0]

    @property
    def enemy_target_ids(self):
        return self._enemy_target_ids

    @property
    def enemy_display_labels(self):
        return self._enemy_display_labels

    @property
    def is_complete(self):
        return self._winner_result is not None

    @property
    def is_initialized(self):
        return self._started

    @property
    def winner(self):
        return self._winner_result

    @property
    def result_batch(self):
        state = self._result_capture_state
        if state is None or not state[0]:
            return None
        if state[3] is not None:
            return state[3]
        from app.combat.battle_results import build_result_batch

        state[3] = build_result_batch(self)
        return state[3]

    def _begin_result_batch(self):
        if self._result_capture_state is None:
            self._result_capture_state = [0, 0, [], None]
        state = self._result_capture_state
        state[0] += 1
        state[1] = self._action_revision
        state[2] = []
        state[3] = None

    def _record_result_event(
        self,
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
        if self._result_capture_state is None:
            return
        from app.combat.battle_results import record_result_event

        record_result_event(
            self,
            event_type,
            actor=actor,
            target=target,
            action_key=action_key,
            action_name=action_name,
            accepted=accepted,
            hit=hit,
            critical=critical,
            damage=damage,
            healing=healing,
            resource_spent=resource_spent,
            super_gained=super_gained,
            statuses_applied=statuses_applied,
            outcomes=outcomes,
            initiative_order=initiative_order,
            mana_restoration=mana_restoration,
        )

    def _record_escape_event(self, actor):
        if self._result_capture_state is not None:
            self._begin_result_batch()
            self._record_result_event(
                BattleEventType.ESCAPE,
                actor=actor,
                action_key="Smoke Bomb",
                accepted=True,
            )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=BattleEventType.ESCAPE,
                actor_name=self._display_name_for(actor),
                action_name="Smoke Bomb",
                accepted=True,
            )
        )

    def _record_hazard_event(
        self,
        entry,
        *,
        actor=None,
        target=None,
        damage=0,
        outcomes=(),
    ):
        self._record_result_event(
            entry.event_type,
            actor=actor,
            target=target,
            action_key=entry.action_name,
            accepted=entry.accepted,
            hit=entry.hit,
            damage=damage,
            outcomes=outcomes,
        )
        self.presentation_session.record(entry)

    def initialize(self) -> BattleView:
        """Start this battle once and return its first authoritative view."""
        self._ensure_started()
        return self.current_view()

    def advance(self) -> BattleView:
        """Resolve automatic engine progression after an authorized action."""
        if not self._started:
            raise RuntimeError("battle must be initialized before advancing")
        if self._action_state == self.ACCEPTED_ACTION_PENDING:
            self._action_state = self.ACTION_OPPORTUNITY_CLOSED
            for hazard in self._environmental_hazards:
                hazard.observe_player_action()
            if self.is_complete:
                return self._final_view
            winner = self._winner()
            if winner is not None:
                return self._finish(winner)
            if self._party_mode:
                self._consume_party_turn(self.player_state)
            else:
                self._player_side_turn = False
        if self.is_complete:
            return self._final_view
        if self._action_state == self.ACTION_OPPORTUNITY_OPEN:
            return self.current_view()
        self._advance_automatic_state()
        return self.current_view()

    def current_view(self) -> BattleView:
        if not self._started:
            raise RuntimeError("battle must be initialized before requesting a view")
        if self._final_view is not None:
            return self._final_view
        return self._build_view()

    def submit(self, battle_input: BattleInput) -> BattleView:
        self._ensure_started()
        if self.is_complete:
            return self._final_view

        view = self._build_view()
        rejection_reason = self._input_rejection_reason(view, battle_input)
        if rejection_reason is not None:
            self._record_input_rejection(rejection_reason)
            return self._build_view()

        accepted_action = self._process_player_input(view, battle_input)
        if accepted_action:
            self._action_state = self.ACCEPTED_ACTION_PENDING
            return self.advance()

        if self._final_view is not None:
            return self._final_view
        return self._build_view()

    def _ensure_started(self):
        if self._started:
            return
        self._started = True
        capture_opening_results = getattr(self, "_capture_opening_results", False)
        if capture_opening_results:
            self._result_capture_state = [0, 0, [], None]
        self._record_result_event(
            BattleEventType.ENCOUNTER_START,
            action_key=self._enemy_group_label(),
        )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=BattleEventType.ENCOUNTER_START,
                target_name=self._enemy_group_label(),
            )
        )
        for hazard in self._environmental_hazards:
            hazard.announce(
                self.presentation_session,
                record_event=self._record_hazard_event,
            )

        if self._party_mode:
            self._start_party_round()
        else:
            self._player_side_turn = self.rng.randint(1, 2) == 1
            order = (
                (self.player_state,) + self.enemies
                if self._player_side_turn
                else self.enemies + (self.player_state,)
            )
            order = tuple(actor for actor in order if actor.is_alive())
            self._record_result_event(
                BattleEventType.INITIATIVE,
                actor=(order[0] if order else None),
                initiative_order=order,
            )
            self.presentation_session.record(
                BattleLogEntry(
                    event_type=BattleEventType.INITIATIVE,
                    actor_name=(
                        "Player side" if self._player_side_turn else "Enemy side"
                    ),
                )
            )
        self._advance_automatic_state()
        if capture_opening_results:
            del self._capture_opening_results

    def _advance_automatic_state(self):
        if self._party_mode:
            self._advance_party_state()
            return
        while not self.is_complete:
            if self._player_side_turn:
                self._advance_start_turn_effects(self.player_state)
                winner = self._winner()
                if winner is not None:
                    self._finish(winner)
                    return
                if self._skip_action_opportunity_suppression(self.player_state):
                    self._player_side_turn = False
                    continue
                self._action_state = self.ACTION_OPPORTUNITY_OPEN
                self._action_revision += 1
                return

            self._advance_enemy_phase()
            winner = self._winner()
            if winner is not None:
                self._finish(winner)
                return
            self._player_side_turn = True

    def _advance_party_state(self):
        while not self.is_complete:
            winner = self._winner()
            if winner is not None:
                self._finish(winner)
                return
            if not self._party_turn_sequence.has_turns:
                self._start_party_round()
                if not self._party_turn_sequence.has_turns:
                    self._finish("enemy")
                    return

            actor = self._party_turn_sequence.current_actor
            if not actor.is_alive():
                self._consume_party_turn(actor)
                continue
            actor_is_party_member = self._is_party_member(actor)
            if actor_is_party_member:
                self._activate_party_member(actor)
            else:
                self._resolve_environmental_hazards()
                winner = self._winner()
                if winner is not None:
                    self._finish(winner)
                    return
            self._advance_start_turn_effects(actor)
            winner = self._winner()
            if winner is not None:
                self._finish(winner)
                return
            if not actor.is_alive():
                self._consume_party_turn(actor)
                continue
            if self._skip_action_opportunity_suppression(actor):
                self._consume_party_turn(actor)
                continue
            if actor_is_party_member:
                self._action_state = self.ACTION_OPPORTUNITY_OPEN
                self._action_revision += 1
                return
            self._process_enemy_action(actor)
            winner = self._winner()
            if winner is not None:
                self._finish(winner)
                return
            self._consume_party_turn(actor)

    def _start_party_round(self):
        combatants = tuple(
            actor
            for actor in self._party_members + self.enemies
            if actor.is_alive()
        )
        order = self._party_turn_sequence.start_round(combatants)
        if order:
            self._record_result_event(
                BattleEventType.INITIATIVE,
                actor=order[0],
                initiative_order=order,
            )
            self.presentation_session.record(
                BattleLogEntry(
                    event_type=BattleEventType.INITIATIVE,
                    actor_name=" -> ".join(
                        self._display_name_for(actor)
                        for actor in order
                    ),
                )
            )

    def _consume_party_turn(self, actor):
        self._party_turn_sequence.consume_turn(
            actor,
            self._party_members + self.enemies,
        )

    def _activate_party_member(self, player_state):
        self.player_state = player_state
        self.player = player_state.character

    def _is_party_member(self, combatant):
        if not self._party_mode:
            return combatant is self.player_state
        return any(member is combatant for member in self._party_members)

    @staticmethod
    def _drifter_id(player_state):
        from app.content.drifter_identity import canonical_drifter_id

        profile = getattr(player_state.character, "profile", None)
        return canonical_drifter_id(profile)

    def _finish(self, winner):
        if self.is_complete:
            return self._final_view
        self._winner_result = winner
        event_type = (
            BattleEventType.VICTORY
            if winner == "player"
            else BattleEventType.DEFEAT
        )
        first_actor = self._party_members[0] if self._party_mode else self.player_state
        self._record_result_event(
            event_type,
            actor=first_actor,
            action_key=self._enemy_group_label(),
        )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=event_type,
                actor_name=(
                    self._party_members[0].display_name
                    if self._party_mode
                    else self.player_state.display_name
                ),
                target_name=self._enemy_group_label(),
            )
        )
        self.interaction_phase = InteractionPhase.COMPLETE
        self._clear_inventory_navigation()
        self._clear_move_target_navigation()
        self._turn_start_actor = None
        self.combat_state.momentum.reset()
        self._final_view = self._build_view()
        return self._final_view

    def _player_moves(self):
        return self.player_state.combat_moves

    def _enemy_moves(self):
        return self.foe.combat_moves

    def _complete_accepted_action(
        self,
        actor,
        opposing_combatants,
        result,
        *,
        reduce_heal_cooldown=True,
        presentation_target=None,
    ):
        if result.accepted:
            self._turn_start_actor = None
            if reduce_heal_cooldown:
                outcomes = self.combat_state.complete_accepted_action(
                    actor,
                    opposing_combatants,
                )
            else:
                outcomes = self.combat_state.complete_accepted_action(
                    actor,
                    opposing_combatants,
                    reduce_heal_cooldown=False,
                )
            if outcomes:
                self._record_lifecycle_outcomes(
                    actor,
                    presentation_target,
                    outcomes,
                )
            return outcomes

        return None

    def _record_lifecycle_outcomes(self, actor, target, outcomes):
        self._record_result_event(
            BattleEventType.STATUS,
            actor=actor,
            target=target,
            outcomes=outcomes,
        )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=BattleEventType.STATUS,
                actor_name=self._display_name_for(actor),
                target_name=(
                    self._display_name_for(target) if target is not None else None
                ),
                outcomes=outcomes,
            )
        )

    def _display_name_for(self, combatant):
        if self._party_mode:
            for member in self._party_members:
                if combatant is member:
                    return member.display_name
        elif combatant is self.player_state:
            return self.player_state.display_name
        for enemy, label in zip(
            self.enemies,
            self.enemy_display_labels,
        ):
            if combatant is enemy:
                return label
        return combatant.display_name

    def _instance_id(self, combatant):
        from app.combat.battle_operations import combatant_instance_id

        return combatant_instance_id(self, combatant)

    def _living_enemies(self):
        return living_enemies(self.enemies)

    def _player_target_for_move(self, move):
        return player_target_for_move(move, self.player_state, self.enemies)

    def _resolve_player_move(self, move, target=None):
        if target is None:
            target = self._player_target_for_move(move)
        super_before = self.player_state.super_resource.current
        result = self.resolver.resolve_move(
            self.player_state,
            target,
            move.name,
            combat_state=self.combat_state,
            character_run_state=self.player_state.character_run_state,
        )
        super_gained = max(
            0,
            self.player_state.super_resource.current - super_before,
        )
        if result.accepted:
            self.presentation_session.begin_player_turn()
        self._record_move_result(
            result,
            actor=self.player_state,
            target=target,
            action_key=move.name,
            super_gained=super_gained,
        )
        return result

    def _enemy_target_for_move(self, move, enemy=None, target=None):
        enemy = self.foe if enemy is None else enemy
        return enemy_target_for_move(
            move,
            enemy,
            self.player_state,
            party_members=(self._party_members if self._party_mode else None),
            rng=self.rng,
            target=target,
        )

    def _resolve_enemy_move(self, move, enemy=None, target=None):
        enemy = self.foe if enemy is None else enemy
        target = self._enemy_target_for_move(move, enemy, target)
        super_before = enemy.super_resource.current
        result = self.resolver.resolve_move(
            enemy,
            target,
            move.name,
            combat_state=self.combat_state,
        )
        super_gained = max(0, enemy.super_resource.current - super_before)
        self._record_move_result(
            result,
            actor=enemy,
            target=target,
            action_key=move.name,
            super_gained=super_gained,
        )
        return result

    def _record_move_result(
        self,
        result,
        actor,
        target=None,
        event_type=None,
        super_gained=0,
        action_key=None,
    ):
        resolved_event_type = event_type or self._event_type_for_result(result)
        if (
            self._result_capture_state is not None
            and result.accepted
            and self._is_party_member(actor)
        ):
            self._begin_result_batch()
        self._record_result_event(
            resolved_event_type,
            actor=actor,
            target=target,
            action_key=(action_key if action_key is not None else result.move_name),
            action_name=result.move_name,
            accepted=result.accepted,
            hit=result.hit,
            critical=result.critical,
            damage=result.damage,
            healing=result.healing,
            resource_spent=result.resource_spent,
            super_gained=super_gained,
            statuses_applied=result.statuses_applied,
            outcomes=result.outcomes,
            mana_restoration=(
                resolved_event_type is BattleEventType.MANA_RESTORATION
            ),
        )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=resolved_event_type,
                actor_name=self._display_name_for(actor),
                target_name=(
                    self._display_name_for(target) if target is not None else None
                ),
                action_name=result.move_name,
                accepted=result.accepted,
                hit=result.hit,
                amount=result.damage or result.healing,
                critical=result.critical,
                resource_spent=result.resource_spent,
                statuses_applied=result.statuses_applied,
                reason=result.reason,
                outcomes=result.outcomes,
            )
        )

    @staticmethod
    def _event_type_for_result(result):
        if not result.accepted:
            return BattleEventType.ACTION_REJECTED
        if not result.hit:
            return BattleEventType.MISS
        if result.damage:
            return BattleEventType.DAMAGE
        if result.healing:
            return BattleEventType.HEALING
        return BattleEventType.UTILITY

    def _build_view(self):
        return self.presenter.build(
            player=self.player_state,
            enemies=self.enemies,
            encounter_label=self.encounter_label,
            enemy_target_ids=self.enemy_target_ids,
            enemy_display_labels=self.enemy_display_labels,
            combat_state=self.combat_state,
            log_entries=self.presentation_session.entries,
            interaction_phase=self.interaction_phase,
            selected_inventory_item_id=self._selected_inventory_item_id,
            selected_inventory_companion_id=self._selected_inventory_companion_id,
            selected_move_key=self._selected_move_key,
            originating_move_phase=self._originating_move_phase,
            party=(self._party_members if self._party_mode else None),
            active_player_id=(self.active_player_id if self._party_mode else None),
            carried_items=(
                self._party_state.carried_items
                if self._party_state is not None
                else None
            ),
            smoke_escape_allowed=self._smoke_escape_allowed,
            healing_item_id=self._selected_healing_item_id,
        )

    def _render_current_view(self):
        if self.ui is None:
            raise RuntimeError("Battle UI is required by compatibility drivers")
        view = self._build_view()
        self.ui.render(view)
        return view

    def run(self):
        if self.ui is None:
            raise RuntimeError("Battle UI is required by Battle.run()")
        if "player_action" in self.__dict__ or "enemy_action" in self.__dict__:
            return self._run_with_compatibility_overrides()
        view = self.initialize()
        while True:
            self.ui.render(view)
            if self.is_complete:
                return self.winner
            view = self.submit(self.ui.read_input(view))

    def _run_with_compatibility_overrides(self):
        self.initialize()
        while not self.is_complete:
            if self._player_side_turn:
                self._advance_start_turn_effects(self.player_state)
                winner = self._winner()
                if winner is not None:
                    self._finish(winner)
                    break
                if self._skip_action_opportunity_suppression(self.player_state):
                    self._player_side_turn = False
                    continue
                self.player_action()
                winner = self._winner()
                if winner is not None:
                    self._finish(winner)
                    break
                self._player_side_turn = False
                continue

            self._advance_enemy_phase()
            winner = self._winner()
            if winner is not None:
                self._finish(winner)
                break
            self._player_side_turn = True

        self.ui.render(self._final_view)
        return self.winner

    def _enemy_group_label(self):
        return ", ".join(self.enemy_display_labels)

    def _winner(self):
        if self._party_mode:
            party_alive = any(member.is_alive() for member in self._party_members)
            all_enemies_defeated = all(not enemy.is_alive() for enemy in self.enemies)
            if not party_alive:
                return "enemy"
            if all_enemies_defeated:
                return "player"
            return None
        player_alive = self.player_state.is_alive()
        all_enemies_defeated = all(not enemy.is_alive() for enemy in self.enemies)
        if not player_alive:
            return "enemy"
        if all_enemies_defeated:
            return "player"
        return None

    def _skip_stunned_action_opportunity(self, actor):
        return self._skip_action_opportunity_suppression(actor)

    def _skip_action_opportunity_suppression(self, actor):
        outcomes = self.combat_state.consume_action_opportunity_suppression(actor)
        if not outcomes:
            return False
        self._turn_start_actor = None
        opposing_name = (
            self._enemy_group_label()
            if self._is_party_member(actor)
            else (
                " and ".join(
                    member.display_name for member in self._party_members
                )
                if self._party_mode
                else self.player_state.display_name
            )
        )
        self._record_result_event(
            BattleEventType.STATUS,
            actor=actor,
            action_key="action_suppressed",
            outcomes=outcomes,
        )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=BattleEventType.STATUS,
                actor_name=self._display_name_for(actor),
                target_name=opposing_name,
                outcomes=outcomes,
            )
        )
        return True

    def _advance_start_turn_effects(self, actor):
        if self._turn_start_actor is actor:
            return ()
        self._turn_start_actor = actor
        opposing_sources = (
            self._party_members if self._party_mode else (self.player_state,)
        ) if is_enemy_combatant(actor) else self.enemies
        hp_before_phase = actor.health.current
        outcomes, opposing_damage = self.combat_state.advance_start_turn(
            actor,
            opposing_sources=opposing_sources,
        )
        if outcomes:
            self._record_lifecycle_outcomes(actor, actor, outcomes)
        if opposing_damage and hp_before_phase:
            contribution = (
                2 if opposing_damage * 10 >= hp_before_phase else 1
            )
            self.combat_state.momentum.shift(
                contribution if is_enemy_combatant(actor) else -contribution
            )
        if not actor.is_alive():
            self._turn_start_actor = None
            self.combat_state.clear_defeated_combatant(actor)
        return outcomes

    def player_action(self):
        if self.ui is None:
            raise RuntimeError("Battle UI is required by Battle.player_action()")
        self._advance_start_turn_effects(self.player_state)
        winner = self._winner()
        if winner is not None:
            self._finish(winner)
            return True
        if not self.player_state.is_alive():
            return True
        if self._skip_action_opportunity_suppression(self.player_state):
            return True
        return self._read_player_action()

    def _read_player_action(self):
        if self.ui is None:
            raise RuntimeError("Battle UI is required by Battle.player_action()")
        self.interaction_phase = InteractionPhase.ACTIONS
        self._clear_inventory_navigation()
        self._clear_move_target_navigation()
        while True:
            view = self._render_current_view()
            battle_input = self.ui.read_input(view)
            rejection_reason = self._input_rejection_reason(view, battle_input)
            if rejection_reason is not None:
                self._record_input_rejection(rejection_reason)
                continue

            if self._process_player_input(view, battle_input):
                return True

    def _process_player_input(self, view, battle_input):
        if isinstance(battle_input, ChooseAction):
            if battle_input.intent == ActionIntent.ATTACK:
                self._clear_inventory_navigation()
                self._clear_move_target_navigation()
                self.interaction_phase = InteractionPhase.REGULAR_MOVES
                return False
            if battle_input.intent == ActionIntent.HEAL:
                result = self.resolver.resolve_heal(
                    self.player_state,
                    combat_state=self.combat_state,
                )
                if result.accepted:
                    self.presentation_session.begin_player_turn()
                self._record_move_result(result, actor=self.player_state)
                if result.accepted:
                    self._complete_accepted_action(
                        self.player_state,
                        self.enemies,
                        result,
                        reduce_heal_cooldown=False,
                    )
                    self.interaction_phase = InteractionPhase.ACTIONS
                    return True
                return False
            if battle_input.intent == ActionIntent.SUPER:
                self._clear_inventory_navigation()
                self._clear_move_target_navigation()
                self.interaction_phase = InteractionPhase.SUPER_MOVES
                return False
            if battle_input.intent == ActionIntent.ITEMS:
                self._clear_inventory_navigation()
                self.interaction_phase = InteractionPhase.INVENTORY
                return False
            if battle_input.intent in {
                ActionIntent.HEALING_POTION,
                ActionIntent.MANA_POTION,
            }:
                self._selected_healing_item_id = battle_input.intent.value
                self.interaction_phase = InteractionPhase.HEALING_TARGETS
                return False
            if battle_input.intent == ActionIntent.ESCAPE:
                from app.combat.battle_item_interactions import (
                    consume_smoke_bomb_for_escape,
                )

                if not consume_smoke_bomb_for_escape(
                    self._party_state,
                    allowed=self._smoke_escape_allowed,
                ):
                    return False
                self._record_escape_event(self.player_state)
                self._winner_result = "escaped"
                self.interaction_phase = InteractionPhase.COMPLETE
                self._clear_inventory_navigation()
                self._clear_move_target_navigation()
                self.combat_state.momentum.reset()
                self._final_view = self._build_view()
                return True
            if battle_input.intent == ActionIntent.DEFEND:
                result = self.resolver.resolve_defend(
                    self.player_state,
                    self.combat_state,
                )
                if result.accepted:
                    self.presentation_session.begin_player_turn()
                self._record_move_result(
                    result,
                    actor=self.player_state,
                    event_type=(
                        BattleEventType.DEFEND
                        if result.accepted
                        else BattleEventType.ACTION_REJECTED
                    ),
                )
                if result.accepted:
                    self._complete_accepted_action(
                        self.player_state,
                        self.enemies,
                        result,
                    )
                    self.interaction_phase = InteractionPhase.ACTIONS
                    return True
                return False

        if isinstance(battle_input, GoBack):
            self._navigate_back()
            return False

        if isinstance(battle_input, ChooseInventoryItem):
            self._selected_inventory_item_id = battle_input.item_id
            self._selected_inventory_companion_id = None
            self.interaction_phase = InteractionPhase.INVENTORY_ITEM
            return False

        if isinstance(battle_input, ChooseInventoryCommand):
            self._selected_inventory_companion_id = None
            if battle_input.command == InventoryCommand.INSPECT:
                self.interaction_phase = InteractionPhase.INVENTORY_INSPECT
            else:
                self.interaction_phase = InteractionPhase.INVENTORY_COMBINATION
            return False

        if isinstance(battle_input, ChooseInventoryCompanion):
            self._selected_inventory_companion_id = battle_input.item_id
            self.interaction_phase = InteractionPhase.INVENTORY_CONFIRMATION
            return False

        if isinstance(battle_input, ConfirmInventoryUse):
            if not battle_input.confirmed:
                self._selected_inventory_companion_id = None
                self.interaction_phase = InteractionPhase.INVENTORY_ITEM
                return False
            confirmation = view.inventory_confirmation
            result = self.inventory_action_resolver.resolve(
                confirmation.action_id,
                self.player_state.character_run_state,
            )
            if result.accepted:
                self.presentation_session.begin_player_turn()
            self._record_inventory_action_result(result)
            if result.accepted:
                self._complete_accepted_action(
                    self.player_state,
                    self.enemies,
                    result,
                )
                self.interaction_phase = InteractionPhase.ACTIONS
                self._clear_inventory_navigation()
                return True
            return False

        if isinstance(battle_input, ChooseMove):
            move = self._move_for_key(view, battle_input.move_key)
            if move.target == TargetType.ENEMY and len(self._living_enemies()) > 1:
                self._selected_move_key = move.name
                self._originating_move_phase = self.interaction_phase
                self.interaction_phase = InteractionPhase.TARGETS
                return False

            target = self._player_target_for_move(move)
            result = self._resolve_player_move(move, target)
            if result.accepted:
                self._complete_accepted_action(
                    self.player_state,
                    self.enemies,
                    result,
                    presentation_target=(
                        target if move.target == TargetType.ENEMY else None
                    ),
                )
                self.interaction_phase = InteractionPhase.ACTIONS
                self._clear_inventory_navigation()
                self._clear_move_target_navigation()
                return True

            return False

        if isinstance(battle_input, ChooseTarget):
            move = self._pending_move()
            target = self._enemy_for_target_id(battle_input.target_id)
            result = self._resolve_player_move(move, target)
            if result.accepted:
                self._complete_accepted_action(
                    self.player_state,
                    self.enemies,
                    result,
                    presentation_target=target,
                )
                self.interaction_phase = InteractionPhase.ACTIONS
                self._clear_inventory_navigation()
                self._clear_move_target_navigation()
                return True

            return False

        if isinstance(battle_input, ChooseHealingTarget):
            from app.combat.battle_item_interactions import use_battle_potion

            potion_use = use_battle_potion(
                self._party_state,
                self.party_states,
                item_id=battle_input.item_id,
                target_id=battle_input.target_id,
            )
            if potion_use is None:
                return False
            target, item = potion_use
            is_healing = battle_input.item_id == "healing_potion"
            self.presentation_session.begin_player_turn()
            self._record_move_result(
                item,
                actor=self.player_state,
                target=target,
                event_type=(
                    BattleEventType.HEALING
                    if is_healing
                    else BattleEventType.MANA_RESTORATION
                ),
            )
            self._selected_healing_item_id = None
            self._complete_accepted_action(
                self.player_state,
                self.enemies,
                item,
                presentation_target=target,
            )
            self.interaction_phase = InteractionPhase.ACTIONS
            return True

        return False

    def _navigate_back(self):
        (
            self.interaction_phase,
            clear_inventory_navigation,
            clear_inventory_companion,
            clear_move_target_navigation,
            clear_healing_selection,
        ) = back_navigation_transition(
            self.interaction_phase,
            self._originating_move_phase,
        )
        if clear_inventory_navigation:
            self._clear_inventory_navigation()
        elif clear_inventory_companion:
            self._selected_inventory_companion_id = None
        if clear_move_target_navigation:
            self._clear_move_target_navigation()
        if clear_healing_selection:
            self._selected_healing_item_id = None

    def _clear_inventory_navigation(self):
        self._selected_inventory_item_id = None
        self._selected_inventory_companion_id = None

    def _clear_move_target_navigation(self):
        self._selected_move_key = None
        self._originating_move_phase = None

    def _enemy_for_target_id(self, target_id):
        return enemy_for_target_id(
            target_id,
            self.enemy_target_ids,
            self.enemies,
        )

    def _pending_move(self):
        if self.interaction_phase != InteractionPhase.TARGETS:
            raise ValueError("Battle is not selecting a target")
        if self._selected_move_key is None or self._originating_move_phase is None:
            raise ValueError("no authored move is pending")
        for move in self._player_moves():
            if move.name == self._selected_move_key:
                return move
        raise ValueError("pending authored move is unavailable")

    def _target_rejection_reason(self, target_id):
        if self.interaction_phase != InteractionPhase.TARGETS:
            return InputRejectionReason.TARGET_UNAVAILABLE
        try:
            move = self._pending_move()
            target = self._enemy_for_target_id(target_id)
        except ValueError:
            return InputRejectionReason.TARGET_UNAVAILABLE
        if move.target != TargetType.ENEMY or not target.is_alive():
            return InputRejectionReason.TARGET_UNAVAILABLE

        origin_view = self.presenter.build(
            player=self.player_state,
            enemies=self.enemies,
            enemy_target_ids=self.enemy_target_ids,
            enemy_display_labels=self.enemy_display_labels,
            combat_state=self.combat_state,
            interaction_phase=self._originating_move_phase,
        )
        if not any(
            option.selection_key == self._selected_move_key and option.enabled
            for option in origin_view.move_options
        ):
            return InputRejectionReason.TARGET_UNAVAILABLE

        current_view = self._build_view()
        if not any(
            option.target_id == target_id and option.enabled
            for option in current_view.target_options
        ):
            return InputRejectionReason.TARGET_UNAVAILABLE
        return None

    def _move_for_key(self, view, move_key):
        for option in view.move_options:
            if option.selection_key == move_key:
                for move in self._player_moves():
                    if move.name == option.selection_key:
                        return move
        raise ValueError("move key was not offered")

    def _record_inventory_action_result(self, result):
        if self._result_capture_state is not None and result.accepted:
            self._begin_result_batch()
        self._record_result_event(
            BattleEventType.INVENTORY,
            actor=self.player_state,
            action_key=result.action_id.value,
            accepted=result.accepted,
            outcomes=result.outcomes,
        )
        self.presentation_session.record(
            BattleLogEntry(
                event_type=BattleEventType.INVENTORY,
                actor_name=self.player_state.display_name,
                action_name=result.action_id.value,
                accepted=result.accepted,
                reason=result.reason.value if result.reason is not None else None,
                outcomes=result.outcomes,
            )
        )

    def _input_rejection_reason(self, view, battle_input):
        return input_rejection_reason(
            view,
            battle_input,
            target_rejection_reason=self._target_rejection_reason,
        )

    def _record_input_rejection(self, reason):
        entry = BattleLogEntry(
            event_type=BattleEventType.INPUT_REJECTED,
            rejection_reason=reason,
        )
        if reason == InputRejectionReason.TARGET_UNAVAILABLE:
            self.presentation_session.record_transient_rejection(entry)
            return
        self.presentation_session.record(entry)

    def _advance_enemy_phase(self):
        for enemy in self.enemies:
            if self._winner() is not None:
                return
            if not enemy.is_alive():
                continue
            self._resolve_environmental_hazards()
            if self._winner() is not None:
                return
            self._advance_start_turn_effects(enemy)
            winner = self._winner()
            if winner is not None:
                self._finish(winner)
                return
            if not enemy.is_alive():
                continue
            if self._skip_action_opportunity_suppression(enemy):
                continue
            self._process_enemy_action(enemy)
            if self._winner() is not None:
                return

    def _resolve_environmental_hazards(self):
        members = self._party_members if self._party_mode else (self.player_state,)
        for hazard in self._environmental_hazards:
            hazard.resolve_before_enemy_action(
                party_members=members,
                rng=self.rng,
                resolver=self.resolver,
                combat_state=self.combat_state,
                presentation_session=self.presentation_session,
                display_name_for=self._display_name_for,
                record_event=self._record_hazard_event,
            )

    def enemy_phase(self):
        return self._advance_enemy_phase()

    def _process_enemy_action(self, enemy):
        enemy = self.foe if enemy is None else enemy
        if not any(current is enemy for current in self.enemies):
            raise ValueError("enemy does not belong to this Battle")
        if not enemy.is_alive():
            raise ValueError("defeated enemies cannot act")

        move = select_enemy_move(enemy, self.rng)
        target = self._enemy_target_for_move(move, enemy)
        result = self._resolve_enemy_move(move, enemy, target)
        if not result.accepted:
            raise RuntimeError("enemy resolver rejected a legal selected move")

        self._complete_accepted_action(
            enemy,
            self._party_members if self._party_mode else (self.player_state,),
            result,
            presentation_target=target,
        )
        return True

    def enemy_action(self, enemy=None):
        enemy = self.foe if enemy is None else enemy
        if not any(current is enemy for current in self.enemies):
            raise ValueError("enemy does not belong to this Battle")
        self._advance_start_turn_effects(enemy)
        winner = self._winner()
        if winner is not None:
            self._finish(winner)
            return True
        if not enemy.is_alive():
            return True
        if self._skip_action_opportunity_suppression(enemy):
            return True
        return self._process_enemy_action(enemy)
