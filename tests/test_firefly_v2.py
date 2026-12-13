"""Firefly v2 exact objective and nonfinite movement policy regressions."""
import json
import math
import unittest
from fractions import Fraction
from unittest.mock import patch

import numpy as np

from algorithms import firefly
from core.knapsack import Item, KnapsackProblem, SolutionResult
from core.numerical import CONTRACT_VERSION
from tests.numerical_oracle_v2 import Problem, evaluate


class TestFireflyV2(unittest.TestCase):
    def config(self, **overrides):
        fields = dict(population_size=2, max_iterations=1, alpha=0., gamma=0.,
                      time_limit_sec=30.)
        fields.update(overrides)
        return firefly.FireflyConfig(**fields)

    def check(self, problem, result, reason):
        p = Problem(tuple(i.value for i in problem.items),
                    tuple(i.weight for i in problem.items), problem.capacity)
        value, _, feasible = evaluate(p, result.binary_vector)
        self.assertTrue(feasible)
        self.assertTrue(result.is_feasible)
        self.assertEqual(result.objective_exact, value)
        self.assertEqual(result.contract_version, CONTRACT_VERSION)
        self.assertEqual(result.termination_reason, reason)
        self.assertFalse(result.optimality_proven)
        self.assertIsNone(result.proof_provenance)
        self.assertEqual(SolutionResult.from_dict(json.loads(json.dumps(
            result.to_dict(), allow_nan=False))), result)

    def test_reported_finite_config_movement_overflow(self):
        p = KnapsackProblem([Item(1., 1.)], 1.)
        with patch.object(firefly.np, "clip", wraps=np.clip) as clip:
            result = firefly.solve_firefly(p, self.config(beta0=1e308, seed=42))
        self.check(p, result, "numerical_failure")
        self.assertEqual(result.status, "feasible")
        self.assertEqual(result.binary_vector, [1])
        self.assertEqual(result.metrics["iterations"], 0)
        clip.assert_not_called()

    def test_nonfinite_initial_positions_never_reach_evaluation_or_repair(self):
        p = KnapsackProblem([Item(1., 1.)], 1.)
        for bad in (math.nan, math.inf, -math.inf):
            for prefix in ([], [np.ones(1)]):
                with self.subTest(bad=bad, prior_incumbent=bool(prefix)):
                    with (patch.object(firefly.np.random, "default_rng") as rng,
                          patch.object(firefly, "repair_solution") as repair,
                          patch.object(firefly, "evaluate_binary_solution_exact",
                                       wraps=firefly.evaluate_binary_solution_exact) as ev):
                        rng.return_value.uniform.side_effect = prefix + [np.array([bad])]
                        result = firefly.solve_firefly(p, self.config())
                    self.check(p, result, "numerical_failure")
                    self.assertEqual(result.binary_vector, [int(bool(prefix))])
                    self.assertEqual(ev.call_count, 2 + len(prefix))
                    repair.assert_not_called()

    def test_nonfinite_attraction_and_noise_stop_before_clip(self):
        p = KnapsackProblem([Item(1., 1.)], 1.)
        for bad in (math.nan, math.inf, -math.inf):
            for stage in ("attraction", "noise"):
                with self.subTest(bad=bad, stage=stage):
                    with (patch.object(firefly.np.random, "default_rng") as rng,
                          patch.object(firefly, "attractiveness", return_value=bad if stage == "attraction" else 1.),
                          patch.object(firefly.np, "clip", wraps=np.clip) as clip,
                          patch.object(firefly, "repair_solution") as repair,
                          patch.object(firefly, "evaluate_binary_solution_exact",
                                       wraps=firefly.evaluate_binary_solution_exact) as ev):
                        rng.return_value.uniform.side_effect = [np.array([-1.]), np.array([1.]), np.array([bad])]
                        result = firefly.solve_firefly(p, self.config())
                    self.check(p, result, "numerical_failure")
                    self.assertEqual(result.binary_vector, [1])
                    self.assertEqual(ev.call_count, 4)
                    clip.assert_not_called()
                    repair.assert_not_called()

    def test_addition_overflow_does_not_get_clipped(self):
        p = KnapsackProblem([Item(1., 1.)], 1.)
        with (patch.object(firefly.np.random, "default_rng") as rng,
              patch.object(firefly.np, "clip", wraps=np.clip) as clip):
            # Positive-only positions: use two items to create unequal brightness.
            p = KnapsackProblem([Item(1., 1.), Item(2., 1.)], 2.)
            rng.return_value.uniform.side_effect = [np.array([1e308, -1.]),
                                                    np.array([1.1e308, 1.]), np.zeros(2)]
            result = firefly.solve_firefly(p, self.config(beta0=10., coord_min=-1., coord_max=1.2e308))
        self.check(p, result, "numerical_failure")
        self.assertEqual(result.binary_vector, [1, 1])
        clip.assert_not_called()

    def test_exact_brightness_distinguishes_equal_float_projections(self):
        p = KnapsackProblem([Item(1e16, 1.), Item(1., 1.)], 2.)
        with (patch.object(firefly.np.random, "default_rng") as rng,
              patch.object(firefly.np, "clip", wraps=np.clip) as clip):
            rng.return_value.uniform.side_effect = [np.array([1., -1.]), np.ones(2), np.zeros(2)]
            result = firefly.solve_firefly(p, self.config())
        self.check(p, result, "max_iterations")
        self.assertEqual(clip.call_count, 1)
        self.assertEqual(result.objective_exact, Fraction(10**16 + 1))
        self.assertEqual(result.metrics["convergence_history_exact"],
                         [{"numerator": str(10**16 + 1), "denominator": "1"}])

    def test_out_of_range_brightness_still_orders_and_moves(self):
        p = KnapsackProblem([Item(1e308, 1.)] * 3, 3.)
        with (patch.object(firefly.np.random, "default_rng") as rng,
              patch.object(firefly.np, "clip", wraps=np.clip) as clip):
            rng.return_value.uniform.side_effect = [np.array([1., 1., -1.]), np.ones(3), np.zeros(3)]
            result = firefly.solve_firefly(p, self.config())
        self.check(p, result, "max_iterations")
        self.assertEqual(clip.call_count, 1)
        self.assertEqual(result.binary_vector, [1, 1, 1])
        self.assertEqual(result.objective_exact, 3 * Fraction(1e308))
        self.assertIsNone(result.total_value)
        self.assertEqual(result.metrics["convergence_history"], [None])

    def test_equal_exact_objective_keeps_first_incumbent(self):
        p = KnapsackProblem([Item(2., 1.)] * 2, 1.)
        with patch.object(firefly.np.random, "default_rng") as rng:
            rng.return_value.uniform.side_effect = [np.array([-1., 1.]), np.array([1., -1.])]
            result = firefly.solve_firefly(p, self.config())
        self.check(p, result, "max_iterations")
        self.assertEqual(result.binary_vector, [0, 1])

    def test_cancellation_preserves_initialization_incumbent(self):
        p = KnapsackProblem([Item(2., 1.)], 1.)
        with patch.object(firefly.np.random, "default_rng") as rng:
            rng.return_value.uniform.return_value = np.ones(1)
            result = firefly.solve_firefly(p, self.config(),
                                          stop_check=lambda: rng.return_value.uniform.call_count > 0)
        self.check(p, result, "cancelled")
        self.assertEqual(result.binary_vector, [1])
        self.assertEqual(result.status, "feasible")
