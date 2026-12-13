"""Export bundles are isolated, complete, and preserve historical artifacts."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.benchmark import export_benchmark_results, summarize_benchmark


def records():
    common = dict(problem_id="export-test", problem_name="export", num_items=2,
                  capacity=3.0, total_weight=2.0, is_feasible=True,
                  execution_time_ms=1.0, run_id=0)
    return [dict(common, algorithm="astar", status="optimal", total_value=40.0),
            dict(common, algorithm="firefly", status="max_iter", total_value=20.0)]


def snapshot(directory):
    return {str(path.relative_to(directory)): path.read_bytes()
            for path in Path(directory).rglob("*") if path.is_file()}


class TestBenchmarkExport(unittest.TestCase):
    def assert_bundle(self, paths, rows):
        parents = {Path(value).parent for key, value in paths.items() if key != "plot_dir"}
        self.assertEqual(len(parents), 1)
        run_dir = parents.pop()
        self.assertTrue(run_dir.name.startswith("run-"))
        for csv_key, json_key, expected in (
            ("csv_path", "json_path", rows),
            ("summary_csv_path", "summary_json_path", summarize_benchmark(rows)),
        ):
            self.assertEqual(json.loads(Path(paths[json_key]).read_text()), expected)
            with Path(paths[csv_key]).open(newline="") as stream:
                csv_rows = list(csv.DictReader(stream))
            self.assertEqual(csv_rows, [
                {key: "" if value is None else str(value) for key, value in row.items()}
                for row in expected
            ])
            if not expected:
                self.assertEqual(Path(paths[csv_key]).read_bytes(), b"")
        pngs = list(run_dir.glob("*.png"))
        if rows:
            self.assertEqual(paths["plot_dir"], str(run_dir))
            self.assertEqual({p.name for p in pngs}, {
                "runtime_vs_n.png", "quality_vs_n.png", "optimality_gap_vs_n.png",
                "fa_convergence_endpoint.png",
            })
            for png in pngs:
                self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        else:
            self.assertNotIn("plot_dir", paths)
            self.assertEqual(pngs, [])
        return run_dir

    def test_export_with_data(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = self.assert_bundle(export_benchmark_results(records(), directory), records())
            self.assertEqual(list(Path(directory).iterdir()), [run_dir])

    def test_empty_export_preserves_legacy_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("benchmark_records.csv", "benchmark_records.json",
                         "benchmark_summary.csv", "benchmark_summary.json", "runtime_vs_n.png"):
                (root / name).write_bytes(b"historical evidence")
            before = snapshot(root)
            paths = export_benchmark_results([], directory)
            self.assert_bundle(paths, [])
            after = snapshot(root)
            self.assertEqual({name: after[name] for name in before}, before)

    def test_failure_mid_export_does_not_publish_or_change_history(self):
        def fail_plot(rows, summaries, staging):
            (staging / "runtime_vs_n.png").write_bytes(b"partial PNG")
            raise OSError("plot failed")

        for failure in ("json", "plot", "publish"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                export_benchmark_results([], directory)
                evidence = Path(directory) / "audit_evidence"
                evidence.mkdir()
                (evidence / "existing.txt").write_bytes(b"do not overwrite")
                before = snapshot(directory)
                entries = set(Path(directory).iterdir())
                if failure == "json":
                    original_dump = json.dump
                    calls = 0

                    def fail_second_dump(value, stream, **kwargs):
                        nonlocal calls
                        calls += 1
                        if calls == 2:
                            stream.write("partial JSON")
                            raise OSError("JSON failed")
                        return original_dump(value, stream, **kwargs)

                    injected = patch("experiments.benchmark.json.dump", side_effect=fail_second_dump)
                elif failure == "plot":
                    injected = patch("experiments.benchmark._save_plots", side_effect=fail_plot)
                else:
                    injected = patch.object(Path, "rename", side_effect=OSError("publish failed"))
                with injected, self.assertRaises(OSError):
                    export_benchmark_results(records(), directory)
                self.assertEqual(snapshot(directory), before)
                self.assertEqual(set(Path(directory).iterdir()), entries)
                self.assert_bundle(export_benchmark_results([], directory), [])

    def test_consecutive_data_empty_data_exports_have_distinct_bundles(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dirs = set()
            previous = {}
            for rows in (records(), [], records(), []):
                paths = export_benchmark_results(rows, directory)
                run_dir = self.assert_bundle(paths, rows)
                self.assertNotIn(run_dir, run_dirs)
                run_dirs.add(run_dir)
                current = snapshot(directory)
                self.assertEqual({name: current[name] for name in previous}, previous)
                previous = current
            self.assertEqual(set(Path(directory).iterdir()), run_dirs)

    def test_invalid_summary_does_not_create_partial_export(self):
        with tempfile.TemporaryDirectory() as directory:
            export_benchmark_results([], directory)
            before = snapshot(directory)
            entries = set(Path(directory).iterdir())
            with self.assertRaisesRegex(ValueError, "problem_id"):
                export_benchmark_results([{"algorithm": "astar"}], directory)
            self.assertEqual(snapshot(directory), before)
            self.assertEqual(set(Path(directory).iterdir()), entries)


if __name__ == "__main__":
    unittest.main()
