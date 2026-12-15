import unittest
from dataclasses import replace

from checker.certificate import verify
from checker.model import Model, WAIT
from checker.reference import transitions, exhaustive
from checker.replay import check_step
from checker.search import solve, Verdict


class BoundaryTests(unittest.TestCase):
    def simultaneous(self):
        return Model((2, 2, 1, 2), ((0, 1, 2, 1, 3),) * 2,
                     ((0, 1, 2, 3),) * 2, (1, 1),
                     1, 2, 1, 0, 1, 20)

    def test_simultaneous_arrivals_expand_all_four_inspections(self):
        model = self.simultaneous()
        first = model.outcomes(model.initial(), (0, 0))[0]
        both = model.outcomes(first, (1, 1))[0]
        worlds = model.outcomes(both, WAIT)
        self.assertEqual(len(worlds), 4)
        self.assertEqual({s.steps for s in worlds}, {(1, 1), (1, 3), (3, 1), (3, 3)})
        self.assertEqual(set(worlds), set(transitions(model, both)[WAIT]))
        for child in worlds:
            check_step(model, both, WAIT, child)

    def test_shared_fault_budget_cannot_fail_both_pickups(self):
        model = replace(self.simultaneous(), fault_limit=1)
        first_fault = model.outcomes(model.initial(), (0, 0))[1]
        second = model.outcomes(first_fault, (1, 1))
        self.assertEqual(len(second), 1)
        self.assertEqual(second[0].remaining, (2, 1))
        after_first_arrival = model.outcomes(second[0], WAIT)
        for state in after_first_arrival:
            self.assertEqual(state.carrying, (0, -1))
            self.assertEqual(state.locations[0], -1)
            check_step(model, second[0], WAIT, state)

    def test_all_worlds_policy_and_bruteforce(self):
        model = self.simultaneous()
        result = solve(model)
        self.assertEqual(result.verdict, Verdict.SAFE)
        self.assertTrue(exhaustive(model).safe)
        self.assertGreater(verify(model, model.initial(), result.policy, result.ranks)["edges"], 20)

    def test_completion_at_horizon_is_safe(self):
        model = Model((1, 1), ((0, 1),), ((0, 1),), (2,), -1, -1, 0, 0, 1, 2)
        self.assertEqual(solve(model).verdict, Verdict.SAFE)
        self.assertEqual(solve(replace(model, horizon=1)).verdict, Verdict.UNSAFE)

    def test_no_arms_is_unsafe_for_unfinished_work(self):
        model = Model((1, 1), ((0, 1),), (), (), -1, -1, 0, 0, 1, 20)
        self.assertEqual(solve(model).verdict, Verdict.UNSAFE)
        self.assertFalse(exhaustive(model).safe)

    def test_empty_batch_is_safe(self):
        model = Model((1,), (), (), (), -1, -1, 0, 0, 1, 0)
        self.assertEqual(solve(model).verdict, Verdict.SAFE)
        self.assertTrue(exhaustive(model).safe)

    def test_nonterminal_with_zero_time_budget_is_unproven(self):
        model = self.simultaneous()
        self.assertEqual(solve(model, seconds=0).verdict, Verdict.UNPROVEN)

    def test_full_equality_survives_hash_collisions(self):
        from unittest.mock import patch
        from checker.cases import last_slot
        from checker.model import State
        model, state = last_slot()
        expected = solve(model, state)
        with patch.object(State, "__hash__", return_value=0):
            actual = solve(model, state)
            self.assertEqual(actual.verdict, expected.verdict)
            self.assertEqual(actual.action_verdicts, expected.action_verdicts)
            verify(model, state, actual.policy, actual.ranks)

    def test_partial_graph_never_drops_adversarial_outcome(self):
        from checker.cases import last_slot
        model, state = last_slot()
        for budget in range(1, 85):
            with self.subTest(budget=budget):
                result = solve(model, state, max_states=budget)
                self.assertNotEqual(result.verdict, Verdict.UNSAFE)
                if result.verdict == Verdict.SAFE:
                    verify(model, state, result.policy, result.ranks)
                self.assertNotEqual(result.action_verdicts.get((0, 0)), Verdict.SAFE)
