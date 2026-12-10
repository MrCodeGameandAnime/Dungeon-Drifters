"""Canonical resolution for authored Drifter profile identities."""

from app.content.catalog import get_drifter_spec


def canonical_drifter_id(profile):
    if profile is None:
        raise ValueError("party members require canonical Drifter profiles")
    try:
        drifter_id = profile.drifter_id
        spec = get_drifter_spec(drifter_id)
    except (AttributeError, ValueError) as error:
        raise ValueError(
            "party members require canonical Drifter profiles"
        ) from error
    if profile is not spec:
        raise ValueError("party members require canonical Drifter profiles")
    return spec.drifter_id
