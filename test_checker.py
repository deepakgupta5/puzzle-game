import unittest
from dataclasses import replace
from checker.model import Model
from checker.search import solve, brute_force, Verdict


def line(horizon=12, faults=1):
    return Model((2, 1, 2), ((0, 1, 2), (0, 1, 2)),
                 ((0, 1, 2),), (1,), -1, -1, 0, faults, 2, horizon)


class CheckerTests(unittest.TestCase):
    def test_fault_after_pickup_retains_custody(self):
        model = line()
        states = model.outcomes(model.initial(), (0, 0))
        self.assertEqual(len(states), 2)
        self.assertEqual(states[1].locations, (-1, 0))
        self.assertEqual(states[1].carrying, (0,))
        self.assertEqual(states[1].remaining, (3,))
        self.assertEqual(states[1].faults, 0)

    def test_budget_returns_unproven(self):
        self.assertEqual(solve(line(), max_states=0).verdict, Verdict.UNPROVEN)

    def test_deadline_can_make_fault_unsafe(self):
        self.assertEqual(solve(line(4, 0)).verdict, Verdict.SAFE)
        self.assertEqual(solve(line(4, 1)).verdict, Verdict.UNSAFE)

    def test_small_grid_matches_reference(self):
        for horizon in range(1, 11):
            for faults in range(3):
                with self.subTest(horizon=horizon, faults=faults):
                    model = line(horizon, faults)
                    result = solve(model)
                    expected = Verdict.SAFE if brute_force(model) else Verdict.UNSAFE
                    self.assertEqual(result.verdict, expected)

    def test_policy_has_all_outcomes_winning(self):
        model = line()
        result = solve(model)
        self.assertEqual(result.verdict, Verdict.SAFE)
        pending = [model.initial()]
        visited = set()
        while pending:
            state = pending.pop()
            if state in visited or model.complete(state):
                continue
            visited.add(state)
            self.assertIn(state, result.policy)
            pending.extend(model.outcomes(state, result.policy[state]))

    def test_buffer_reservation_blocks_second_arm(self):
        model = replace(line(), reach=((0, 1, 2), (0, 1, 2)), durations=(1, 1), arm_until=())
        state = model.outcomes(model.initial(), (0, 0))[0]
        self.assertNotIn((1, 1), model.moves(state))

    def test_inspection_pass_and_fail(self):
        model = Model((1, 1, 1, 1), ((0, 1, 2, 1, 3),),
                      ((0, 1, 2, 3),), (1,), 1, 2, 1, 0, 2, 10)
        picked = model.outcomes(model.initial(), (0, 0))[0]
        outcomes = model.outcomes(picked, (-1, -1))
        self.assertEqual({s.steps[0] for s in outcomes}, {1, 3})
        self.assertEqual(solve(model).verdict, Verdict.SAFE)

class ReplayTests(unittest.TestCase):
    def test_every_reachable_edge(self):
        from checker.replay import check_step
        model = line()
        pending = [model.initial()]
        visited = set()
        edges = 0
        while pending:
            state = pending.pop()
            if state in visited:
                continue
            visited.add(state)
            for action in model.moves(state):
                for child in model.outcomes(state, action):
                    check_step(model, state, action, child)
                    pending.append(child)
                    edges += 1
        self.assertEqual(edges, 44)

    def test_rejects_invented_part_and_early_release(self):
        from checker.replay import check_step
        model = line()
        state = model.initial()
        child = model.outcomes(state, (0, 0))[0]
        with self.assertRaises(ValueError):
            check_step(model, state, (0, 0), replace(child, locations=(1, 0)))
        with self.assertRaises(ValueError):
            check_step(model, state, (0, 0), replace(child, remaining=(0,)))
