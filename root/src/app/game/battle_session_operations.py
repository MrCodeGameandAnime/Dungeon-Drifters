"""Renderer-neutral operations that connect battles to session settlement."""

from app.commands.battle_intent import BattleIntent
from app.combat.battle_operations import (
    BattleIntentResult,
    get_battle_eligibility,
    submit_battle_intent,
)


def get_session_battle_eligibility(session):
    battle = session.active_battle
    if battle is None:
        return None
    return get_battle_eligibility(battle)


def submit_session_battle_intent(session, intent):
    if not isinstance(intent, BattleIntent):
        raise TypeError("intent must be a BattleIntent")
    battle = session.active_battle
    if battle is None:
        return BattleIntentResult(False, "no_active_battle")
    result = submit_battle_intent(battle, intent)
    if result.accepted and battle.is_complete:
        if not session._battle_settlement_pending:
            session.settle_completed_battle()
    return result
