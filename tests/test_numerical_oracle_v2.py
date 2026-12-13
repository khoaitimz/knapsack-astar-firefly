"""Contract-v2 fixtures and proof checks, independent of production solvers.

Admissibility expectations come from exhaustive binary completions, not the
fractional relaxation under test. No current-production-v2 compliance is claimed.
"""
import heapq
import itertools
import unittest
from fractions import Fraction

from tests.numerical_oracle_v2 import (
    OPEN_DECISIONS, Problem, completions, evaluate, exact64, exhaustive,
    fractional_bound, power2, proof_condition, termination_reason,
)


MIN_SUBNORMAL = float.fromhex("0x0.0000000000001p-1022")
MAX_FINITE = float.fromhex("0x1.fffffffffffffp+1023")


def fixtures():
    return (
        Problem((0., 2., 4.), (1., 1., 2.), 2.),  # zero/equal density
        Problem((2., 2., 0.), (1., 1., 1.), 1.),  # multiple optima
        Problem((1e16, 1., 1.), (1., 1., 1.), 3.),
        Problem((1e308, 1e308, 9e307), (1., 1., 1.), 2.),
        Problem((MIN_SUBNORMAL, 2 * MIN_SUBNORMAL), (MIN_SUBNORMAL, MIN_SUBNORMAL), MIN_SUBNORMAL),
        Problem((MAX_FINITE, MAX_FINITE), (MAX_FINITE, MAX_FINITE), MAX_FINITE),
        Problem((4.4, 5.9, 4.3), (1.2, .7, 1.9), 3.8),
        Problem((1., 2.), (1., 2. ** -53), 1.),
        Problem((1., 2.), (float.fromhex("0x1.0000000000001p+0"), 2. ** -53),
                float.fromhex("0x1.0000000000001p+0")),
    )


class TestExhaustiveV2(unittest.TestCase):
    def test_two_overflow_items_are_both_selected(self):
        p = Problem((1e308, 1e308), (1., 1.), 2.)
        result = exhaustive(p)
        self.assertEqual(result.optimum, 2 * exact64(1e308))
        self.assertEqual(result.optimal_vectors, ((1, 1),))
        self.assertEqual(result.feasible_count, 4)
        self.assertGreater(result.optimum, exact64(MAX_FINITE))

    def test_distinct_overflow_objectives_not_equal(self):
        p = Problem((1e308, 1e308, 9e307), (1., 1., 1.), 2.)
        better, _, _ = evaluate(p, (1, 1, 0))
        lesser, _, _ = evaluate(p, (1, 0, 1))
        self.assertGreater(lesser, exact64(MAX_FINITE))
        self.assertGreater(better, lesser)
        self.assertEqual(exhaustive(p).optimal_vectors, ((1, 1, 0),))

    def test_large_plus_small_and_equal_projection(self):
        p = Problem((1e16, 1., 1.), (1., 1., 1.), 3.)
        self.assertEqual(exhaustive(p).optimum, Fraction(10000000000000002))
        single, _, _ = evaluate(p, (1, 0, 0))
        with_small, _, _ = evaluate(p, (1, 1, 0))
        self.assertGreater(with_small, single)

    def test_overflow_does_not_decide_feasibility(self):
        for capacity, expected in ((1., False), (2., True)):
            with self.subTest(capacity=capacity):
                p = Problem((1e308, 1e308), (1., 1.), capacity)
                value, weight, feasible = evaluate(p, (1, 1))
                self.assertGreater(value, exact64(MAX_FINITE))
                self.assertEqual(weight, 2)
                self.assertEqual(feasible, expected)
        p = Problem((1., 1.), (MAX_FINITE, MAX_FINITE), MAX_FINITE)
        self.assertFalse(evaluate(p, (1, 1))[2])

    def test_all_optima_including_zero_value_choices(self):
        p = Problem((2., 2., 0.), (1., 1., 1.), 2.)
        self.assertEqual(exhaustive(p).optimal_vectors, ((1, 1, 0),))
        p = Problem((2., 2., 0.), (1., 1., 1.), 1.)
        self.assertEqual(exhaustive(p).optimal_vectors, ((0, 1, 0), (1, 0, 0)))
        p = Problem((0., 0.), (1., 1.), 2.)
        self.assertEqual(len(exhaustive(p).optimal_vectors), 4)

    def test_capacity_midpoint_parity_and_envelope_non_equivalence(self):
        even = 1.
        odd = float.fromhex("0x1.0000000000001p+0")
        for capacity, expected in ((even, True), (odd, False)):
            with self.subTest(capacity=capacity):
                p = Problem((1., 1.), (capacity, 2. ** -53), capacity)
                _, weight, feasible = evaluate(p, (1, 1))
                self.assertEqual(weight, p.envelope)
                self.assertEqual(feasible, expected)
                for extra, accepted in ((2. ** -55, True), (3 * 2. ** -54, False)):
                    q = Problem((1., 1.), (capacity, extra), capacity)
                    self.assertEqual(evaluate(q, (1, 1))[2], accepted)
        maximum = Problem((1., 1.), (MAX_FINITE, 2. ** 970), MAX_FINITE)
        _, weight, feasible = evaluate(maximum, (1, 1))
        self.assertEqual(weight, maximum.envelope)
        self.assertFalse(feasible)

    def test_power_of_two_uses_upper_spacing(self):
        p = Problem((1.,), (1.,), 1.)
        self.assertEqual(p.envelope, 1 + power2(-53))
        self.assertNotEqual(p.envelope, 1 + power2(-54))
        p = Problem((1.,), (MIN_SUBNORMAL,), MIN_SUBNORMAL)
        self.assertEqual(p.envelope, 3 * power2(-1075))

    def test_feasible_vectors_satisfy_envelope(self):
        for p in fixtures():
            with self.subTest(problem=p):
                for _, _, weight in completions(p):
                    self.assertLessEqual(weight, p.envelope)


