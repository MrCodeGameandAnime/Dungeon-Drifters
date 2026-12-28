import json
from pathlib import Path

import pytest

from tools.verify_playtest_signing import verify_signing


POLICY = json.loads((Path(__file__).resolve().parents[1] /
                     "native/platform/android-game/playtest-signing.json").read_text())


def manifest(signer, source="a" * 40):
    return {"schema": 1, "source_sha": source,
            "android_debug_certificate_sha256": signer}


def test_pinned_signer_and_exact_legacy_migration_are_allowed():
    candidate = manifest(POLICY["certificate_sha256"])
    verify_signing(POLICY, candidate)
    verify_signing(POLICY, candidate, manifest(POLICY["certificate_sha256"]))
    verify_signing(POLICY, candidate, manifest(
        POLICY["migration_from_certificate_sha256"], POLICY["migration_from_source_sha"]))


@pytest.mark.parametrize("candidate,previous", [
    (manifest("b" * 64), None),
    (manifest(POLICY["certificate_sha256"]), manifest("b" * 64)),
    (manifest(POLICY["certificate_sha256"]), manifest(POLICY["migration_from_certificate_sha256"])),
    (manifest("invalid"), None),
    (manifest(POLICY["certificate_sha256"]), {"schema": 1}),
])
def test_unexpected_or_incomplete_signing_evidence_is_rejected(candidate, previous):
    with pytest.raises(ValueError):
        verify_signing(POLICY, candidate, previous)
