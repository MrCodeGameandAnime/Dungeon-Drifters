import copy
import hashlib
from datetime import datetime, timezone
from uuid import UUID

import pytest

from app.content.catalog import get_drifter_spec_by_choice
from app.game.game_state import GameState
from app.persistence.save_document import build_save_document
from app.persistence.envelope import (
    ProfileEnvelopeValidationError,
    SyncState,
    build_profile_envelope,
    canonical_json_bytes,
    parse_conflict_snapshot,
    parse_profile_envelope,
    profile_envelope_to_document,
    serialize_profile_envelope,
    validate_profile_envelope,
)
from app.player.player_state import PlayerState
from tests.persistence_test_support import (
    remove_floor_five_run_state,
    remove_region_progression_state,
)


PROFILE_ID = UUID("00000000-0000-4000-8000-000000000001")
SAVE_ID = UUID("00000000-0000-4000-8000-000000000002")
ACCOUNT_ID = UUID("00000000-0000-4000-8000-000000000004")
SAVED_AT = datetime(2026, 10, 12, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("encoded", [b"{", b"not json", b"\xff"])
@pytest.mark.parametrize("parse", [parse_profile_envelope, parse_conflict_snapshot])
def test_malformed_envelopes_report_validation_errors(parse, encoded):
    with pytest.raises(ProfileEnvelopeValidationError):
        parse(encoded)


def _payload():
    character = get_drifter_spec_by_choice("1").create_character()
    return build_save_document(GameState(PlayerState(character)))


def _remove_m4_state(payload):
    remove_region_progression_state(payload)
    payload.pop("expedition", None)
    party = payload.get("party")
    if isinstance(party, dict):
        party.pop("equipment_instances", None)
        party.pop("modifier_instances", None)
        for member in party.get("companions", ()):
            member.pop("equipment_refs", None)
        for field in (
            "floor_two_cleared",
            "floor_two_runs_started_after_clear",
            "floor_two_run_id",
            "floor_two_outing_xp_multiplier_percent",
            "resolved_run_events",
            "floor_three_cleared",
            "floor_three_runs_started_after_clear",
            "floor_three_run_id",
            "floor_three_outing_xp_multiplier_percent",
        ):
            party.pop(field, None)
    player = payload.get("player")
    if isinstance(player, dict):
        player.pop("equipment_refs", None)
    payload.get("world", {}).pop(
        "discovered_permanent_discovery_sources", None
    )
    return payload


def _remove_m4b_state(payload):
    remove_region_progression_state(payload)
    payload.pop("expedition", None)
    party = payload.get("party")
    if isinstance(party, dict):
        for field in (
            "floor_three_cleared",
            "floor_three_runs_started_after_clear",
            "floor_three_run_id",
            "floor_three_outing_xp_multiplier_percent",
        ):
            party.pop(field, None)
    return payload


def _remove_m65_state(payload):
    party = payload.get("party")
    if isinstance(party, dict):
        party.pop("hub_economy", None)
    return payload


def _legacy_schema9_payload():
    payload = copy.deepcopy(_payload())
    payload["schema_version"] = 9
    _remove_m4_state(payload)
    _remove_m65_state(payload)
    payload["player"].pop("advancement")
    payload["player"].pop("permanent_discovery_bonuses")
    payload["world"].pop("permanent_discovery_claims")
    payload["player"].pop("signature_weapon")
    payload["party"].pop("active_drifter_ids")
    payload["party"].pop("carried_items")
    payload["overworld"].pop("active_route_id")
    for field in (
        "floor_one_cleared",
        "floor_one_runs_started_after_clear",
        "outing_xp_multiplier_percent",
        "crafting_experience",
    ):
        payload["party"].pop(field)
    return payload


def _envelope(**changes):
    options = {
        "profile_id": PROFILE_ID,
        "client_save_id": SAVE_ID,
        "saved_at": SAVED_AT,
    }
    options.update(changes)
    return build_profile_envelope(_payload(), **options)


def test_canonical_json_bytes_pin_unicode_float_and_key_ordering():
    value = {"z": 2, "note": "é", "a": 1.5}

    assert canonical_json_bytes(value) == b'{"a":1.5,"note":"\xc3\xa9","z":2}'


def test_profile_envelope_round_trip_is_canonical_and_keeps_payload_digest():
    envelope = _envelope()

    encoded = serialize_profile_envelope(envelope)
    restored = parse_profile_envelope(encoded)

    assert restored == envelope
    assert encoded == serialize_profile_envelope(restored)
    assert not encoded.startswith(b"\xef\xbb\xbf")
    assert not encoded.endswith(b"\n")
    assert envelope.payload_sha256 == (
        "ee7aafed60eece422fe7b51038b1ca6d8da8f3c62255c58a3dbf4d122e236d4e"
    )


def test_schema19_equipment_history_remains_envelope_immutable():
    payload = copy.deepcopy(_payload())
    payload["schema_version"] = 19
    _remove_m4b_state(payload)
    _remove_m65_state(payload)
    payload["party"].pop("modifier_instances")
    original = copy.deepcopy(payload)

    envelope = build_profile_envelope(
        payload,
        profile_id=PROFILE_ID,
        client_save_id=SAVE_ID,
        saved_at=SAVED_AT,
    )
    restored = parse_profile_envelope(serialize_profile_envelope(envelope))

    assert payload == original
    assert restored.payload == original


def test_schema20_equipment_history_remains_envelope_immutable():
    payload = copy.deepcopy(_payload())
    payload["schema_version"] = 20
    _remove_m4b_state(payload)
    _remove_m65_state(payload)
    payload["party"].pop("modifier_instances")
    original = copy.deepcopy(payload)

    envelope = build_profile_envelope(
        payload,
        profile_id=PROFILE_ID,
        client_save_id=SAVE_ID,
        saved_at=SAVED_AT,
    )
    restored = parse_profile_envelope(serialize_profile_envelope(envelope))

    assert payload == original
    assert restored.payload == original


def test_schema24_remote_history_remains_envelope_immutable():
    payload = copy.deepcopy(_payload())
    payload["schema_version"] = 24
    remove_region_progression_state(payload)
    payload["party"].pop("hub_economy")
    original = copy.deepcopy(payload)
    document = profile_envelope_to_document(_envelope())
    document["payload"] = payload
    document["payload_sha256"] = hashlib.sha256(
        canonical_json_bytes(payload)
    ).hexdigest()
    original_document = copy.deepcopy(document)

    restored = validate_profile_envelope(document)

    assert document == original_document
    assert restored.payload == original
    assert restored.payload_sha256 == original_document["payload_sha256"]


@pytest.mark.parametrize(
    "mutate",
    (
        lambda document: document.update(extra=True),
        lambda document: document.pop("saved_at"),
        lambda document: document.update(profile_id="NOT-A-UUID"),
        lambda document: document.update(
            profile_id="00000000-0000-4000-8000-00000000000A"
        ),
        lambda document: document.update(payload_sha256="0" * 64),
        lambda document: document.update(local_sequence=True),
        lambda document: document.update(payload={"schema_version": 7}),
    ),
)
def test_profile_envelope_rejects_noncanonical_or_invalid_documents(mutate):
    document = profile_envelope_to_document(_envelope())
    mutate(document)

    with pytest.raises(ProfileEnvelopeValidationError):
        validate_profile_envelope(document)


def test_cloud_sync_states_require_account_and_revision_consistency():
    envelope = _envelope()
    document = profile_envelope_to_document(envelope)
    document["sync_state"] = SyncState.CLEAN.value

    with pytest.raises(ProfileEnvelopeValidationError):
        validate_profile_envelope(document)

    cloud_envelope = _envelope(
        account_id=ACCOUNT_ID,
        remote_revision=3,
        sync_state=SyncState.CLEAN,
    )
    assert cloud_envelope.account_id == ACCOUNT_ID
    assert cloud_envelope.remote_revision == 3


def test_profile_envelope_builder_rejects_string_ids_instead_of_returning_untyped_ids():
    with pytest.raises(ProfileEnvelopeValidationError):
        _envelope(profile_id=str(PROFILE_ID))


def test_profile_envelope_parser_rejects_duplicate_json_keys():
    encoded = serialize_profile_envelope(_envelope())
    duplicate = encoded.replace(b'"envelope_version":1', b'"envelope_version":1,"envelope_version":1')

    with pytest.raises(ProfileEnvelopeValidationError):
        parse_profile_envelope(duplicate)


def test_profile_envelope_validation_does_not_mutate_caller_payload():
    payload = _payload()
    original = copy.deepcopy(payload)
    envelope = build_profile_envelope(
        payload,
        profile_id=PROFILE_ID,
        client_save_id=SAVE_ID,
        saved_at=SAVED_AT,
    )

    envelope.payload["metadata"]["added"] = "after-build"

    assert payload == original


def test_legacy_schema8_envelope_keeps_original_payload_and_digest():
    legacy_payload = copy.deepcopy(_payload())
    legacy_payload["schema_version"] = 8
    _remove_m4_state(legacy_payload)
    legacy_payload.pop("party")
    legacy_payload["player"].pop("signature_weapon")
    legacy_payload["player"].pop("advancement")
    legacy_payload["player"].pop("permanent_discovery_bonuses")
    legacy_payload["world"].pop("permanent_discovery_claims")
    legacy_payload["overworld"].pop("active_route_id")
    envelope_document = profile_envelope_to_document(_envelope())
    legacy_digest = hashlib.sha256(canonical_json_bytes(legacy_payload)).hexdigest()
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = legacy_digest

    restored = validate_profile_envelope(envelope_document)

    assert restored.payload == legacy_payload
    assert restored.payload_sha256 == legacy_digest


def test_legacy_schema8_payload_digest_is_checked_before_any_migration():
    legacy_payload = copy.deepcopy(_payload())
    legacy_payload["schema_version"] = 8
    _remove_m4_state(legacy_payload)
    legacy_payload.pop("party")
    legacy_payload["player"].pop("signature_weapon")
    legacy_payload["player"].pop("advancement")
    legacy_payload["player"].pop("permanent_discovery_bonuses")
    legacy_payload["world"].pop("permanent_discovery_claims")
    legacy_payload["overworld"].pop("active_route_id")
    envelope_document = profile_envelope_to_document(_envelope())
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = "0" * 64

    with pytest.raises(ProfileEnvelopeValidationError):
        validate_profile_envelope(envelope_document)


def test_legacy_schema9_envelope_keeps_original_payload_and_digest():
    legacy_payload = _legacy_schema9_payload()
    envelope_document = profile_envelope_to_document(_envelope())
    legacy_digest = hashlib.sha256(canonical_json_bytes(legacy_payload)).hexdigest()
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = legacy_digest

    restored = validate_profile_envelope(envelope_document)

    assert restored.payload == legacy_payload
    assert restored.payload_sha256 == legacy_digest


def test_schema14_profile_history_keeps_original_payload_and_digest():
    legacy_payload = copy.deepcopy(_payload())
    legacy_payload["schema_version"] = 14
    _remove_m4_state(legacy_payload)
    _remove_m65_state(legacy_payload)
    legacy_payload["player"].pop("advancement")
    legacy_payload["player"].pop("permanent_discovery_bonuses")
    legacy_payload["world"].pop("permanent_discovery_claims")
    envelope_document = profile_envelope_to_document(_envelope())
    legacy_digest = hashlib.sha256(canonical_json_bytes(legacy_payload)).hexdigest()
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = legacy_digest

    restored = validate_profile_envelope(envelope_document)

    assert restored.payload == legacy_payload
    assert restored.payload_sha256 == legacy_digest


def test_schema17_profile_history_keeps_original_payload_and_digest():
    legacy_payload = copy.deepcopy(_payload())
    legacy_payload["schema_version"] = 17
    _remove_m4_state(legacy_payload)
    _remove_m65_state(legacy_payload)
    envelope_document = profile_envelope_to_document(_envelope())
    legacy_digest = hashlib.sha256(canonical_json_bytes(legacy_payload)).hexdigest()
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = legacy_digest

    restored = validate_profile_envelope(envelope_document)

    assert restored.payload == legacy_payload
    assert restored.payload_sha256 == legacy_digest


def test_schema22_profile_history_keeps_original_payload_and_digest():
    legacy_payload = copy.deepcopy(_payload())
    legacy_payload["schema_version"] = 22
    remove_region_progression_state(legacy_payload)
    legacy_payload.pop("expedition")
    _remove_m65_state(legacy_payload)
    for field in (
        "floor_three_cleared",
        "floor_three_runs_started_after_clear",
        "floor_three_run_id",
        "floor_three_outing_xp_multiplier_percent",
    ):
        legacy_payload["party"].pop(field)
    envelope_document = profile_envelope_to_document(_envelope())
    legacy_digest = hashlib.sha256(canonical_json_bytes(legacy_payload)).hexdigest()
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = legacy_digest

    restored = validate_profile_envelope(envelope_document)

    assert restored.payload == legacy_payload
    assert restored.payload_sha256 == legacy_digest


def test_schema27_profile_history_keeps_original_payload_and_digest():
    legacy_payload = copy.deepcopy(_payload())
    legacy_payload["schema_version"] = 27
    remove_floor_five_run_state(legacy_payload)
    envelope_document = profile_envelope_to_document(_envelope())
    legacy_digest = hashlib.sha256(canonical_json_bytes(legacy_payload)).hexdigest()
    envelope_document["payload"] = legacy_payload
    envelope_document["payload_sha256"] = legacy_digest

    restored = validate_profile_envelope(envelope_document)

    assert restored.payload == legacy_payload
    assert restored.payload_sha256 == legacy_digest
