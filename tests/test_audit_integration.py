"""Post-audit integration verification, including previously uncovered boundaries."""
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from algorithms.firefly import FireflyConfig, attractiveness
from core.dataset import generate_dataset, load_dataset_csv, save_dataset_csv
from core.knapsack import SolutionResult
from experiments.benchmark import (
    export_benchmark_results, problem_fingerprint, run_benchmark, summarize_benchmark,
)
from gui.main_window import SolverWorker


class TestAuditIntegration(unittest.TestCase):
    def test_csv_to_benchmark_replays_non_timing_results(self):
        problem = generate_dataset(n_items=8, capacity_ratio=0.5, seed=123)
        config = FireflyConfig(population_size=6, max_iterations=5, seed=42,
                               time_limit_sec=30.0)
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "dataset.csv"
            save_dataset_csv(problem, str(csv_path))
            loaded = load_dataset_csv(str(csv_path))
            self.assertEqual(problem_fingerprint(problem), problem_fingerprint(loaded))
            first = run_benchmark([problem], config, fa_runs=3, astar_time_limit_sec=30)
            second = run_benchmark([loaded], config, fa_runs=3, astar_time_limit_sec=30)
            self.assertEqual([r["status"] for r in first], ["optimal"] + ["max_iter"] * 3)
            # CSV deliberately derives the display name from the filename (DATA.md).
            self.assertEqual(loaded.name, csv_path.stem)
            without_time = lambda rows: [
                {k: v for k, v in row.items() if "time" not in k and k != "problem_name"}
                for row in rows
            ]
            self.assertEqual(without_time(first), without_time(second))
            self.assertEqual(without_time(summarize_benchmark(first)),
                             without_time(summarize_benchmark(second)))
            one = export_benchmark_results(first, directory)
            two = export_benchmark_results(second, directory)
            self.assertNotEqual(one["csv_path"], two["csv_path"])
            self.assertTrue(Path(one["csv_path"]).is_file())
            self.assertTrue(Path(two["csv_path"]).is_file())

    def test_worker_forwards_timeout_in_all_modes(self):
        problem = generate_dataset(n_items=2, seed=1)
        def timeout_result(algorithm):
            return SolutionResult(
                algorithm_name=algorithm, binary_vector=[0, 0], selected_indices=[],
                total_value=0.0, total_weight=0.0, is_feasible=True,
                execution_time_ms=1.0, status="time_limit",
            )
        for mode in ("astar", "firefly", "compare"):
            with self.subTest(mode=mode):
                worker = SolverWorker(problem, algorithm=mode)
                results, errors = [], []
                worker.solver_finished.connect(results.append)
                worker.compare_finished.connect(lambda a, f: results.extend([a, f]))
                worker.error.connect(errors.append)
                with (patch("gui.main_window.solve_astar", return_value=timeout_result("astar")),
                      patch("gui.main_window.solve_firefly", return_value=timeout_result("firefly"))):
                    worker.run()
                self.assertEqual(errors, [])
                self.assertEqual(len(results), 2 if mode == "compare" else 1)
                self.assertTrue(all(r.status == "time_limit" for r in results))

    def test_worker_cancellation_emits_terminal_signal_in_all_modes(self):
        problem = generate_dataset(n_items=2, seed=1)
        for mode in ("astar", "firefly", "compare"):
            with self.subTest(mode=mode):
                worker = SolverWorker(problem, algorithm=mode)
                worker.job_id = 123
                cancelled, results, errors = [], [], []
                worker.cancelled.connect(cancelled.append)
                worker.solver_finished.connect(results.append)
                worker.compare_finished.connect(lambda a, f: results.extend([a, f]))
                worker.error.connect(errors.append)
                interrupted = False
                def solver(*args, **kwargs):
                    nonlocal interrupted
                    interrupted = True
                    return None
                with (patch.object(worker, "isInterruptionRequested", side_effect=lambda: interrupted),
                      patch("gui.main_window.solve_astar", side_effect=solver),
                      patch("gui.main_window.solve_firefly", side_effect=solver) as firefly):
                    worker.run()
                    if mode == "compare":
                        firefly.assert_not_called()
                self.assertEqual(results, [])
                self.assertEqual(errors, [])
                self.assertEqual(cancelled, [123])

    def test_firefly_attractiveness_retains_representable_scaled_value(self):
        # exp(-710) is nonzero; scaling by beta0 makes the result normal-sized.
        expected = 1e100 * math.exp(-710.0)
        actual = attractiveness(1e100, 710.0, [1.0], 1)
        self.assertGreater(expected, 0.0)
        self.assertTrue(math.isclose(actual, expected, rel_tol=1e-12, abs_tol=0.0),
                        f"actual={actual!r}, expected={expected!r}")


if __name__ == "__main__":
    unittest.main()
