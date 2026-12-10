"""Shared validation for persisted integer and item-stack values."""


def nonnegative_int(name, value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value < 0:
        raise ValueError(f"{name} must not be negative")
    return value


def positive_int(name, value):
    value = nonnegative_int(name, value)
    if value == 0:
        raise ValueError(f"{name} must be positive")
    return value


def item_stacks(items):
    if not isinstance(items, dict):
        raise TypeError("items must be a mapping of item IDs to quantities")
    normalized = {}
    for item_id, quantity in items.items():
        if not isinstance(item_id, str) or not item_id:
            raise ValueError("item IDs must be non-empty strings")
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise TypeError("item quantities must be integers")
        if quantity <= 0:
            raise ValueError("item quantities must be positive")
        normalized[item_id] = quantity
    return normalized


__all__ = ["item_stacks", "nonnegative_int", "positive_int"]
