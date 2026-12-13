"""Firefly/Core consistency across deterministic datasets, without an optimum claim."""
from __future__ import annotations

import math
from fractions import Fraction
import random
import struct
import unittest
from unittest.mock import patch

from algorithms.firefly import FireflyConfig, solve_firefly
from core.evaluation import evaluate_binary_solution_exact
from core.knapsack import Item, KnapsackProblem
from tests.numerical_oracle_v2 import Problem, evaluate, rn64


def datasets():
    rng = random.Random(20261213)
    for n in (1, 3, 8, 15, 25):
        for ratio in (0.01, 0.25, 0.5, 1.0):
            for decimal in (False, True):
                items = [Item(rng.randint(0, 100) / (10 if decimal else 1),
                              rng.randint(1, 50) / (10 if decimal else 1))
                         for _ in range(n)]
                yield KnapsackProblem(items, math.fsum(i.weight for i in items) * ratio,
                                      name=f"n{n}_r{ratio}_decimal{decimal}")
    for name, items, capacity in (
        ("decimal_boundary", [Item(1.0, 0.1), Item(2.0, 0.2)], 0.3),
        ("nothing_fits", [Item(10.0, 2.0)], 1.0),
        ("zero_values", [Item(0.0, 1.0)] * 5, 3.0),
        ("mixed_values", [Item(1e16, 1.0), Item(0.6, 0.9), Item(0.6, 0.9)], 2.8),
        ("value_overflow", [Item(1e308, 1.0)] * 2, 2.0),
        ("weight_overflow", [Item(1.0, 1e308)] * 2, 1e308),
        ("density_overflow", [Item(1e210, 1e-100), Item(1e200, 1e-200)], 1e-100),
        ("density_underflow", [Item(1e-210, 1e210), Item(1e-150, 1e200)], 1e210),
    ):
        yield KnapsackProblem(items, capacity, name=name)


class TestFireflyCoreConsistency(unittest.TestCase):
    def check_result(self, problem, result):
        selected = [item for item, bit in zip(problem.items, result.binary_vector) if bit]
        # Independent oracle: exact accumulation and integer RN64, including overflow.
        p = Problem(tuple(i.value for i in problem.items),
                    tuple(i.weight for i in problem.items), problem.capacity)
        value, weight, feasible = evaluate(p, result.binary_vector)
        self.assertEqual(result.objective_exact, value)
        maximum = Fraction(float.fromhex("0x1.fffffffffffffp+1023"))
        if value > maximum:
            self.assertIsNone(result.total_value)
            self.assertEqual(result.objective_range, "out_of_range")
        else:
            self.assertEqual(rn64(value).bits, int.from_bytes(struct.pack(">d", result.total_value), "big"))
        self.assertEqual(result.total_weight, math.fsum(i.weight for i in selected))
        self.assertTrue(feasible)
        self.assertTrue(result.is_feasible)
        checked = evaluate_binary_solution_exact(problem, result.binary_vector)
        self.assertEqual(checked.objective_exact, value)
        self.assertEqual(checked.weight_exact, weight)
        self.assertEqual(result.selected_indices,
                         [i for i, bit in enumerate(result.binary_vector) if bit])
        self.assertEqual(len(result.binary_vector), problem.num_items)
        history = result.metrics["convergence_history"]
        self.assertEqual(result.metrics["iterations"], len(history))
        self.assertEqual(history, sorted(history, key=lambda v: math.inf if v is None else v))
        exact_history = [Fraction(int(v["numerator"]), int(v["denominator"]))
                         for v in result.metrics["convergence_history_exact"]]
        self.assertEqual(exact_history, sorted(exact_history))
        self.assertTrue(all(0 <= v <= result.objective_exact for v in exact_history))
        self.assertTrue(all(v is None or math.isfinite(v) for v in history))
        if result.status == "max_iter":
            self.assertEqual(history[-1], result.total_value)

    def test_dataset_matrix_replays_values_vectors_and_history(self):
        problems = list(datasets())
        self.assertEqual(len(problems), 48)
        for problem in problems:
            for seed in (42, -42):
                with self.subTest(dataset=problem.name, seed=seed):
                    config = FireflyConfig(population_size=6, max_iterations=4,
                                           time_limit_sec=30.0, seed=seed)
                    first = solve_firefly(problem, config)
                    second = solve_firefly(problem, config)
                    self.check_result(problem, first)
                    self.check_result(problem, second)
                    self.assertEqual(first.status, "max_iter")
                    self.assertEqual(first.binary_vector, second.binary_vector)
                    self.assertEqual(first.total_value, second.total_value)
                    self.assertEqual(first.total_weight, second.total_weight)
                    self.assertEqual(first.metrics, second.metrics)

    def test_cancelled_result_is_feasible(self):
        for problem in datasets():
            with self.subTest(dataset=problem.name):
                result = solve_firefly(problem, stop_check=lambda: True)
                self.check_result(problem, result)
                self.assertEqual(result.status, "feasible")
                self.assertEqual(result.termination_reason, "cancelled")
                self.assertEqual(result.metrics["convergence_history"], [])

    def test_seed_none_still_respects_capacity(self):
        for problem in datasets():
            with self.subTest(dataset=problem.name):
                result = solve_firefly(problem, FireflyConfig(
                    population_size=4, max_iterations=2, time_limit_sec=30.0, seed=None))
                self.check_result(problem, result)

    def test_invalid_input_exceptions(self):
        for problem in (None, {}, [], "dataset", True):
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                solve_firefly(problem)
        problem = next(datasets())
        for config in ({}, [], "config", True, 1):
            with self.subTest(config=config), self.assertRaises(ValueError):
                solve_firefly(problem, config)
        for field in ("alpha", "beta0", "gamma", "time_limit_sec",
                      "population_size", "max_iterations", "seed"):
            for value in (True, "1", float("nan"), float("inf")):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    FireflyConfig(**{field: value})

    def test_final_vector_is_reevaluated(self):
        problem = next(datasets())
        with patch("algorithms.firefly.evaluate_binary_solution_exact",
                   wraps=evaluate_binary_solution_exact) as evaluate:
            result = solve_firefly(problem, stop_check=lambda: True)
        self.assertGreaterEqual(evaluate.call_count, 1)
        self.assertEqual(evaluate.call_args.args, (problem, result.binary_vector))


if __name__ == "__main__":
    unittest.main()
