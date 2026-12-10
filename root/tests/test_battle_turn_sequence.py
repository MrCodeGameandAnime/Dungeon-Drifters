from app.combat.battle_turn_sequence import BattleTurnSequence


class PickRng:
    def __init__(self, pick="first"):
        self.pick = pick

    def choice(self, values):
        return values[0] if self.pick == "first" else values[-1]


class Combatant:
    def __init__(self, name, dexterity, *, alive=True):
        self.name = name
        self.dexterity = dexterity
        self.alive = alive

    def effective_stat(self, name):
        assert name == "dexterity"
        return self.dexterity

    def is_alive(self):
        return self.alive


def test_turn_sequence_orders_by_dexterity_and_uses_injected_tie_breaker():
    fast = Combatant("fast", 12)
    first_tie = Combatant("first_tie", 8)
    last_tie = Combatant("last_tie", 8)
    slow = Combatant("slow", 4)
    sequence = BattleTurnSequence(PickRng("last"))

    ordered = sequence.start_round((fast, first_tie, last_tie, slow))

    assert ordered == (fast, last_tie, first_tie, slow)
    assert sequence.current_actor is fast


def test_turn_sequence_reranks_only_unacted_combatants_after_dexterity_change():
    acted = Combatant("acted", 12)
    companion = Combatant("companion", 8)
    enemy = Combatant("enemy", 6)
    sequence = BattleTurnSequence(PickRng())
    all_combatants = (acted, companion, enemy)

    sequence.start_round(all_combatants)
    acted.alive = False
    companion.dexterity = 4
    enemy.dexterity = 10

    remaining = sequence.consume_turn(acted, all_combatants)

    assert remaining == (enemy, companion)
    assert sequence.current_actor is enemy


def test_dead_combatants_are_excluded_from_a_new_round():
    living = Combatant("living", 5)
    fallen = Combatant("fallen", 20, alive=False)
    sequence = BattleTurnSequence(PickRng())

    assert sequence.start_round((fallen, living)) == (living,)
