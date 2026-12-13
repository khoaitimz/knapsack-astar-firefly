"""GUI dataset snapshot, job identity, and capacity round-trip (G02, G03)."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from core.knapsack import Item, KnapsackProblem, SolutionResult
from gui.main_window import KnapsackMainWindow


def _result(n_items: int, *, value: float, algorithm: str = "astar") -> SolutionResult:
    bits = [1] + [0] * (n_items - 1)
    return SolutionResult(
        algorithm_name=algorithm,
        selected_indices=[0],
        binary_vector=bits,
        total_value=value,
        total_weight=1.0,
        is_feasible=True,
        execution_time_ms=1.0,
        status="optimal",
    )


class TestGuiDatasetJobs(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.window = KnapsackMainWindow()
        self.p4 = KnapsackProblem(
            [
                Item(10.0, 5.0, "a"),
                Item(20.0, 8.0, "b"),
                Item(15.0, 7.0, "c"),
                Item(12.0, 6.0, "d"),
            ],
            capacity=20.0,
            name="four",
        )
        self.p1 = KnapsackProblem([Item(3.0, 1.0, "only")], capacity=5.0, name="one")
        self.p4b = KnapsackProblem(
            [
                Item(1.0, 1.0, "w"),
                Item(1.0, 1.0, "x"),
                Item(1.0, 1.0, "y"),
                Item(1.0, 1.0, "z"),
            ],
            capacity=2.0,
            name="four_b",
        )

    def tearDown(self) -> None:
        self.window.close()

    def test_switch_dataset_while_running_keeps_job_snapshot(self) -> None:
        self.window.set_problem(self.p4)
        self.window._job_problem = self.window._snapshot_problem(self.p4)
        self.window._active_job_id = 7
        self.window._set_running(True)
        self.window.set_problem(self.p1)
        self.assertEqual(self.window.problem.num_items, 1)
        self.window.on_solver_finished(_result(4, value=10.0), job_id=7)
        self.assertEqual(self.window._job_problem.num_items, 4)
        self.assertEqual(self.window._astar_result.binary_vector, [1, 0, 0, 0])
        self.assertIn("total_value: 10.0", self.window.result_text.toPlainText())

    def test_same_length_datasets_are_not_cross_bound(self) -> None:
        self.window.set_problem(self.p4)
        self.window._job_problem = self.window._snapshot_problem(self.p4)
        self.window._active_job_id = 3
        self.window.set_problem(self.p4b)
        self.window.on_solver_finished(_result(4, value=10.0), job_id=3)
        self.assertEqual(self.window._job_problem.name, "four")
        self.assertEqual(self.window.problem.name, "four_b")
        self.assertEqual(self.window.selected_table.item(0, 1).text(), "a")

    def test_stale_job_does_not_overwrite_newer_result(self) -> None:
        self.window.set_problem(self.p4b)
        self.window._job_problem = self.window._snapshot_problem(self.p4b)
        self.window._active_job_id = 2
        self.window._astar_result = _result(4, value=2.0)
        self.window.on_solver_finished(_result(4, value=99.0), job_id=1)
        self.assertEqual(self.window._astar_result.total_value, 2.0)

    def test_sequential_runs_use_each_dataset_capacity(self) -> None:
        first = KnapsackProblem([Item(10.0, 1.0)], capacity=4.0, name="cap4")
        second = KnapsackProblem([Item(10.0, 1.0)], capacity=9.0, name="cap9")
        self.window.set_problem(first)
        rebuilt = self.window._problem_from_table()
        self.assertEqual(rebuilt.capacity, 4.0)
        self.window._job_problem = self.window._snapshot_problem(first)
        self.window._active_job_id = 1
        self.window.on_solver_finished(_result(1, value=10.0), job_id=1)
        self.assertEqual(self.window._job_problem.capacity, 4.0)

        self.window.set_problem(second)
        rebuilt = self.window._problem_from_table()
        self.assertEqual(rebuilt.capacity, 9.0)
        self.window._job_problem = self.window._snapshot_problem(rebuilt)
        self.window._active_job_id = 2
        self.window.on_solver_finished(_result(1, value=10.0), job_id=2)
        self.assertEqual(self.window._job_problem.capacity, 9.0)
        self.assertNotEqual(self.window._job_problem.capacity, 4.0)

    def test_capacity_round_trip_not_silently_clamped(self) -> None:
        cases = (1e-4, 1e12, 0.123456789)
        with patch("gui.main_window.QMessageBox.warning"):
            for capacity in cases:
                with self.subTest(capacity=capacity):
                    problem = KnapsackProblem(
                        [Item(1.0, 1e-5 if capacity < 1.0 else 1.0)],
                        capacity=capacity,
                        name="cap",
                    )
                    self.window.set_problem(problem)
                    rebuilt = self.window._problem_from_table()
                    self.assertEqual(rebuilt.capacity, capacity)
                    self.assertEqual(self.window._capacity_exact, capacity)
                    self.assertEqual(float(self.window.capacity_edit.text()), capacity)

    def test_add_row_button_does_not_use_clicked_bool_as_id(self) -> None:
        before = self.window.items_table.rowCount()
        self.window.add_item_btn.click()
        self.window.add_item_btn.click()
        self.assertEqual(self.window.items_table.rowCount(), before + 2)
        for offset in (0, 1):
            row = before + offset
            item_id = self.window.items_table.item(row, 0).text()
            self.assertNotEqual(item_id, "False")
            self.assertNotEqual(item_id, "True")
            self.assertEqual(item_id, "")
            self.assertEqual(self.window.items_table.item(row, 1).text(), "1.0")
            self.assertEqual(self.window.items_table.item(row, 2).text(), "1.0")
        rebuilt = self.window._problem_from_table()
        self.assertIsNotNone(rebuilt)
        self.assertEqual(rebuilt.items[-1].id, f"item_{rebuilt.num_items - 1}")
        self.assertEqual(rebuilt.items[-1].value, 1.0)
        self.assertEqual(rebuilt.items[-1].weight, 1.0)


if __name__ == "__main__":
    unittest.main()
