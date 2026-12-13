"""Production A* v2 vs TASK 24B integer/exhaustive oracle."""
import heapq
import itertools
import json
import random
import unittest
from fractions import Fraction
from unittest.mock import patch

from algorithms import astar
from core.knapsack import Item, KnapsackProblem, SolutionResult
from core.numerical import CONTRACT_VERSION
from tests.numerical_oracle_v2 import Problem, completions, exact64, exhaustive
from tests.test_numerical_oracle_v2 import fixtures


def production_problem(p):
    return KnapsackProblem([Item(v, w) for v, w in zip(p.values, p.weights)], p.capacity)


class TestAStarV2(unittest.TestCase):
    def assert_matches_oracle(self, p):
        oracle = exhaustive(p)
        result = astar.solve_astar(production_problem(p), time_limit_sec=30)
        self.assertEqual(result.status, "optimal")
        self.assertTrue(result.optimality_proven)
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.contract_version, CONTRACT_VERSION)
        self.assertIn(result.termination_reason, ("bound_closed", "frontier_exhausted"))
        self.assertEqual(result.objective_exact, oracle.optimum)
        self.assertIn(tuple(result.binary_vector), oracle.optimal_vectors)
        restored = SolutionResult.from_dict(json.loads(json.dumps(result.to_dict(), allow_nan=False)))
        self.assertEqual(restored, result)
        return result

    def test_differential_fixtures(self):
        extra = (
            Problem((1e308, 1e308), (1., 1.), 2.),
            Problem((1e16, .9, .6, .6), (1., 1., .9, .9), 2.8),
            Problem((1e16, 1., 1.), (1., 1., 1.), 2.),
            Problem((1e308, 1e308), (1., 1.), 1.),
        )
        for p in fixtures() + extra:
            with self.subTest(problem=p):
                self.assert_matches_oracle(p)

    def test_random_exhaustive_differential(self):
        rng = random.Random(2405)
        for n in range(1, 9):
            for trial in range(10):
                values = tuple(float(rng.randrange(0, 30)) for _ in range(n))
                weights = tuple(float(rng.randrange(1, 16)) for _ in range(n))
                p = Problem(values, weights, float(rng.randrange(1, 35)))
                with self.subTest(n=n, trial=trial):
                    self.assert_matches_oracle(p)
        # Widely separated exponents exercise exact comparisons, not just integers.
        for trial in range(30):
            values = tuple(float.fromhex(f"0x1.{rng.randrange(16):x}p{rng.randrange(-1070, 1000)}") for _ in range(5))
            weights = tuple(rng.choice((.1, .2, .3, .7, 1.)) for _ in range(5))
            with self.subTest(mixed_trial=trial):
                self.assert_matches_oracle(Problem(values, weights, rng.choice((.6, 1., 1.5))))

    def test_c02_exact_overflow_result(self):
        result = self.assert_matches_oracle(Problem((1e308, 1e308), (1., 1.), 2.))
        self.assertEqual(result.binary_vector, [1, 1])
        self.assertEqual(result.objective_exact, 2 * exact64(1e308))
        self.assertIsNone(result.total_value)
        self.assertEqual(result.objective_range, "out_of_range")
        self.assertIsNone(result.metrics["initial_incumbent_value"])

    def test_production_bounds_against_all_completions(self):
        for p in fixtures():
            values = tuple(map(exact64, p.values))
            weights = tuple(map(exact64, p.weights))
            order = tuple(sorted(range(len(values)), key=lambda i: values[i] / weights[i], reverse=True))
            envelope = astar._capacity_envelope(p.capacity)
            self.assertEqual(envelope, p.envelope)
            # Reorder fixture for oracle prefixes to match the production state.
            ordered = Problem(tuple(p.values[i] for i in order), tuple(p.weights[i] for i in order), p.capacity)
            for level in range(len(values) + 1):
                for prefix in itertools.product((0, 1), repeat=level):
                    with self.subTest(problem=p, prefix=prefix):
                        partial_v = sum((values[order[i]] for i, b in enumerate(prefix) if b), Fraction())
                        partial_w = sum((weights[order[i]] for i, b in enumerate(prefix) if b), Fraction())
                        possible = list(completions(ordered, prefix))
                        if partial_w > envelope:
                            self.assertEqual(possible, [])
                            continue
                        gain = astar._fractional_gain(values, weights, order, level, envelope - partial_w)
                        upper = partial_v + gain
                        suffix = sum((values[i] for i in order[level:]), Fraction())
                        all_value = sum(values, Fraction())
                        g, h = all_value - partial_v - suffix, suffix - gain
                        state = astar._AStarState(level, partial_w, partial_v, 0, g, h, upper)
                        self.assertEqual(state.f_cost, all_value - upper)
                        self.assertGreaterEqual(h, 0)
                        for _, objective, _ in possible:
                            self.assertLessEqual(objective, upper)

    def test_heap_priorities_exact_and_identity_holds(self):
        p = production_problem(Problem((24., 13., 23., 15.), (12., 7., 11., 8.), 20.))
        original = heapq.heappush
        pushed = []
        def checked(queue, entry):
            key, sequence, state = entry
            self.assertIs(type(key), Fraction)
            self.assertEqual(key, Fraction(75) - state.upper_bound)
            pushed.append(state)
            return original(queue, entry)
        with patch.object(astar.heapq, "heappush", side_effect=checked):
            result = astar.solve_astar(p)
        self.assertTrue(pushed)
        self.assertTrue(result.optimality_proven)

    def test_ties_and_equality_closure(self):
        p = Problem((2., 2., 0.), (1., 1., 1.), 1.)
        first = self.assert_matches_oracle(p)
        self.assertEqual(first.binary_vector, [1, 0, 0])
        self.assertEqual(astar.solve_astar(production_problem(p)).binary_vector, first.binary_vector)
        zero = astar.solve_astar(KnapsackProblem([Item(0, 1)], 1), max_expanded_nodes=1)
        self.assertEqual(zero.termination_reason, "bound_closed")
        self.assertEqual(zero.metrics["expanded_nodes"], 0)
        self.assertGreater(zero.metrics["pruned_nodes"], 0)
        leaf = astar.solve_astar(KnapsackProblem([Item(1, 2)], 1), max_expanded_nodes=1)
        self.assertEqual(leaf.termination_reason, "frontier_exhausted")
        self.assertTrue(leaf.optimality_proven)

    def test_time_and_node_limits_unproven(self):
        p = KnapsackProblem([Item(24, 12), Item(13, 7), Item(23, 11), Item(15, 8)], 20)
        limited = astar.solve_astar(p, max_expanded_nodes=1)
        self.assertEqual((limited.status, limited.termination_reason), ("max_expanded", "node_limit"))
        self.assertFalse(limited.optimality_proven)
        self.assertIsNone(limited.proof_provenance)
        with patch.object(astar.time, "perf_counter", side_effect=[0.] + [2.] * 30):
            timed = astar.solve_astar(p, time_limit_sec=1)
        self.assertEqual((timed.status, timed.termination_reason), ("time_limit", "time_limit"))
        self.assertFalse(timed.optimality_proven)

    def test_cancellation_before_work_and_during_search(self):
        p = KnapsackProblem([Item(24, 12), Item(13, 7), Item(23, 11), Item(15, 8)], 20)
        early = astar.solve_astar(p, stop_check=lambda: True)
        self.assertEqual((early.status, early.termination_reason), ("feasible", "cancelled"))
        self.assertFalse(early.optimality_proven)
        interrupted = False
        original = astar._fractional_gain
        def interrupt_on_child(*args):
            nonlocal interrupted
            if args[3] > 0:
                interrupted = True
            return original(*args)
        with patch.object(astar, "_fractional_gain", side_effect=interrupt_on_child):
            late = astar.solve_astar(p, stop_check=lambda: interrupted)
        self.assertEqual(late.termination_reason, "cancelled")
        self.assertEqual(late.total_value, 38.)
        self.assertFalse(late.optimality_proven)

    def test_closure_precedes_coincident_limit(self):
        interrupted = False
        original = astar._fractional_gain
        def interrupt_at_root(*args):
            nonlocal interrupted
            interrupted = True
            return original(*args)
        # Zero objective establishes U=L exactly even if cancellation arrives.
        with patch.object(astar, "_fractional_gain", side_effect=interrupt_at_root):
            result = astar.solve_astar(KnapsackProblem([Item(0, 1)], 1), stop_check=lambda: interrupted)
        self.assertEqual(result.termination_reason, "bound_closed")
        self.assertTrue(result.optimality_proven)

    def test_numerical_failure_never_claims_proof(self):
        p = KnapsackProblem([Item(2, 1)], 1)
        with patch.object(astar, "_fractional_gain", side_effect=ArithmeticError("injected")):
            result = astar.solve_astar(p)
        self.assertEqual((result.status, result.termination_reason), ("feasible", "numerical_failure"))
        self.assertEqual(result.total_value, 2.)
        self.assertFalse(result.optimality_proven)
        self.assertIsNone(result.proof_provenance)


if __name__ == "__main__":
    unittest.main()
