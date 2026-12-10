"""Renderer-neutral operations that connect battles to session settlement."""

from app.commands.battle_intent import BattleIntent


def get_session_battle_eligibility(session):
    battle = session.active_battle
    if battle is None:
        return None
    from app.combat.battle_operations import get_battle_eligibility

    return get_battle_eligibility(battle)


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
