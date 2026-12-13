"""Benchmark content identity must not depend on a display name."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from algorithms.firefly import FireflyConfig
from core.knapsack import Item, KnapsackProblem
from experiments.benchmark import problem_fingerprint, run_benchmark, summarize_benchmark


class TestBenchmarkIdentity(unittest.TestCase):
    def test_different_datasets_with_same_name_stay_separate(self):
        problems = [
            KnapsackProblem([Item(10.0, 1.0, "a")], 1.0, name="same"),
            KnapsackProblem([Item(30.0, 1.0, "a")], 1.0, name="same"),
        ]
        records = run_benchmark(problems, FireflyConfig(
            population_size=2, max_iterations=1, coord_min=1.0, coord_max=2.0), fa_runs=2)
        summaries = summarize_benchmark(records)
        self.assertEqual(len(records), 6)
        self.assertEqual(len(summaries), 2)
        self.assertEqual({r["problem_name"] for r in summaries}, {"same"})
        self.assertEqual({r["astar_value"] for r in summaries}, {10.0, 30.0})
        self.assertEqual(len({r["problem_id"] for r in summaries}), 2)
        for summary in summaries:
            rows = [r for r in records if r["problem_id"] == summary["problem_id"]]
            self.assertEqual(len(rows), 3)
            self.assertEqual(summary["fa_runs"], 2)
            self.assertEqual(summary["fa_mean"], summary["astar_value"])
            self.assertEqual(summary["optimality_gap_pct"], 0.0)

    def test_identity_excludes_name_and_normalizes_numeric_types(self):
        first = KnapsackProblem([Item(10, 2, "Unicode, đèn")], 3, name="first")
        second = KnapsackProblem([Item(10.0, 2.0, "Unicode, đèn")], 3.0, name="renamed")
        self.assertEqual(problem_fingerprint(first), problem_fingerprint(second))
        self.assertEqual(problem_fingerprint(first), problem_fingerprint(first))

    def test_changes_in_capacity_values_weights_ids_and_order_change_identity(self):
        base = KnapsackProblem([Item(10, 2, "a"), Item(20, 3, "b")], 4)
        variants = [
            KnapsackProblem(base.items, 5),
            KnapsackProblem([Item(11, 2, "a"), base.items[1]], 4),
            KnapsackProblem([Item(10, 1, "a"), base.items[1]], 4),
            KnapsackProblem([Item(10, 2, "new"), base.items[1]], 4),
            KnapsackProblem(tuple(reversed(base.items)), 4),
        ]
        for variant in variants:
            with self.subTest(variant=variant):
                self.assertNotEqual(problem_fingerprint(base), problem_fingerprint(variant))

    def test_fingerprint_is_stable_in_another_process(self):
        problem = KnapsackProblem([Item(10, 2, "a")], 3)
        root = Path(__file__).resolve().parent.parent
        code = (
            "from core.knapsack import Item, KnapsackProblem; "
            "from experiments.benchmark import problem_fingerprint; "
            "print(problem_fingerprint(KnapsackProblem([Item(10,2,'a')],3)))"
        )
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = "random"
        proc = subprocess.run([sys.executable, "-c", code], cwd=root, env=env,
                              capture_output=True, text=True, timeout=30, check=True)
        self.assertEqual(proc.stdout.strip(), problem_fingerprint(problem))

    def test_legacy_records_are_not_silently_grouped_by_name(self):
        with self.assertRaisesRegex(ValueError, "problem_id"):
            summarize_benchmark([{"problem_name": "same", "algorithm": "astar"}])


if __name__ == "__main__":
    unittest.main()
