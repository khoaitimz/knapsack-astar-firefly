"""Tests for Firefly Algorithm interface and configuration compliance.

Responsible member: TV3
"""

from __future__ import annotations

import math
from fractions import Fraction
import sys
import unittest
from unittest.mock import patch

import numpy as np

from decimal import Decimal, localcontext

from algorithms.firefly import (
    FireflyConfig,
    attractiveness,
    gamma_times_r_squared,
    solve_firefly,
)
from core.evaluation import evaluate_binary_solution, repair_solution
from core.knapsack import Item, KnapsackProblem, SolutionResult


class TestFireflyConfig(unittest.TestCase):
    """Verifies boundary checks and parameter validation in FireflyConfig."""

    def test_default_config(self) -> None:
        cfg = FireflyConfig()
        self.assertEqual(cfg.population_size, 20)
        self.assertEqual(cfg.max_iterations, 100)
        self.assertEqual(cfg.alpha, 0.5)
        self.assertEqual(cfg.alpha_decay, 0.98)
        self.assertEqual(cfg.beta0, 1.0)
        self.assertEqual(cfg.gamma, 1.0)
        self.assertEqual(cfg.coord_min, -6.0)
        self.assertEqual(cfg.coord_max, 6.0)
        self.assertEqual(cfg.time_limit_sec, 5.0)
        self.assertEqual(cfg.seed, 42)

    def test_invalid_parameters_raise(self) -> None:
        invalid_settings = (
            {"population_size": 1},
            {"population_size": 2.5},
            {"max_iterations": 0},
            {"max_iterations": 1.5},
            {"alpha": -0.1},
            {"alpha": float("inf")},
            {"alpha_decay": 0.0},
            {"alpha_decay": 1.1},
            {"beta0": -0.1},
            {"gamma": -0.1},
            {"gamma": float("inf")},
            {"coord_min": 5.0, "coord_max": 2.0},
            {"coord_min": 0.0, "coord_max": 0.0},
            {"coord_max": float("nan")},
            {"time_limit_sec": 0.0},
            {"time_limit_sec": float("inf")},
            {"seed": 0.5},
            {"seed": True},
            {"max_iterations": True},
            {"population_size": True},
            {"alpha": True},
            {"time_limit_sec": True},
        )
        for settings in invalid_settings:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                FireflyConfig(**settings)


