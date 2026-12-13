"""Independent A* correctness suite against a brute-force 0/1 knapsack oracle.

Does not reuse expected values from tests/test_astar.py. Failures are recorded;
expected results are not rewritten to make the suite pass.
"""

from __future__ import annotations

import itertools
import math
import random
import unittest
from dataclasses import dataclass
from unittest.mock import patch

from algorithms.astar import solve_astar
from core.dataset import generate_dataset
from core.evaluation import compute_upper_bound, evaluate_binary_solution
from core.knapsack import Item, KnapsackProblem, SolutionResult


@dataclass(frozen=True)
class OracleResult:
    optimal_value: float
    feasible_vectors: tuple[tuple[int, ...], ...]
    n_feasible: int
    n_optimal: int


def brute_force_oracle(problem: KnapsackProblem) -> OracleResult:
    """Enumerate all 2^n binary vectors; feasibility/value from the core evaluator."""
    n = problem.num_items
    best = -1.0
    optimal: list[tuple[int, ...]] = []
    n_feasible = 0
    for bits in itertools.product((0, 1), repeat=n):
        value, _weight, feasible = evaluate_binary_solution(problem, bits)
        if not feasible:
            continue
        n_feasible += 1
        if best < 0.0 or value > best:
            best = value
            optimal = [bits]
        elif value == best:
            optimal.append(bits)
    if n_feasible == 0:
        raise AssertionError("empty selection must always be feasible")
    return OracleResult(
        optimal_value=best,
        feasible_vectors=tuple(optimal),
        n_feasible=n_feasible,
        n_optimal=len(optimal),
    )


def _assert_feasible(problem: KnapsackProblem, result: SolutionResult) -> None:
    value, weight, feasible = evaluate_binary_solution(problem, result.binary_vector)
    if not result.is_feasible:
        raise AssertionError("A* reported infeasible")
    if not feasible:
        raise AssertionError("evaluator marked A* vector infeasible")
    if abs(result.total_value - value) > 0.0:
        raise AssertionError(
            f"total_value {result.total_value!r} != evaluator {value!r}"
        )
    if abs(result.total_weight - weight) > 0.0:
        raise AssertionError(
            f"total_weight {result.total_weight!r} != evaluator {weight!r}"
        )
    if result.total_weight > problem.capacity:
        raise AssertionError("weight exceeds capacity")
    if len(result.binary_vector) != problem.num_items:
        raise AssertionError("binary_vector length mismatch")
    expected_idx = [i for i, bit in enumerate(result.binary_vector) if bit]
    if result.selected_indices != expected_idx:
        raise AssertionError("selected_indices inconsistent with binary_vector")


def _handcrafted_problems() -> list[KnapsackProblem]:
    return [
        KnapsackProblem([Item(10.0, 2.0)], 1.0, name="nothing_fits"),
        KnapsackProblem([Item(10.0, 2.0)], 2.0, name="single_fits"),
        KnapsackProblem(
            [Item(10.0, 2.0), Item(20.0, 3.0)], 5.0, name="both_fit"
        ),
        KnapsackProblem(
            [Item(0.0, 1.0), Item(0.0, 2.0)], 1.0, name="zero_value"
        ),
        KnapsackProblem([Item(2.0, 2.0)] * 4, 3.0, name="identical_items"),
        KnapsackProblem(
            [Item(24.0, 12.0), Item(13.0, 7.0), Item(23.0, 11.0), Item(15.0, 8.0)],
            20.0,
            name="classic_sample",
        ),
        KnapsackProblem(
            [Item(5.0, 5.0), Item(5.0, 5.0), Item(5.0, 5.0)],
            10.0,
            name="tied_optima",
        ),
        KnapsackProblem(
            [Item(10.0, 4.0), Item(10.0, 5.0), Item(10.0, 6.0)],
            10.0,
            name="same_value_diff_weight",
        ),
        KnapsackProblem(
            [Item(1.0, 1.0), Item(1.0, 1.0), Item(1.0, 1.0), Item(1.0, 1.0)],
            2.0,
            name="unit_ties",
        ),
        KnapsackProblem(
            [Item(0.3, 0.3), Item(0.4, 0.2), Item(0.3, 0.1)],
            0.6,
            name="decimal_capacity",
        ),
        KnapsackProblem(
            [Item(4.4, 1.2), Item(5.9, 0.7), Item(4.3, 1.9)],
            3.8,
            name="decimal_bound",
        ),
        KnapsackProblem(
            [Item(1e16, 1.0), Item(0.9, 1.0), Item(0.6, 0.9), Item(0.6, 0.9)],
            2.8,
            name="mixed_magnitude",
        ),
        KnapsackProblem(
            [Item(1.0, 1.0 + 1e-13)], 1.0, name="weight_just_over"
        ),
        KnapsackProblem(
            [Item(v, 1.0) for v in (3.0, 3.0, 5.0, 5.0, 8.0)],
            3.0,
            name="many_equal_density",
        ),
        KnapsackProblem(
            [Item(1.0, w) for w in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)],
            1.0,
            name="greedy_trap",
        ),
    ]


