"""Public solver-start API: one worker at a time, cleanup, cancel without terminate."""

from __future__ import annotations

import os
import time
import unittest
from threading import Event
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QThread, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from core.knapsack import Item, KnapsackProblem, SolutionResult
from gui import main_window as gw
from gui.main_window import KnapsackMainWindow, _LIVE_WORKERS


def _ok_result() -> SolutionResult:
    return SolutionResult(
        algorithm_name="astar",
        selected_indices=[0],
        binary_vector=[1, 0],
        total_value=10.0,
        total_weight=5.0,
        is_feasible=True,
        execution_time_ms=1.0,
        status="optimal",
    )


def _slow_astar(*_a, stop_check=None, **_k):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 4.0:
        if callable(stop_check) and stop_check():
            break
        time.sleep(0.02)
    return _ok_result()


def _fast_astar(*_a, stop_check=None, **_k):
    return _ok_result()


def _boom_astar(*_a, stop_check=None, **_k):
    raise RuntimeError("solver exploded")


def _pump(app: QApplication, predicate, timeout_sec: float = 3.0) -> None:
    deadline = time.perf_counter() + timeout_sec
    while time.perf_counter() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("timed out waiting for GUI worker state")


class TestGuiWorkerLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.window = KnapsackMainWindow()
        self.window.set_problem(
            KnapsackProblem(
                [Item(10.0, 5.0), Item(20.0, 8.0)],
                capacity=10.0,
                name="worker_api",
            )
        )

    def tearDown(self) -> None:
        if self.window.worker is not None and self.window.worker.isRunning():
            self.window.cancel_solver()
            self.window.worker.wait(2000)
        self.window.close()
        self.app.processEvents()

    def test_success_releases_worker(self) -> None:
        with patch.object(gw, "solve_astar", _fast_astar):
            self.window.run_solver("astar")
            _pump(self.app, lambda: self.window.worker is None)
        self.assertFalse(self.window.is_solver_busy())
        self.assertIsNone(self.window.worker)
        self.assertEqual(self.window._astar_result.total_value, 10.0)
        self.assertTrue(self.window.run_btn.isEnabled())
        self.assertFalse(self.window.cancel_btn.isEnabled())

    def test_error_releases_worker(self) -> None:
        with (
            patch.object(gw, "solve_astar", _boom_astar),
            patch.object(QMessageBox, "critical", return_value=QMessageBox.StandardButton.Ok),
        ):
            self.window.run_solver("astar")
            _pump(self.app, lambda: self.window.worker is None)
        self.assertFalse(self.window.is_solver_busy())
        self.assertEqual(self.window.status_label.text(), "Lỗi.")
        self.assertTrue(self.window.run_btn.isEnabled())
        self.assertFalse(self.window.cancel_btn.isEnabled())

    def test_cancel_does_not_use_terminate(self) -> None:
        with (
            patch.object(gw, "solve_astar", _slow_astar),
            patch.object(QThread, "terminate", autospec=True) as terminate,
        ):
            self.window.run_solver("astar")
            _pump(self.app, self.window.is_solver_busy, timeout_sec=1.0)
            job = self.window._active_job_id
            QTest.mouseClick(self.window.cancel_btn, Qt.MouseButton.LeftButton)
            _pump(self.app, lambda: not self.window.is_solver_busy())
            terminate.assert_not_called()
        self.assertEqual(self.window.status_label.text(), "Đã hủy.")
        self.assertEqual(job, 1)

    def test_cancel_button_keeps_run_disabled_until_worker_finishes(self) -> None:
        for mode, phase in (("astar", "astar"), ("firefly", "firefly"),
                            ("compare", "astar"), ("compare", "firefly")):
            with self.subTest(mode=mode, phase=phase):
                entered, observed_cancel, allow_return = Event(), Event(), Event()

                def cooperative_solver(*args, stop_check=None, **kwargs):
                    entered.set()
                    deadline = time.monotonic() + 3.0
                    while not stop_check() and time.monotonic() < deadline:
                        time.sleep(0.001)
                    if stop_check():
                        observed_cancel.set()
                        allow_return.wait(3.0)
                    return _ok_result()

                with (
                    patch.object(gw, "solve_astar", cooperative_solver if phase == "astar" else _fast_astar),
                    patch.object(gw, "solve_firefly", cooperative_solver if phase == "firefly" else _fast_astar),
                ):
                    try:
                        self.assertFalse(self.window.cancel_btn.isEnabled())
                        self.window.mode_combo.setCurrentIndex(self.window.mode_combo.findData(mode))
                        QTest.mouseClick(self.window.run_btn, Qt.MouseButton.LeftButton)
                        _pump(self.app, entered.is_set)
                        worker = self.window.worker
                        self.assertTrue(self.window.cancel_btn.isEnabled())
                        self.assertFalse(self.window.run_btn.isEnabled())

                        QTest.mouseClick(self.window.cancel_btn, Qt.MouseButton.LeftButton)
                        self.assertFalse(self.window.cancel_btn.isEnabled())
                        self.assertEqual(self.window.status_label.text(), "Đang hủy...")
                        gui_tick = Event()
                        QTimer.singleShot(0, gui_tick.set)
                        _pump(self.app, lambda: observed_cancel.is_set() and gui_tick.is_set())
                        QTest.mouseClick(self.window.run_btn, Qt.MouseButton.LeftButton)
                        self.window.run_solver(mode)
                        self.assertIs(self.window.worker, worker)
                        self.assertFalse(self.window.run_btn.isEnabled())
                    finally:
                        allow_return.set()
                    _pump(self.app, lambda: self.window.worker is None)
                    self.assertTrue(self.window.run_btn.isEnabled())
                    self.assertFalse(self.window.cancel_btn.isEnabled())
                    self.assertEqual(self.window.status_label.text(), "Đã hủy.")
                    self.assertIsNone(self.window._astar_result)
                    self.assertIsNone(self.window._firefly_result)

    def test_compare_cancel_restores_ui_and_precedes_thread_finished(self) -> None:
        entered = Event()
        events = []

        def cooperative_astar(*args, stop_check=None, **kwargs):
            entered.set()
            deadline = time.monotonic() + 3.0
            while not stop_check() and time.monotonic() < deadline:
                time.sleep(0.001)
            return _ok_result()

        with (
            patch.object(gw, "solve_astar", cooperative_astar),
            patch.object(gw, "solve_firefly") as firefly,
            patch.object(QThread, "terminate", autospec=True) as terminate,
        ):
            self.window.run_solver("compare")
            worker = self.window.worker
            job = self.window._active_job_id
            worker.cancelled.connect(
                lambda job_id: events.append(("cancelled", job_id)), Qt.ConnectionType.DirectConnection)
            worker.solver_finished.connect(
                lambda result: events.append(("success",)), Qt.ConnectionType.DirectConnection)
            worker.compare_finished.connect(
                lambda a, f: events.append(("compare",)), Qt.ConnectionType.DirectConnection)
            worker.error.connect(
                lambda message: events.append(("error", message)), Qt.ConnectionType.DirectConnection)
            worker.finished.connect(
                lambda: events.append(("thread_finished",)), Qt.ConnectionType.DirectConnection)
            _pump(self.app, entered.is_set)
            self.window.cancel_solver()
            self.window.cancel_solver()
            _pump(self.app, lambda: self.window.worker is None)
            firefly.assert_not_called()
            terminate.assert_not_called()
        self.assertEqual(events, [("cancelled", job), ("thread_finished",)])
        self.assertEqual(self.window.status_label.text(), "Đã hủy.")
        self.assertTrue(self.window.run_btn.isEnabled())
        self.assertTrue(self.window.load_csv_btn.isEnabled())
        self.assertIsNone(self.window._astar_result)
        self.assertIsNone(self.window._firefly_result)
        with patch.object(gw, "solve_astar", _fast_astar):
            self.window.run_solver("astar")
            _pump(self.app, lambda: self.window.worker is None)
        self.assertEqual(self.window._active_job_id, job + 1)
        self.assertEqual(self.window._astar_result.total_value, 10.0)

    def test_consecutive_jobs_second_starts_after_first_finishes(self) -> None:
        with patch.object(gw, "solve_astar", _fast_astar):
            self.window.run_solver("astar")
            _pump(self.app, lambda: self.window.worker is None)
            first_id = self.window._active_job_id
            self.window.run_solver("astar")
            _pump(self.app, lambda: self.window.worker is None)
        self.assertEqual(self.window._active_job_id, first_id + 1)

    def test_burst_starts_only_one_worker(self) -> None:
        with patch.object(gw, "solve_astar", _slow_astar):
            self.window.run_solver("astar")
            first = self.window.worker
            self.assertIsNotNone(first)
            for _ in range(8):
                self.window.run_solver("astar")
                self.window._on_run_clicked()
            self.assertIs(self.window.worker, first)
            self.assertEqual(self.window._active_job_id, 1)
            self.window.cancel_solver()
            _pump(self.app, lambda: not self.window.is_solver_busy())
        self.assertEqual(len(_LIVE_WORKERS), 0)