class TestFireflyInterface(unittest.TestCase):
    """Verifies solve_firefly signature and contract compliance."""

    def setUp(self) -> None:
        self.problem = KnapsackProblem(
            items=[
                Item(value=10.0, weight=5.0, id="i1"),
                Item(value=15.0, weight=7.0, id="i2"),
            ],
            capacity=10.0,
            name="firefly_test_instance",
        )

    def test_invalid_problem_or_config_raise_value_error(self) -> None:
        for problem in (None, {}, "problem"):
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                solve_firefly(problem)
        with self.assertRaises(ValueError):
            solve_firefly(self.problem, config={})

    def test_value_overflow_preserves_exact_incumbent(self) -> None:
        problem = KnapsackProblem(
            [Item(1e308, 1.0), Item(1e308, 1.0)], capacity=2.0
        )
        result = solve_firefly(problem, FireflyConfig(population_size=4, max_iterations=3, seed=1))
        self.assertEqual(result.binary_vector, [1, 1])
        self.assertEqual(result.objective_exact, 2 * Fraction(1e308))
        self.assertEqual(result.objective_range, "out_of_range")
        self.assertIsNone(result.total_value)
        self.assertTrue(result.is_feasible)

    def test_full_firefly_solution_contract(self) -> None:
        result = solve_firefly(self.problem)
        self.assertIsInstance(result, SolutionResult)
        self.assertEqual(result.algorithm_name, "firefly")
        self.assertEqual(result.status, "max_iter")
        self.assertEqual(len(result.binary_vector), self.problem.num_items)
        for bit in result.binary_vector:
            self.assertIs(type(bit), int)
            self.assertIn(bit, (0, 1))
        self.assertEqual(
            evaluate_binary_solution(self.problem, result.binary_vector),
            (result.total_value, result.total_weight, True),
        )
        selected_indices = [index for index, bit in enumerate(result.binary_vector) if bit]
        self.assertEqual(result.selected_indices, selected_indices)
        self.assertTrue(result.is_feasible)
        history = result.metrics["convergence_history"]
        self.assertEqual(len(history), FireflyConfig().max_iterations)
        self.assertEqual(result.metrics["iterations"], len(history))
        self.assertEqual(history, sorted(history))
        self.assertEqual(history[-1], result.total_value)

    def test_seed_replays_solution_and_convergence_history(self) -> None:
        problem = KnapsackProblem(
            [Item(value=float(2**index), weight=1.0) for index in range(8)],
            capacity=8.0,
        )
        selections: set[tuple[int, ...]] = set()
        for seed in (42, -42):
            with self.subTest(seed=seed):
                config = FireflyConfig(population_size=2, max_iterations=3, seed=seed)
                first = solve_firefly(problem, config)
                repeated = solve_firefly(problem, config)

                self.assertEqual(first.status, "max_iter")
                self.assertEqual(first.status, repeated.status)
                self.assertEqual(first.binary_vector, repeated.binary_vector)
                self.assertEqual(first.total_value, repeated.total_value)
                self.assertEqual(first.metrics, repeated.metrics)
                selections.add(tuple(first.binary_vector))

        self.assertEqual(len(selections), 2)

    def test_movement_can_improve_the_best_initial_firefly(self) -> None:
        problem = KnapsackProblem(self.problem.items, capacity=12.0)
        config = FireflyConfig(
            population_size=2, max_iterations=1, alpha=0.0, beta0=0.5, gamma=0.0
        )
        with patch("algorithms.firefly.np.random.default_rng") as make_rng:
            make_rng.return_value.uniform.side_effect = [
                np.array([-0.1, 0.5]),
                np.array([0.5, -0.1]),
                np.zeros(2),
            ]
            # The first position selects the brighter item, so the second moves.
            result = solve_firefly(problem=problem, config=config)

        self.assertEqual(result.binary_vector, [1, 1])
        self.assertEqual(result.metrics["convergence_history"], [25.0])

    def test_history_tracks_improvement_in_the_iteration_where_it_occurs(self) -> None:
        problem = KnapsackProblem(self.problem.items, capacity=12.0)
        config = FireflyConfig(
            population_size=2,
            max_iterations=2,
            alpha=1.0,
            alpha_decay=0.5,
            beta0=0.5,
            gamma=0.0,
        )
        with patch("algorithms.firefly.np.random.default_rng") as make_rng:
            make_rng.return_value.uniform.side_effect = [
                np.array([-0.1, 0.5]),
                np.array([0.5, -0.1]),
                np.array([0.0, -0.4]),
                np.zeros(2),
            ]
            result = solve_firefly(problem, config)

        self.assertEqual(result.metrics, {"iterations": 2, "convergence_history": [15.0, 25.0], "convergence_history_exact": [{"numerator": str(Fraction(v).numerator), "denominator": str(Fraction(v).denominator)} for v in [15.0, 25.0]]})
        self.assertEqual(result.total_value, 25.0)

    def test_empty_selection_is_feasible_when_no_item_fits(self) -> None:
        problem = KnapsackProblem([Item(value=10.0, weight=2.0)], capacity=1.0)
        config = FireflyConfig(
            population_size=2,
            max_iterations=1,
            alpha=0.0,
            alpha_decay=1.0,
            beta0=0.0,
            gamma=0.0,
            coord_min=0.0,
            coord_max=1.0,
            seed=None,
        )

        result = solve_firefly(problem, config)

        self.assertEqual(result.status, "max_iter")
        self.assertEqual(result.binary_vector, [0])
        self.assertEqual(result.selected_indices, [])
        self.assertTrue(result.is_feasible)
        self.assertEqual((result.total_value, result.total_weight), (0.0, 0.0))
        self.assertEqual(result.metrics, {"iterations": 1, "convergence_history": [0.0], "convergence_history_exact": [{"numerator": str(Fraction(v).numerator), "denominator": str(Fraction(v).denominator)} for v in [0.0]]})

    def test_decimal_repair_is_checked_against_the_evaluator(self) -> None:
        problem = KnapsackProblem(
            [Item(0.0, 0.4), Item(1.0, 0.1), Item(1.0, 0.2)], capacity=0.3
        )
        config = FireflyConfig(population_size=2, max_iterations=1, coord_min=1.0, coord_max=2.0)

        result = solve_firefly(problem, config)

        self.assertEqual(
            evaluate_binary_solution(problem, result.binary_vector),
            (result.total_value, result.total_weight, True),
        )
        self.assertEqual(result.total_value, 1.0)

    def test_time_limit_returns_best_solution_from_partial_initialization(self) -> None:
        config = FireflyConfig(population_size=2, coord_min=1.0, coord_max=2.0, time_limit_sec=0.5)
        with patch("algorithms.firefly.perf_counter", side_effect=[0.0, 0.0, 0.0, 1.0, 1.0]):
            result = solve_firefly(self.problem, config)

        self.assertEqual(result.status, "time_limit")
        self.assertEqual(result.binary_vector, [0, 1])
        self.assertEqual(result.metrics, {"iterations": 0, "convergence_history": [], "convergence_history_exact": [{"numerator": str(Fraction(v).numerator), "denominator": str(Fraction(v).denominator)} for v in []]})

    def test_time_limit_keeps_an_improvement_from_an_interrupted_iteration(self) -> None:
        problem = KnapsackProblem(self.problem.items, capacity=12.0)
        config = FireflyConfig(
            population_size=2, max_iterations=2, alpha=0.0, beta0=0.5, gamma=0.0
        )
        now = 0.0

        def draw_uniform(low: float, high: float, size: int) -> np.ndarray:
            nonlocal now
            if low == -0.5:
                now = config.time_limit_sec
                return np.zeros(size)
            return next(initial_positions)

        initial_positions = iter((np.array([-0.1, 0.5]), np.array([0.5, -0.1])))
        with (
            patch("algorithms.firefly.perf_counter", side_effect=lambda: now),
            patch("algorithms.firefly.np.random.default_rng") as make_rng,
        ):
            make_rng.return_value.uniform.side_effect = draw_uniform
            result = solve_firefly(problem, config)

        self.assertEqual(result.status, "time_limit")
        self.assertEqual(result.total_value, 25.0)
        self.assertEqual(result.metrics, {"iterations": 0, "convergence_history": [], "convergence_history_exact": [{"numerator": str(Fraction(v).numerator), "denominator": str(Fraction(v).denominator)} for v in []]})

    def test_time_limit_stops_repeated_repair(self) -> None:
        """Defensive case: an unfinished repair must not loop past the deadline."""
        problem = KnapsackProblem(
            [Item(0.0, 0.4), Item(1.0, 0.1), Item(1.0, 0.2)], capacity=0.3
        )
        config = FireflyConfig(population_size=2, coord_min=1.0, coord_max=2.0, time_limit_sec=0.5)
        now = 0.0

        def unfinished_repair(problem, bits, strategy):
            nonlocal now
            # Deliberate non-progress stub, not the real repair contract:
            # repair has consumed the budget without finding a feasible vector.
            self.assertFalse(evaluate_binary_solution(problem, bits)[2])
            now = config.time_limit_sec
            return list(bits)

        with (
            patch("algorithms.firefly.perf_counter", side_effect=lambda: now),
            patch("algorithms.firefly.repair_solution", side_effect=unfinished_repair) as repair,
        ):
            result = solve_firefly(problem, config)

        repair.assert_called_once_with(problem, [1, 1, 1], strategy="density_asc")
        self.assertEqual(result.status, "time_limit")
        self.assertEqual(result.binary_vector, [0, 0, 0])
        self.assertEqual(result.selected_indices, [])
        self.assertEqual((result.total_value, result.total_weight), (0.0, 0.0))
        self.assertTrue(result.is_feasible)
        self.assertEqual(evaluate_binary_solution(problem, result.binary_vector), (0.0, 0.0, True))
        self.assertEqual(result.metrics, {"iterations": 0, "convergence_history": [], "convergence_history_exact": [{"numerator": str(Fraction(v).numerator), "denominator": str(Fraction(v).denominator)} for v in []]})
        self.assertEqual(result.execution_time_ms, 500.0)

    def test_time_limit_preserves_successfully_repaired_incumbent(self) -> None:
        """Real repair succeeds before the next deadline check; keep its result."""
        problem = KnapsackProblem(
            [Item(0.0, 0.4), Item(1.0, 0.1), Item(1.0, 0.2)], capacity=0.3
        )
        config = FireflyConfig(population_size=2, coord_min=1.0, coord_max=2.0, time_limit_sec=0.5)
        now = 0.0

        def successful_repair(problem, bits, strategy):
            nonlocal now
            repaired = repair_solution(problem, bits, strategy=strategy)
            self.assertEqual(evaluate_binary_solution(problem, repaired), (1.0, 0.1, True))
            now = config.time_limit_sec
            return repaired

        with (
            patch("algorithms.firefly.perf_counter", side_effect=lambda: now),
            patch("algorithms.firefly.repair_solution", side_effect=successful_repair) as repair,
        ):
            result = solve_firefly(problem, config)

        repair.assert_called_once_with(problem, [1, 1, 1], strategy="density_asc")
        self.assertEqual(result.status, "time_limit")
        self.assertEqual(result.binary_vector, [0, 1, 0])
        self.assertEqual(result.selected_indices, [1])
        self.assertEqual((result.total_value, result.total_weight), (1.0, 0.1))
        self.assertTrue(result.is_feasible)
        self.assertEqual(evaluate_binary_solution(problem, result.binary_vector), (1.0, 0.1, True))
        self.assertEqual(result.metrics, {"iterations": 0, "convergence_history": [], "convergence_history_exact": [{"numerator": str(Fraction(v).numerator), "denominator": str(Fraction(v).denominator)} for v in []]})
        self.assertEqual(result.execution_time_ms, 500.0)