def _generated_problems(rng: random.Random) -> list[KnapsackProblem]:
    problems: list[KnapsackProblem] = []
    for n in range(1, 12):
        for trial in range(12):
            items = [
                Item(float(rng.randint(0, 40)), float(rng.randint(1, 15)))
                for _ in range(n)
            ]
            capacity = float(rng.randint(1, max(2, 4 * n)))
            problems.append(
                KnapsackProblem(items, capacity, name=f"rand_int_n{n}_t{trial}")
            )
    for n in (4, 6, 8, 10):
        for trial in range(8):
            items = [
                Item(
                    round(rng.uniform(0.0, 25.0), 3),
                    round(rng.uniform(0.05, 12.0), 3),
                )
                for _ in range(n)
            ]
            total_w = math.fsum(item.weight for item in items)
            ratio = rng.choice((0.2, 0.4, 0.5, 0.7, 0.9))
            problems.append(
                KnapsackProblem(
                    items, total_w * ratio, name=f"rand_dec_n{n}_t{trial}"
                )
            )
    for n in (5, 8, 10):
        problems.append(
            generate_dataset(n_items=n, capacity_ratio=0.5, seed=100 + n, name=f"gen_n{n}")
        )
        problems.append(
            generate_dataset(n_items=n, capacity_ratio=0.25, seed=200 + n, name=f"gen_tight_n{n}")
        )
        problems.append(
            generate_dataset(n_items=n, capacity_ratio=0.8, seed=300 + n, name=f"gen_wide_n{n}")
        )
    # correlated-ish
    for n in (6, 9):
        items = [Item(float(3 * i + 1), float(i + 1)) for i in range(1, n + 1)]
        problems.append(
            KnapsackProblem(items, float(sum(it.weight for it in items)) * 0.45, name=f"corr_n{n}")
        )
    return problems


