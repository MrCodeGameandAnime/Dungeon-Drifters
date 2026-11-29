"""Shared, side-effect-free validation primitives for save documents."""

from app.snapshot import validate_plain_value


class SaveStateValidationError(ValueError):
    """Raised when a disk save cannot be trusted or reconstructed."""


def _validate_plain_document(document):
    try:
        validate_plain_value(document, "save")
    except (TypeError, ValueError) as error:
        raise SaveStateValidationError(str(error)) from error
    _require_mapping(document, "save")


def _require_mapping(value, path):
    if not isinstance(value, dict):
        raise SaveStateValidationError(f"{path} must be an object")


def _require_exact_keys(value, expected, path):
    if set(value) != expected:
        raise SaveStateValidationError(f"{path} has an invalid shape")


def _require_int(value, path):
    if isinstance(value, bool) or not isinstance(value, int):
        raise SaveStateValidationError(f"{path} must be an integer")


def _require_int_min(value, minimum, path):
    _require_int(value, path)
    if value < minimum:
        raise SaveStateValidationError(f"{path} is below its minimum")


def _require_int_range(value, minimum, maximum, path):
    _require_int(value, path)
    if value < minimum or value > maximum:
        raise SaveStateValidationError(f"{path} is outside its allowed range")


def _validate_unique_string_list(value, path):
    if not isinstance(value, list):
        raise SaveStateValidationError(f"{path} must be a list")
    if any(not isinstance(item, str) for item in value):
        raise SaveStateValidationError(f"{path} must contain strings")
    if len(value) != len(set(value)):
        raise SaveStateValidationError(f"{path} must not contain duplicates")