class TestSolverWorkerTerminalSignals(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_cancellation_paths_emit_only_one_outcome(self) -> None:
        cases = [(mode, stage, raises)
                 for mode, stage in (("astar", "before"), ("firefly", "before"),
                                     ("compare", "before"), ("astar", "astar"),
                                     ("firefly", "firefly"), ("compare", "astar"),
                                     ("compare", "firefly"))
                 for raises in (False, True)]
        for job, (mode, stage, raises) in enumerate(cases, start=70):
            with self.subTest(mode=mode, stage=stage, raises=raises):
                worker = gw.SolverWorker(KnapsackProblem([Item(10, 5)], 5), algorithm=mode)
                worker.job_id = job
                interrupted = stage == "before"
                events = []
                worker.cancelled.connect(lambda value: events.append(("cancelled", value)))
                worker.solver_finished.connect(lambda result: events.append(("success",)))
                worker.compare_finished.connect(lambda a, f: events.append(("compare",)))
                worker.error.connect(lambda message: events.append(("error", message)))

                def solve(name):
                    def solver(*args, **kwargs):
                        nonlocal interrupted
                        if stage == name:
                            interrupted = True
                            if raises:
                                raise RuntimeError("exception during cancellation")
                        return _ok_result()
                    return solver

                with (
                    patch.object(worker, "isInterruptionRequested", side_effect=lambda: interrupted),
                    patch.object(gw, "solve_astar", side_effect=solve("astar")) as astar,
                    patch.object(gw, "solve_firefly", side_effect=solve("firefly")) as firefly,
                ):
                    worker.run()
                self.assertEqual(events, [("cancelled", job)])
                self.assertEqual(astar.call_count, int(stage != "before" and mode != "firefly"))
                self.assertEqual(firefly.call_count, int(
                    stage != "before" and (mode == "firefly" or
                                           (mode == "compare" and stage == "firefly"))))

    def test_late_cancellation_does_not_add_a_second_outcome(self) -> None:
        for mode in ("astar", "firefly", "compare"):
            for raises in (False, True):
                with self.subTest(mode=mode, raises=raises):
                    worker = gw.SolverWorker(KnapsackProblem([Item(10, 5)], 5), algorithm=mode)
                    interrupted = False
                    events = []

                    def terminal(name):
                        def record(*args):
                            nonlocal interrupted
                            events.append(name)
                            # A request arriving after the outcome was committed
                            # must not turn it into success/error plus cancelled.
                            interrupted = True
                        return record

                    worker.solver_finished.connect(terminal("success"))
                    worker.compare_finished.connect(terminal("compare"))
                    worker.error.connect(terminal("error"))
                    worker.cancelled.connect(terminal("cancelled"))
                    with (
                        patch.object(worker, "isInterruptionRequested", side_effect=lambda: interrupted),
                        patch.object(gw, "solve_astar", return_value=_ok_result(),
                                     side_effect=RuntimeError("boom") if raises else None),
                        patch.object(gw, "solve_firefly", return_value=_ok_result(),
                                     side_effect=RuntimeError("boom") if raises else None),
                    ):
                        worker.run()
                    self.assertEqual(events, ["error" if raises else
                                              "compare" if mode == "compare" else "success"])


if __name__ == "__main__":
    unittest.main()