class TestProofConditionsV2(unittest.TestCase):
    def test_bounds_cover_every_feasible_completion(self):
        for p in fixtures():
            for length in range(len(p.values) + 1):
                for prefix in itertools.product((0, 1), repeat=length):
                    with self.subTest(problem=p, prefix=prefix):
                        bound = fractional_bound(p, prefix)
                        possible = list(completions(p, prefix))
                        if bound is None:
                            self.assertEqual(possible, [])
                            continue
                        self.assertGreaterEqual(bound.g, 0)
                        self.assertGreaterEqual(bound.h, 0)
                        self.assertEqual(bound.f, bound.g + bound.h)
                        self.assertEqual(bound.f, sum(map(exact64, p.values), Fraction()) - bound.upper)
                        skipped = sum((exact64(p.values[i]) for i, bit in enumerate(prefix) if not bit), Fraction())
                        self.assertEqual(bound.g, skipped)
                        for _, value, _ in possible:
                            self.assertLessEqual(value, bound.upper)
                        if length == len(p.values):
                            self.assertEqual(bound.h, 0)

    def test_heap_order_and_pruning_equality(self):
        for p in fixtures():
            states = []
            for prefix in itertools.product((0, 1), repeat=1):
                b = fractional_bound(p, prefix)
                if b is not None:
                    states.append(b)
            heap = [(b.f, index, b.upper) for index, b in enumerate(states)]
            heapq.heapify(heap)
            uppers = [heapq.heappop(heap)[2] for _ in range(len(heap))]
            self.assertEqual(uppers, sorted((b.upper for b in states), reverse=True))
        self.assertEqual(proof_condition((Fraction(7), Fraction(6)), Fraction(7)), "bound_closed")
        self.assertIsNone(proof_condition((Fraction(7),), Fraction(6)))

    def test_fractional_gain_hand_calculated(self):
        p = Problem((6., 4.), (2., 2.), 2.)
        # Envelope 2 + 2^-52: first item full, second fractional.
        self.assertEqual(fractional_bound(p).upper, 6 + power2(-51))
        self.assertIsNone(fractional_bound(Problem((1.,), (2.,), 1.), (1,)))
        leaf = fractional_bound(Problem((3.,), (1.,), 1.), (1,))
        self.assertEqual((leaf.upper, leaf.g, leaf.h, leaf.f), (3, 0, 0, 0))

    def test_termination_does_not_infer_proof_from_budget(self):
        self.assertEqual(termination_reason((), 2), "frontier_exhausted")
        self.assertEqual(termination_reason((2, 1), 2), "bound_closed")
        self.assertEqual(termination_reason((3,), 2, True), "resource_limit")
        self.assertEqual(termination_reason((3,), 2), "continue")
        self.assertIsNone(proof_condition((3,), 2))
        self.assertEqual(termination_reason((2,), 2, True), "bound_closed")
        self.assertEqual(termination_reason((), 2, True), "frontier_exhausted")

    def test_firefly_nonfinite_policy_remains_open(self):
        # A tracked open decision, not an expected behavior for NaN/overflow.
        self.assertIn("Firefly nonfinite movement policy", OPEN_DECISIONS)


if __name__ == "__main__":
    unittest.main()
