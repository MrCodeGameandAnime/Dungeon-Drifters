"""Turn ordering and dexterity re-ranking for multi-combatant encounters."""


class BattleTurnSequence:
    def __init__(self, rng):
        if not callable(getattr(rng, "choice", None)):
            raise TypeError("rng must provide choice")
        self._rng = rng
        self._actors = []
        self._dexterity_snapshot = {}

    @property
    def actors(self):
        return tuple(self._actors)

    @property
    def current_actor(self):
        return self._actors[0] if self._actors else None

    @property
    def has_turns(self):
        return bool(self._actors)

    def start_round(self, combatants):
        combatants = tuple(combatants)
        self._actors = self._ordered_by_dexterity(
            actor for actor in combatants if actor.is_alive()
        )
        self._dexterity_snapshot = {
            id(actor): self._effective_dexterity(actor)
            for actor in combatants
        }
        return self.actors

    def consume_turn(self, actor, combatants):
        combatants = tuple(combatants)
        if self._actors and self._actors[0] is actor:
            self._actors.pop(0)
        else:
            self._actors = [current for current in self._actors if current is not actor]

        current_snapshot = {
            id(combatant): self._effective_dexterity(combatant)
            for combatant in combatants
        }
        remaining = tuple(combatant for combatant in self._actors if combatant.is_alive())
        dexterity_changed = any(
            self._dexterity_snapshot.get(id(combatant))
            != current_snapshot[id(combatant)]
            for combatant in remaining
        )
        if dexterity_changed:
            self._actors = self._ordered_by_dexterity(remaining)
        else:
            self._actors = list(remaining)
        self._dexterity_snapshot = current_snapshot
        return self.actors

    def _ordered_by_dexterity(self, combatants):
        groups = {}
        for actor in combatants:
            groups.setdefault(self._effective_dexterity(actor), []).append(actor)
        ordered = []
        for dexterity in sorted(groups, reverse=True):
            tied = groups[dexterity]
            while tied:
                actor = self._rng.choice(tuple(tied))
                tied.remove(actor)
                ordered.append(actor)
        return ordered

    @staticmethod
    def _effective_dexterity(combatant):
        return combatant.effective_stat("dexterity")
