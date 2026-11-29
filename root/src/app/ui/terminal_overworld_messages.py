"""Shared terminal wording for overworld availability states."""


def merchant_blocked_message(reason):
    return {
        "tier_locked": "Tier gate locked",
        "insufficient_materials": "Not enough material",
        "maximum_progress": "Maximum progress",
    }.get(reason, "Unavailable")
