"""Missing benchmark gaps stay missing in tables, exports and plotted series."""
import csv
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from matplotlib.axes import Axes
from experiments.benchmark import summarize_benchmark, export_benchmark_results


def rows(status="optimal", value=40.0):
    common = dict(problem_id="test-id", problem_name="gap", num_items=2,
                  capacity=3.0, total_weight=2.0, is_feasible=True,
                  execution_time_ms=1.0, run_id=0)
    return [dict(common, algorithm="astar", status=status, total_value=value),
            dict(common, algorithm="firefly", status="max_iter", total_value=value / 2)]


class TestBenchmarkGap(unittest.TestCase):
    def test_optimal_reference(self):
        summary = summarize_benchmark(rows())[0]
        self.assertEqual(summary["optimality_gap_pct"], 50.0)
        self.assertTrue(summary["gap_available"])
        self.assertEqual(summary["reference_kind"], "optimal")
        self.assertIsNone(summary["best_known_difference_pct"])

    def test_unproven_reference_is_only_best_known(self):
        for status in ("time_limit", "max_expanded"):
            with self.subTest(status=status):
                summary = summarize_benchmark(rows(status))[0]
                self.assertIsNone(summary["optimality_gap_pct"])
                self.assertFalse(summary["gap_available"])
                self.assertEqual(summary["reference_kind"], "best_known")
                self.assertEqual(summary["best_known_difference_pct"], 50.0)

    def test_missing_reference_or_comparison_or_zero_denominator(self):
        for records in (rows()[1:], rows()[:1], rows(value=0.0)):
            with self.subTest(records=records):
                summary = summarize_benchmark(records)[0]
                self.assertIsNone(summary["optimality_gap_pct"])
                self.assertFalse(summary["gap_available"])
        self.assertEqual(summarize_benchmark(rows()[1:])[0]["reference_kind"], "unavailable")
        self.assertEqual(summarize_benchmark([]), [])

    def test_invalid_result_excluded_before_gap(self):
        for index in (0, 1):
            records = rows()
            records[index]["is_feasible"] = False
            with self.subTest(index=index), self.assertRaises(ValueError):
                summarize_benchmark(records)

    def test_export_null_blank_csv_and_nan_plot_not_zero(self):
        original = Axes.plot
        gap_series = []

        def capture(ax, *args, **kwargs):
            if kwargs.get("marker") == "^":
                gap_series.extend(args[1])
            return original(ax, *args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Axes, "plot", capture):
                paths = export_benchmark_results(rows("time_limit"), directory)
            summary = json.loads(Path(paths["summary_json_path"]).read_text())[0]
            self.assertIsNone(summary["optimality_gap_pct"])
            with open(paths["summary_csv_path"], newline="") as stream:
                record = next(csv.DictReader(stream))
            self.assertEqual(record["optimality_gap_pct"], "")
            self.assertEqual(record["gap_available"], "False")
        self.assertEqual(len(gap_series), 1)
        self.assertTrue(math.isnan(gap_series[0]))


if __name__ == "__main__":
    unittest.main()
