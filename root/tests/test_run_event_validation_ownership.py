from app.game.party_state import (
    validate_run_event as party_validate_run_event,
    validate_run_event_history as party_validate_run_event_history,
)
from app.game.run_event_validation import (
    run_event_key,
    validate_run_event,
    validate_run_event_history,
)


def test_party_state_compatibility_exports_share_run_event_validation_owner():
    assert party_validate_run_event is validate_run_event
    assert party_validate_run_event_history is validate_run_event_history
    assert run_event_key("run-1", "floor_two_battle_01", "encounter_rewards") == (
        "floor_two:run-1:floor_two_battle_01:encounter_rewards"
    )
