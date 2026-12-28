"""Enforce the pinned Android playtest signer and its one-time migration."""

import argparse
import json
from pathlib import Path
import re


def _digest(document, key, length):
    value = document.get(key)
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise ValueError(f"Invalid {key}")
    return value


def verify_signing(policy, candidate, previous=None):
    if policy.get("schema") != 1 or candidate.get("schema") != 1:
        raise ValueError("Unsupported signing policy or manifest")
    expected = _digest(policy, "certificate_sha256", 64)
    legacy = _digest(policy, "migration_from_certificate_sha256", 64)
    legacy_source = _digest(policy, "migration_from_source_sha", 40)
    if expected == legacy:
        raise ValueError("Migration signer must differ from the pinned signer")
    _digest(candidate, "source_sha", 40)
    if _digest(candidate, "android_debug_certificate_sha256", 64) != expected:
        raise ValueError("Candidate does not use the pinned playtest signer")
    if previous is None:
        return
    if previous.get("schema") != 1:
        raise ValueError("Unsupported previous manifest")
    old_signer = _digest(previous, "android_debug_certificate_sha256", 64)
    old_source = _digest(previous, "source_sha", 40)
    if old_signer != expected and (old_signer != legacy or old_source != legacy_source):
        raise ValueError("Previous release has an unapproved signing identity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    try:
        def read(path):
            return json.loads(path.read_text(encoding="utf-8-sig"))

        verify_signing(read(args.policy), read(args.candidate),
                       read(args.previous) if args.previous else None)
    except (OSError, ValueError, TypeError, AttributeError) as error:
        parser.exit(1, f"Playtest signing rejected: {error}\n")
    print("PLAYTEST_SIGNING|PASS")


if __name__ == "__main__":
    main()
