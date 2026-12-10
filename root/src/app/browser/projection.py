"""Project authoritative presentation records into browser-safe JSON values."""

from enum import Enum

from app.content.catalog import DRIFTER_SPECS


_DRIFTER_SPRITE_URLS = {
    "branoc": "assets/drifters/branoc.png",
    "azhvielle": "assets/drifters/azhvielle.png",
    "zhaivra": "assets/drifters/zhaivra.png",
    "joruun": "assets/drifters/joruun.png",
}


def project(value):
    if isinstance(value, Enum):
        return value.value
    module = value.__class__.__module__
    if (
        module.startswith("app.presentation.")
        or module in {
            "app.combat.result",
            "app.combat.battle_operations",
            "app.combat.battle_results",
            "app.commands.battle",
            "app.commands.battle_intent",
        }
    ) and hasattr(value, "__dict__"):
        if module == "app.combat.battle_results":
            return {
                name: project(getattr(value, name))
                for name in value._field_names
            }
        return {name: project(item) for name, item in value.__dict__.items()}
    if isinstance(value, tuple):
        return [project(item) for item in value]
    if isinstance(value, list):
        return [project(item) for item in value]
    if isinstance(value, dict):
        return {project(key): project(item) for key, item in value.items()}
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    raise TypeError("unsupported browser projection value")


def drifter_roster():
    return [
        {
            "drifter_id": profile.drifter_id,
            "choice": profile.choice,
            "short_name": profile.short_name,
            "archetype_name": profile.archetype_name,
            "combat_role": profile.combat_role,
            "selection_summary": profile.selection_summary,
            "sprite_url": _DRIFTER_SPRITE_URLS[profile.drifter_id],
        }
        for profile in DRIFTER_SPECS
    ]
