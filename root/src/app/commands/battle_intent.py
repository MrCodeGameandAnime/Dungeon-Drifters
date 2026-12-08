"""Complete, navigation-independent combat intent commands."""

from enum import StrEnum


class BattleIntentAction(StrEnum):
    MOVE = "move"
    HEAL = "heal"
    DEFEND = "defend"
    POTION = "potion"
    ESCAPE = "escape"
    INVENTORY = "inventory"


class _ImmutableValue:
    __slots__ = ()
    _field_names = ()

    def __setattr__(self, name, value):
        raise AttributeError("combat operation values are immutable")

    def __delattr__(self, name):
        raise AttributeError("combat operation values are immutable")

    def __eq__(self, other):
        if type(self) is not type(other):
            return NotImplemented
        return all(
            getattr(self, name) == getattr(other, name)
            for name in self._field_names
        )

    def __hash__(self):
        return hash(tuple(getattr(self, name) for name in self._field_names))

    def __repr__(self):
        values = ", ".join(
            "%s=%r" % (name, getattr(self, name))
            for name in self._field_names
        )
        return "%s(%s)" % (type(self).__name__, values)

    def _initialize(self, values):
        for name, value in zip(self._field_names, values):
            object.__setattr__(self, name, value)
        self.__post_init__()


class BattleIntent(_ImmutableValue):
    """One complete, revision-bound player action for a battle instance."""

    _field_names = (
        "battle_id",
        "expected_revision",
        "actor_instance_id",
        "action",
        "move_key",
        "target_instance_id",
        "item_id",
        "inventory_action_id",
    )

    battle_id: str
    expected_revision: int
    actor_instance_id: str
    action: BattleIntentAction
    move_key: str | None
    target_instance_id: str | None
    item_id: str | None
    inventory_action_id: str | None

    def __init__(
        self,
        battle_id,
        expected_revision,
        actor_instance_id,
        action,
        move_key=None,
        target_instance_id=None,
        item_id=None,
        inventory_action_id=None,
    ):
        self._initialize(
            (
                battle_id,
                expected_revision,
                actor_instance_id,
                action,
                move_key,
                target_instance_id,
                item_id,
                inventory_action_id,
            )
        )

    def __post_init__(self):
        _validate_nonempty_string("battle_id", self.battle_id)
        if (
            isinstance(self.expected_revision, bool)
            or not isinstance(self.expected_revision, int)
        ):
            raise TypeError("expected_revision must be an integer")
        if self.expected_revision < 0:
            raise ValueError("expected_revision must not be negative")
        _validate_nonempty_string("actor_instance_id", self.actor_instance_id)
        try:
            action = BattleIntentAction(self.action)
        except (TypeError, ValueError) as error:
            raise ValueError(f"invalid battle intent action: {self.action!r}") from error
        object.__setattr__(self, "action", action)
        for name in (
            "move_key",
            "target_instance_id",
            "item_id",
            "inventory_action_id",
        ):
            value = getattr(self, name)
            if value is not None:
                _validate_nonempty_string(name, value)

        if action is BattleIntentAction.MOVE:
            if self.move_key is None or self.target_instance_id is None:
                raise ValueError("move intents require a move and exact target")
            if self.item_id is not None or self.inventory_action_id is not None:
                raise ValueError("move intents cannot contain item actions")
        elif action is BattleIntentAction.POTION:
            if self.item_id not in {"healing_potion", "mana_potion"}:
                raise ValueError("potion intents require a supported potion identity")
            if self.target_instance_id is None:
                raise ValueError("potion intents require an exact target")
            if self.move_key is not None or self.inventory_action_id is not None:
                raise ValueError("potion intents cannot contain other actions")
        elif action is BattleIntentAction.INVENTORY:
            if self.inventory_action_id is None:
                raise ValueError("inventory intents require an authored action ID")
            if any(
                value is not None
                for value in (self.move_key, self.target_instance_id, self.item_id)
            ):
                raise ValueError("inventory intents cannot contain other actions")
        elif any(
            value is not None
            for value in (
                self.move_key,
                self.target_instance_id,
                self.item_id,
                self.inventory_action_id,
            )
        ):
            raise ValueError(f"{action.value} intents do not accept extra fields")


def _validate_nonempty_string(name, value):
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value.strip():
        raise ValueError(f"{name} must not be empty")