class TestAStarVsBruteForceOracle(unittest.TestCase):
    failures: list[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.failures = []
        cls.comparisons: list[dict[str, object]] = []

    def _record_failure(self, name: str, detail: str) -> None:
        self.failures.append(f"{name}: {detail}")
        self.fail(f"{name}: {detail}")

    def _check_unbounded(self, problem: KnapsackProblem) -> None:
        oracle = brute_force_oracle(problem)
        bound = compute_upper_bound(problem, 0, problem.capacity)
        if bound < oracle.optimal_value:
            self._record_failure(
                problem.name,
                f"upper bound {bound} < oracle {oracle.optimal_value}",
            )
        result = solve_astar(problem)
        try:
            _assert_feasible(problem, result)
        except AssertionError as exc:
            self._record_failure(problem.name, str(exc))
        if result.status != "optimal":
            self._record_failure(
                problem.name, f"expected status optimal, got {result.status!r}"
            )
        if result.total_value != oracle.optimal_value:
            self._record_failure(
                problem.name,
                f"A* value {result.total_value} != oracle {oracle.optimal_value}",
            )
        vector = tuple(result.binary_vector)
        if vector not in oracle.feasible_vectors:
            self._record_failure(
                problem.name,
                f"A* vector {vector} not among {oracle.n_optimal} optimal vectors",
            )
        self.comparisons.append(
            {
                "name": problem.name,
                "n": problem.num_items,
                "oracle": oracle.optimal_value,
                "astar": result.total_value,
                "n_optimal": oracle.n_optimal,
                "status": result.status,
                "match": True,
            }
        )

    def test_handcrafted_instances(self) -> None:
        for problem in _handcrafted_problems():
            with self.subTest(name=problem.name):
                self._check_unbounded(problem)

    def test_generated_instances(self) -> None:
        rng = random.Random(20261213)
        problems = _generated_problems(rng)
        self.assertGreaterEqual(len(problems), 150)
        for problem in problems:
            with self.subTest(name=problem.name):
                self._check_unbounded(problem)

    def test_tied_optima_any_optimal_vector_accepted(self) -> None:
        problem = KnapsackProblem(
            [Item(5.0, 5.0), Item(5.0, 5.0), Item(5.0, 5.0)],
            10.0,
            name="ties",
        )
        oracle = brute_force_oracle(problem)
        self.assertGreater(oracle.n_optimal, 1)
        result = solve_astar(problem)
        _assert_feasible(problem, result)
        self.assertEqual(result.total_value, oracle.optimal_value)
        self.assertIn(tuple(result.binary_vector), oracle.feasible_vectors)

    def test_node_limit_keeps_feasible_incumbent_not_better_than_oracle(self) -> None:
        problem = KnapsackProblem(
            [Item(24.0, 12.0), Item(13.0, 7.0), Item(23.0, 11.0), Item(15.0, 8.0)],
            20.0,
        )
        oracle = brute_force_oracle(problem)
        result = solve_astar(problem, max_expanded_nodes=1)
        self.assertEqual(result.status, "max_expanded")
        _assert_feasible(problem, result)
        self.assertLessEqual(result.total_value, oracle.optimal_value)

    def test_time_limit_keeps_feasible_incumbent_not_better_than_oracle(self) -> None:
        problem = KnapsackProblem(
            [Item(24.0, 12.0), Item(13.0, 7.0), Item(23.0, 11.0), Item(15.0, 8.0)],
            20.0,
        )
        oracle = brute_force_oracle(problem)
        with patch("algorithms.astar.time.perf_counter", side_effect=[0.0] + [2.0] * 30):
            result = solve_astar(problem, time_limit_sec=1.0)
        self.assertEqual(result.status, "time_limit")
        _assert_feasible(problem, result)
        self.assertLessEqual(result.total_value, oracle.optimal_value)

    def test_exhaustion_at_node_budget_is_optimal_when_search_completes(self) -> None:
        problem = KnapsackProblem([Item(10.0, 2.0)], 1.0)
        oracle = brute_force_oracle(problem)
        result = solve_astar(problem, max_expanded_nodes=1)
        self.assertEqual(result.status, "optimal")
        self.assertEqual(result.total_value, oracle.optimal_value)

    @classmethod
    def tearDownClass(cls) -> None:
        n = len(cls.comparisons)
        mismatches = [row for row in cls.comparisons if not row["match"]]
        print(
            f"\nA* vs brute-force: {n} unbounded comparisons, "
            f"{len(mismatches)} mismatches, {len(cls.failures)} recorded failures"
        )
        if cls.failures:
            print("FAILURES:")
            for line in cls.failures:
                print(" ", line)


if __name__ == "__main__":
    unittest.main()