def _decimal_gamma_r2(delta: list[float], gamma: float, n: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 80
        acc = Decimal(0)
        for component in delta:
            num, den = float(component).as_integer_ratio()
            value = Decimal(num) / Decimal(den)
            acc += value * value
        g_num, g_den = float(gamma).as_integer_ratio()
        return (Decimal(g_num) / Decimal(g_den)) * acc / Decimal(n)


class TestFireflyDistanceNumerics(unittest.TestCase):
    def test_scaled_extreme_attractiveness_matches_decimal(self) -> None:
        with localcontext() as ctx:
            ctx.prec = 120
            cases = [(1.0, 710.0), (1e100, 710.0), (1e308, 1000.0)]
            # Include adjacent floats at normal/subnormal and zero-rounding boundaries.
            for beta in (math.ulp(0.0), sys.float_info.min, 1.0, 1e100, sys.float_info.max):
                b = Decimal.from_float(beta)
                for target in (Decimal.from_float(sys.float_info.min),
                               Decimal.from_float(math.ulp(0.0)),
                               Decimal.from_float(math.ulp(0.0)) / 2):
                    boundary = float((b / target).ln())
                    if boundary > 0.0:
                        cases.extend((beta, p) for p in (
                            math.nextafter(boundary, 0.0), boundary,
                            math.nextafter(boundary, math.inf)))
                cases.extend((beta, p) for p in (708.0, 710.0, 745.0, 1000.0, 2098.0, 2099.0))
            for beta, product in cases:
                with self.subTest(beta=beta, product=product):
                    expected = float(Decimal.from_float(beta) *
                                     (-Decimal.from_float(product)).exp())
                    actual = attractiveness(beta, product, [1.0], 1)
                    self.assertTrue(math.isfinite(actual))
                    self.assertLessEqual(actual, beta)
                    # At most one final float ULP; no absolute epsilon hides zeros.
                    self.assertLessEqual(abs(actual - expected), math.ulp(expected))
                    if expected > 0.0:
                        self.assertGreater(actual, 0.0)
                    else:
                        self.assertEqual(actual, 0.0)

    def test_attractiveness_special_values(self) -> None:
        for beta in (math.ulp(0.0), 1.0, sys.float_info.max):
            with self.subTest(beta=beta):
                self.assertEqual(attractiveness(beta, 0.0, [sys.float_info.max], 1), beta)
                self.assertEqual(attractiveness(beta, sys.float_info.max, [0.0], 1), beta)
                self.assertEqual(attractiveness(beta, sys.float_info.max, [sys.float_info.max], 1), 0.0)
                self.assertEqual(attractiveness(beta, sys.float_info.max, [1.0], 1), 0.0)
        self.assertEqual(attractiveness(0.0, 0.0, [0.0], 1), 0.0)
        self.assertEqual(attractiveness(0.0, sys.float_info.max, [sys.float_info.max], 1), 0.0)

    def test_ordinary_attractiveness_matches_decimal(self) -> None:
        with localcontext() as ctx:
            ctx.prec = 120
            for beta in (0.01, 1.0, 4.0, sys.float_info.max):
                for product in (1e-20, 0.01, 0.72, 1.0, 20.0, 700.0):
                    with self.subTest(beta=beta, product=product):
                        expected = float(Decimal.from_float(beta) *
                                         (-Decimal.from_float(product)).exp())
                        actual = attractiveness(beta, product, [1.0], 1)
                        self.assertLessEqual(abs(actual - expected), 2 * math.ulp(expected))
                        self.assertEqual(actual, beta * math.exp(-product))

    def test_movement_uses_recovered_scaled_attractiveness(self) -> None:
        problem = KnapsackProblem([Item(1.0, 1.0)], capacity=1.0)
        config = FireflyConfig(population_size=2, max_iterations=1, alpha=0.0,
                               beta0=1e308, gamma=1e-197,
                               coord_min=-1.0, coord_max=1e100, seed=42)
        with (patch("algorithms.firefly.np.random.default_rng") as make_rng,
              patch("algorithms.firefly.np.clip", wraps=np.clip) as clip):
            make_rng.return_value.uniform.side_effect = [
                np.array([-1e-28]), np.array([1e100]), np.zeros(1)]
            result = solve_firefly(problem, config)
        with localcontext() as ctx:
            ctx.prec = 120
            delta = Decimal.from_float(1e100)
            product = Decimal.from_float(config.gamma) * delta * delta
            beta = float(Decimal.from_float(config.beta0) * (-product).exp())
        expected = -1e-28 + beta * 1e100
        self.assertEqual(clip.call_count, 1)
        moved = float(clip.call_args.args[0][0])
        self.assertGreater(moved, 0.0)
        self.assertTrue(math.isclose(moved, expected, rel_tol=1e-12, abs_tol=0.0))
        self.assertEqual(result.binary_vector, [1])
        self.assertTrue(result.is_feasible)

    def test_matches_decimal_when_naive_float_is_finite(self) -> None:
        delta = [0.3, -1.2, 0.5]
        gamma = 1.0
        n = 3
        naive = gamma * (sum(x * x for x in delta) / n)
        got = gamma_times_r_squared(delta, gamma, n)
        ref = _decimal_gamma_r2(delta, gamma, n)
        self.assertTrue(math.isfinite(naive))
        self.assertAlmostEqual(got, float(ref), delta=abs(float(ref)) * 1e-12 + 1e-18)
        self.assertAlmostEqual(got, naive, places=12)

    def test_tiny_gamma_large_distance_does_not_overflow_product(self) -> None:
        delta = [6e154, -6e154]
        gamma = 2e-310
        n = 2
        naive = gamma * (float(np.dot(delta, delta)) / n)
        self.assertTrue(math.isinf(naive) or naive == 0.0)
        got = gamma_times_r_squared(delta, gamma, n)
        ref = float(_decimal_gamma_r2(delta, gamma, n))
        self.assertTrue(math.isfinite(got))
        self.assertAlmostEqual(got, 0.72, places=10)
        self.assertAlmostEqual(got, ref, delta=1e-12)
        beta = attractiveness(1.0, gamma, delta, n)
        self.assertAlmostEqual(beta, math.exp(-0.72), places=10)

    def test_large_gamma_drives_attractiveness_to_zero(self) -> None:
        delta = [10.0, -10.0]
        gamma = 1e20
        product = gamma_times_r_squared(delta, gamma, 2)
        self.assertGreater(product, 700.0)
        self.assertEqual(attractiveness(1.0, gamma, delta, 2), 0.0)

    def test_extreme_coords_movement_follows_formula_not_zero_beta(self) -> None:
        problem = KnapsackProblem([Item(1.0, 1.0), Item(2.0, 1.0)], capacity=2.0)
        config = FireflyConfig(
            population_size=2,
            max_iterations=1,
            alpha=0.0,
            beta0=1.0,
            gamma=2e-310,
            coord_min=-1e155,
            coord_max=1e155,
            seed=None,
        )
        with patch("algorithms.firefly.np.random.default_rng") as make_rng:
            make_rng.return_value.uniform.side_effect = [
                np.array([-1e154, 5e154]),
                np.array([5e154, -1e154]),
                np.zeros(2),
            ]
            result = solve_firefly(problem, config)
        self.assertEqual(result.binary_vector, [1, 1])
        self.assertEqual(result.total_value, 3.0)


if __name__ == "__main__":
    unittest.main()
