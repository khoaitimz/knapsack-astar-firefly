"""Tests for Firefly Algorithm interface and configuration compliance.

Responsible member: TV3
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np

from algorithms.firefly import FireflyConfig, solve_firefly
from core.evaluation import evaluate_binary_solution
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
        with self.assertRaises(ValueError):
            FireflyConfig(population_size=1)
        with self.assertRaises(ValueError):
            FireflyConfig(population_size=2.5)
        with self.assertRaises(ValueError):
            FireflyConfig(max_iterations=0)
        with self.assertRaises(ValueError):
            FireflyConfig(alpha=-0.1)
        with self.assertRaises(ValueError):
            FireflyConfig(alpha_decay=0.0)
        with self.assertRaises(ValueError):
            FireflyConfig(alpha_decay=1.1)
        with self.assertRaises(ValueError):
            FireflyConfig(coord_min=5.0, coord_max=2.0)
        with self.assertRaises(ValueError):
            FireflyConfig(coord_max=float("nan"))
        with self.assertRaises(ValueError):
            FireflyConfig(time_limit_sec=0.0)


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

    def test_full_firefly_solution_contract(self) -> None:
        result = solve_firefly(self.problem)
        self.assertIsInstance(result, SolutionResult)
        self.assertEqual(result.algorithm_name, "firefly")
        self.assertEqual(result.status, "max_iter")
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
        self.assertEqual(result.metrics, {"iterations": 0, "convergence_history": []})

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
        self.assertEqual(result.metrics, {"iterations": 0, "convergence_history": []})

    def test_time_limit_stops_repeated_repair(self) -> None:
        problem = KnapsackProblem(
            [Item(0.0, 0.4), Item(1.0, 0.1), Item(1.0, 0.2)], capacity=0.3
        )
        config = FireflyConfig(population_size=2, coord_min=1.0, coord_max=2.0, time_limit_sec=0.5)
        with patch("algorithms.firefly.perf_counter", side_effect=[0.0, 0.0, 0.0, 1.0, 1.0]):
            result = solve_firefly(problem, config)

        self.assertEqual(result.status, "time_limit")
        self.assertEqual(result.binary_vector, [0, 0, 0])
        self.assertTrue(result.is_feasible)


if __name__ == "__main__":
    unittest.main()
