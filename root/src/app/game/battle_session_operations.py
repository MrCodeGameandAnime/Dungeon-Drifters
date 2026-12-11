"""Renderer-neutral operations that connect battles to session settlement."""

from app.commands.battle_intent import BattleIntent


def get_session_battle_eligibility(session):
    battle = session.active_battle
    if battle is None:
        return None
    from app.combat.battle_operations import get_battle_eligibility

    context = session._active_battle_context
    if context is None:
        return get_battle_eligibility(battle)
    route_node_id, encounter_id = context[:2]
    route_id = (
        session.game_state.overworld_state.active_route_id
        if route_node_id is not None
        else None
    )
    return get_battle_eligibility(
        battle,
        route_id=route_id,
        route_node_id=route_node_id,
        encounter_id=encounter_id,
    )


def get_session_battle_result_batch(session):
    battle = session.active_battle
    if battle is None:
        return None
    state = battle._result_capture_state
    if state is None or not state[0]:
        return None
    if state[3] is not None:
        return state[3]
    from app.combat.battle_results import build_result_batch

    return build_result_batch(battle)


def submit_session_battle_intent(session, intent):
    from app.combat.battle_operations import BattleIntentResult, submit_battle_intent

    if not isinstance(intent, BattleIntent):
        raise TypeError("intent must be a BattleIntent")
    battle = session.active_battle
    if battle is None:
        return BattleIntentResult(False, "no_active_battle")
    result = submit_battle_intent(
        battle,
        intent,
        include_result_batch=False,
    )
    if result.accepted and battle.is_complete:
        if not session._battle_settlement_pending:
            session.settle_completed_battle()
    if result.accepted:
        return BattleIntentResult(True, result_batch=battle.result_batch)
    return result
