"""Integration tests for dataset load, solvers, evaluation, and benchmark.

Responsible member: TV4
"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from algorithms.astar import solve_astar
from algorithms.firefly import FireflyConfig, solve_firefly
from core.dataset import generate_dataset, load_dataset_csv, load_dataset_json
from core.evaluation import evaluate_binary_solution
from core.knapsack import Item, KnapsackProblem, SolutionResult
from experiments.benchmark import export_benchmark_results, run_benchmark
from gui.main_window import KnapsackMainWindow, SolverWorker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_JSON = PROJECT_ROOT / "assets" / "datasets" / "sample_01.json"
SAMPLE_CSV = PROJECT_ROOT / "assets" / "datasets" / "sample_01.csv"


def _assert_feasible_result(problem: KnapsackProblem, result: SolutionResult) -> None:
    value, weight, feasible = evaluate_binary_solution(problem, result.binary_vector)
    if not result.is_feasible:
        raise AssertionError(f"{result.algorithm_name} returned an infeasible solution")
    if not feasible:
        raise AssertionError("evaluate_binary_solution marked the vector infeasible")
    if abs(result.total_value - value) > 1e-9:
        raise AssertionError("total_value mismatch against evaluate_binary_solution")
    if abs(result.total_weight - weight) > 1e-9:
        raise AssertionError("total_weight mismatch against evaluate_binary_solution")
    if len(result.binary_vector) != problem.num_items:
        raise AssertionError("binary_vector length mismatch")
    if result.total_weight > problem.capacity + 1e-9:
        raise AssertionError("weight exceeds capacity")


class TestCrossModuleImports(unittest.TestCase):
    def test_imports_and_types(self) -> None:
        self.assertTrue(callable(solve_astar))
        self.assertTrue(callable(solve_firefly))
        self.assertTrue(callable(run_benchmark))
        self.assertTrue(callable(export_benchmark_results))
        self.assertTrue(issubclass(SolverWorker, object))
        self.assertTrue(issubclass(KnapsackMainWindow, object))


class TestEndToEndSolvers(unittest.TestCase):
    def test_sample_json_and_csv_through_both_solvers(self) -> None:
        self.assertTrue(SAMPLE_JSON.is_file())
        self.assertTrue(SAMPLE_CSV.is_file())
        json_problem = load_dataset_json(str(SAMPLE_JSON))
        csv_problem = load_dataset_csv(str(SAMPLE_CSV))
        self.assertGreaterEqual(json_problem.num_items, 1)
        self.assertGreaterEqual(csv_problem.num_items, 1)

        for problem in (json_problem, csv_problem):
            astar_res = solve_astar(problem, time_limit_sec=2.0, max_expanded_nodes=10_000)
            fa_res = solve_firefly(
                problem,
                FireflyConfig(population_size=8, max_iterations=8, time_limit_sec=2.0, seed=7),
            )
            self.assertIsInstance(astar_res, SolutionResult)
            self.assertIsInstance(fa_res, SolutionResult)
            _assert_feasible_result(problem, astar_res)
            _assert_feasible_result(problem, fa_res)

    def test_generated_dataset_through_both_solvers(self) -> None:
        problem = generate_dataset(n_items=8, capacity_ratio=0.5, seed=21, name="integration_gen")
        astar_res = solve_astar(problem, time_limit_sec=2.0, max_expanded_nodes=20_000)
        fa_res = solve_firefly(
            problem,
            FireflyConfig(population_size=8, max_iterations=10, time_limit_sec=2.0, seed=3),
        )
        _assert_feasible_result(problem, astar_res)
        _assert_feasible_result(problem, fa_res)
        self.assertIn(astar_res.status, {"optimal", "time_limit", "max_expanded"})
        self.assertIn(fa_res.status, {"max_iter", "time_limit"})


class TestBenchmarkPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.problem = KnapsackProblem(
            items=[
                Item(value=10.0, weight=5.0, id="item_0"),
                Item(value=20.0, weight=8.0, id="item_1"),
            ],
            capacity=10.0,
            name="integration_prob",
        )

    def test_run_benchmark_and_export(self) -> None:
        records = run_benchmark(
            problems=[self.problem],
            firefly_config=FireflyConfig(population_size=10, max_iterations=5, seed=123),
            fa_runs=2,
            astar_time_limit_sec=1.0,
            astar_max_expanded_nodes=100,
        )

        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["algorithm"], "astar")
        self.assertEqual(records[1]["algorithm"], "firefly")
        self.assertEqual(records[2]["algorithm"], "firefly")
        self.assertTrue(records[0]["is_feasible"])
        self.assertTrue(records[1]["is_feasible"])

        with tempfile.TemporaryDirectory() as tmpdir:
            paths = export_benchmark_results(records, output_dir=tmpdir)
            self.assertTrue(Path(paths["csv_path"]).exists())
            self.assertTrue(Path(paths["json_path"]).exists())
            self.assertGreater(Path(paths["csv_path"]).stat().st_size, 0)
            self.assertGreater(Path(paths["json_path"]).stat().st_size, 0)
            self.assertTrue(Path(paths["plot_dir"], "runtime_vs_n.png").exists())
            self.assertTrue(Path(paths["plot_dir"], "quality_vs_n.png").exists())
            self.assertTrue(Path(paths["plot_dir"], "optimality_gap_vs_n.png").exists())

    def test_generated_small_suite_benchmark(self) -> None:
        problems = [
            generate_dataset(n_items=5, capacity_ratio=0.5, seed=1, name="tiny_a"),
            generate_dataset(n_items=6, capacity_ratio=0.4, seed=2, name="tiny_b"),
        ]
        records = run_benchmark(
            problems=problems,
            firefly_config=FireflyConfig(population_size=6, max_iterations=4, seed=11),
            fa_runs=2,
            astar_time_limit_sec=2.0,
            astar_max_expanded_nodes=5_000,
        )
        self.assertEqual(len(records), 6)
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = export_benchmark_results(records, output_dir=tmpdir)
            self.assertTrue(Path(paths["csv_path"]).is_file())
            self.assertTrue(Path(paths["json_path"]).is_file())
            self.assertTrue(Path(paths["summary_csv_path"]).is_file())

    def test_empty_problems_raise(self) -> None:
        with self.assertRaises(ValueError):
            run_benchmark(problems=[])
        with self.assertRaises(ValueError):
            run_benchmark(problems=[self.problem], fa_runs=0)

    def test_invalid_benchmark_types_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            run_benchmark(problems=[self.problem], fa_runs=True)
        with self.assertRaises(ValueError):
            run_benchmark(problems=[self.problem], fa_runs=1.5)
        with self.assertRaises(ValueError):
            run_benchmark(problems=[None])
        with self.assertRaises(ValueError):
            run_benchmark(problems=[self.problem], firefly_config={})
        with self.assertRaises(ValueError):
            run_benchmark(problems=[self.problem], astar_time_limit_sec=True)


class TestGuiOptimalityGapLabel(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _result(self, *, algorithm: str, value: float, status: str) -> SolutionResult:
        return SolutionResult(
            algorithm_name=algorithm,
            selected_indices=[0],
            binary_vector=[1, 0],
            total_value=value,
            total_weight=5.0,
            is_feasible=True,
            execution_time_ms=1.0,
            status=status,
        )

    def _render(self, astar: SolutionResult | None, firefly: SolutionResult | None) -> str:
        window = KnapsackMainWindow()
        window.problem = KnapsackProblem(
            [Item(10.0, 5.0), Item(20.0, 8.0)], capacity=10.0
        )
        window._astar_result = astar
        window._firefly_result = firefly
        window._render_results()
        text = window.result_text.toPlainText()
        window.close()
        return text

    def test_gap_when_astar_is_proven_optimal(self) -> None:
        text = self._render(
            self._result(algorithm="astar", value=40.0, status="optimal"),
            self._result(algorithm="firefly", value=30.0, status="max_iter"),
        )
        self.assertIn("optimality_gap % (A* đã chứng minh optimal): 25.0000", text)
        self.assertNotIn("không phải optimality gap", text)
        self.assertNotIn("chưa có dữ liệu", text)

    def test_max_expanded_is_best_known_not_optimality_gap(self) -> None:
        text = self._render(
            self._result(algorithm="astar", value=38.0, status="max_expanded"),
            self._result(algorithm="firefly", value=39.0, status="max_iter"),
        )
        self.assertIn("optimality_gap: không áp dụng", text)
        self.assertIn("chưa chứng minh optimal", text)
        self.assertIn("chênh lệch so với best-known hiện tại %", text)
        self.assertNotIn("optimality_gap % (A* đã chứng minh optimal)", text)
        self.assertNotRegex(text, r"optimality_gap.*\b0(\.0+)?\s*%")

    def test_time_limit_is_best_known_not_optimality_gap(self) -> None:
        text = self._render(
            self._result(algorithm="astar", value=38.0, status="time_limit"),
            self._result(algorithm="firefly", value=19.0, status="time_limit"),
        )
        self.assertIn("A* status=time_limit", text)
        self.assertIn("không phải optimality gap", text)
        self.assertNotIn("đã chứng minh optimal", text)

    def test_zero_optimal_value_is_missing_data_not_zero_percent(self) -> None:
        text = self._render(
            self._result(algorithm="astar", value=0.0, status="optimal"),
            self._result(algorithm="firefly", value=0.0, status="max_iter"),
        )
        self.assertIn("chưa có dữ liệu để tính", text)
        self.assertNotIn("optimality_gap % (A* đã chứng minh optimal)", text)
        self.assertNotIn("0.0000", text)

    def test_single_solver_has_no_gap_data(self) -> None:
        text = self._render(
            self._result(algorithm="astar", value=39.0, status="optimal"),
            None,
        )
        self.assertIn("chưa có dữ liệu để tính", text)
        self.assertIn("cần cả A*", text)


if __name__ == "__main__":
    unittest.main()
