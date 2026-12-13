"""Reject forged solver outputs at the benchmark boundary."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from core.knapsack import Item, KnapsackProblem, SolutionResult
from experiments.benchmark import run_benchmark, validate_solver_result


class TestBenchmarkValidation(unittest.TestCase):
    def setUp(self):
        self.problem = KnapsackProblem([Item(10.0, 2.0), Item(20.0, 3.0)], 3.0)
        self.result = SolutionResult(
            algorithm_name="astar", selected_indices=[0], binary_vector=[1, 0],
            total_value=10.0, total_weight=2.0, is_feasible=True,
            execution_time_ms=1.0, status="optimal",
        )

    def test_valid_solver_statuses(self):
        for algorithm, statuses in (("astar", ("optimal", "time_limit", "max_expanded")),
                                    ("firefly", ("max_iter", "time_limit"))):
            for status in statuses:
                with self.subTest(algorithm=algorithm, status=status):
                    result = deepcopy(self.result)
                    result.algorithm_name = algorithm
                    result.status = status
                    self.assertEqual(validate_solver_result(self.problem, result, algorithm), (10.0, 2.0))

    def test_forged_fields_are_rejected_even_after_construction(self):
        cases = {
            "binary_vector": ([1], [True, 0], [2, 0], (1, 0), None),
            "selected_indices": ([1], [0, 0], [-1], [2], [True], None),
            "total_value": (999.0, True, float("inf"), float("nan")),
            "total_weight": (0.0, True, float("inf")),
            "is_feasible": (False, 1),
            "status": ("max_iter", "no_feasible_solution", "unknown", None),
            "algorithm_name": ("firefly", None),
            "execution_time_ms": (-1.0, True, float("inf")),
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    result = deepcopy(self.result)
                    setattr(result, field, value)
                    with self.assertRaises(ValueError):
                        validate_solver_result(self.problem, result, "astar")
        with self.assertRaises(ValueError):
            validate_solver_result(self.problem, None, "astar")

    def test_over_capacity_rejected_with_either_feasibility_claim(self):
        for claimed in (True, False):
            result = deepcopy(self.result)
            result.binary_vector = [1, 1]
            result.selected_indices = [0, 1]
            result.total_value = 30.0
            result.total_weight = 5.0
            result.is_feasible = claimed
            with self.subTest(claimed=claimed), self.assertRaises(ValueError):
                validate_solver_result(self.problem, result, "astar")

    def test_overflowing_recomputed_total_rejected(self):
        problem = KnapsackProblem([Item(1e308, 1.0)] * 2, 2.0)
        result = deepcopy(self.result)
        result.binary_vector = [1, 1]
        result.selected_indices = [0, 1]
        with self.assertRaisesRegex(ValueError, "overflow"):
            validate_solver_result(problem, result, "astar")

    def test_astar_forged_total_stops_pipeline_before_firefly(self):
        result = deepcopy(self.result)
        result.total_value = 999.0
        with (patch("experiments.benchmark.solve_astar", return_value=result),
              patch("experiments.benchmark.solve_firefly") as firefly):
            with self.assertRaisesRegex(ValueError, "total_value"):
                run_benchmark([self.problem], fa_runs=1)
            firefly.assert_not_called()

    def test_firefly_forged_total_cannot_enter_records(self):
        forged = deepcopy(self.result)
        forged.algorithm_name = "firefly"
        forged.status = "max_iter"
        forged.total_weight = 0.0
        with (patch("experiments.benchmark.solve_astar", return_value=self.result),
              patch("experiments.benchmark.solve_firefly", return_value=forged)):
            with self.assertRaisesRegex(ValueError, "total_weight"):
                run_benchmark([self.problem], fa_runs=1)

    def test_firefly_cannot_claim_optimal_status(self):
        result = deepcopy(self.result)
        result.algorithm_name = "firefly"
        with self.assertRaisesRegex(ValueError, "status"):
            validate_solver_result(self.problem, result, "firefly")


if __name__ == "__main__":
    unittest.main()
