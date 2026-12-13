"""Lifecycle tests: close the GUI while a solver thread is running.

Responsible member: TV4
Prefer a real Qt subprocess so abort (QThread destroyed while running) is visible.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

_CLOSE_WHILE_RUNNING = textwrap.dedent(
    """
    import os
    import sys
    import time
    from pathlib import Path

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(Path({root!r})))

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from core.knapsack import Item, KnapsackProblem, SolutionResult
    from gui.main_window import KnapsackMainWindow

    app = QApplication(sys.argv)
    window = KnapsackMainWindow()
    problem = KnapsackProblem(
        [Item(10.0, 5.0), Item(20.0, 8.0)],
        capacity=10.0,
        name="lifecycle",
    )
    window.problem = problem
    window.astar_time_spin.setValue(30.0)
    window.fa_time_spin.setValue(30.0)
    window.fa_iter_spin.setValue(10_000)
    window.fa_pop_spin.setValue(20)

    mode = sys.argv[1]
    started = time.perf_counter()

    def slow_result():
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 8.0:
            if window.worker is not None and window.worker.isInterruptionRequested():
                break
            time.sleep(0.02)
        return SolutionResult(
            algorithm_name="astar" if mode != "firefly" else "firefly",
            selected_indices=[],
            binary_vector=[0, 0],
            total_value=0.0,
            total_weight=0.0,
            is_feasible=True,
            execution_time_ms=1.0,
            status="time_limit",
        )

    import algorithms.astar as astar_mod
    import algorithms.firefly as firefly_mod

    def fake_astar(*_a, stop_check=None, **_k):
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 8.0:
            if callable(stop_check) and stop_check():
                break
            time.sleep(0.02)
        return slow_result()

    def fake_firefly(*_a, stop_check=None, **_k):
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 8.0:
            if callable(stop_check) and stop_check():
                break
            time.sleep(0.02)
        return SolutionResult(
            algorithm_name="firefly",
            selected_indices=[],
            binary_vector=[0, 0],
            total_value=0.0,
            total_weight=0.0,
            is_feasible=True,
            execution_time_ms=1.0,
            status="time_limit",
        )

    astar_mod.solve_astar = fake_astar
    firefly_mod.solve_firefly = fake_firefly
    import gui.main_window as gw
    gw.solve_astar = fake_astar
    gw.solve_firefly = fake_firefly

    window._start_worker(mode)

    def close_soon():
        window.close()
        QTimer.singleShot(50, app.quit)

    QTimer.singleShot(150, close_soon)
    QTimer.singleShot(8000, app.quit)
    code = app.exec()
    elapsed = time.perf_counter() - started
    if elapsed > 6.0:
        print("HANG elapsed", elapsed, file=sys.stderr)
        sys.exit(2)
    sys.exit(0 if code in (0, 1) else code)
    """
).format(root=str(PROJECT_ROOT))


class TestCloseWhileSolverRunning(unittest.TestCase):
    def _run_mode(self, mode: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env.setdefault("QT_QPA_PLATFORM", "offscreen")
        env["PYTHONPATH"] = str(PROJECT_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-c", _CLOSE_WHILE_RUNNING, mode],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def test_close_during_astar_does_not_abort(self) -> None:
        proc = self._run_mode("astar")
        self.assertNotEqual(proc.returncode, -6, proc.stderr)
        self.assertNotEqual(proc.returncode, 134, proc.stderr)
        self.assertNotIn("Destroyed while thread is still running", proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_close_during_firefly_does_not_abort(self) -> None:
        proc = self._run_mode("firefly")
        self.assertNotIn("Destroyed while thread is still running", proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_close_during_compare_does_not_abort(self) -> None:
        proc = self._run_mode("compare")
        self.assertNotIn("Destroyed while thread is still running", proc.stderr)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
