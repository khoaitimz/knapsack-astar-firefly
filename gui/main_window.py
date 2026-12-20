"""Graphical User Interface and background Worker for 0/1 Knapsack.

Responsible member: TV4
"""

from __future__ import annotations

from pathlib import Path
import math
from typing import Any

from algorithms.astar import solve_astar
from algorithms.firefly import FireflyConfig, solve_firefly
from core.dataset import generate_dataset, load_dataset_csv, load_dataset_json, validate_problem
from core.evaluation import evaluate_binary_solution
from core.knapsack import Item, KnapsackProblem, SolutionResult

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASETS_DIR = PROJECT_ROOT / "assets" / "datasets"

# Workers detached on window close so QThread is not destroyed while run() lives.
_LIVE_WORKERS: set[QThread] = set()
_WORKER_WAIT_MS = 2000


def _format_capacity(value: float) -> str:
    return format(float(value), ".17g")


def comparison_lines(astar: SolutionResult, firefly: SolutionResult) -> list[str]:
    """Labels for A* vs Firefly. Optimality gap only if A* is proven optimal."""
    astar_value = astar.total_value
    firefly_value = firefly.total_value
    if astar_value is None or firefly_value is None:
        return ["optimality_gap: không hiển thị được vì tổng giá trị vượt miền float."]
    proven = astar.status == "optimal" and astar.is_feasible
    if proven and astar_value > 0.0:
        gap = (astar_value - firefly_value) / astar_value * 100.0
        return [
            f"optimality_gap % (A* đã chứng minh optimal): {gap:.4f}",
        ]
    if not proven and astar_value > 0.0:
        delta = (astar_value - firefly_value) / astar_value * 100.0
        return [
            "optimality_gap: không áp dụng "
            f"(A* status={astar.status}, chưa chứng minh optimal)",
            (
                "chênh lệch so với best-known hiện tại % "
                f"(không phải optimality gap): {delta:.4f}"
            ),
        ]
    return [
        "optimality_gap: chưa có dữ liệu để tính "
        f"(A* status={astar.status}, total_value={astar_value})",
    ]


def _parse_capacity_text(text: str) -> float | None:
    try:
        parsed = float(text.strip())
    except (TypeError, ValueError):
        return None
    if isinstance(parsed, bool) or not math.isfinite(parsed) or parsed <= 0.0:
        return None
    return parsed


class SolverWorker(QThread):
    """Background thread worker to execute Knapsack solvers asynchronously.

    Result signals are not named ``finished`` so they do not shadow QThread.finished.
    """

    solver_finished = Signal(SolutionResult)
    compare_finished = Signal(object, object)
    error = Signal(str)
    cancelled = Signal(int)

    def __init__(
        self,
        problem: KnapsackProblem,
        algorithm: str = "astar",
        firefly_config: FireflyConfig | None = None,
        astar_time_limit_sec: float = 5.0,
        astar_max_expanded_nodes: int = 100_000,
        parent: Any = None,
    ) -> None:
        super().__init__(parent)
        self.problem = problem
        self.algorithm = algorithm
        self.firefly_config = firefly_config
        self.astar_time_limit_sec = astar_time_limit_sec
        self.astar_max_expanded_nodes = astar_max_expanded_nodes
        self.job_id = 0

    def _stop_requested(self) -> bool:
        return self.isInterruptionRequested()

    def run(self) -> None:
        terminal_signal = None
        terminal_args = ()
        try:
            if not self.isInterruptionRequested():
                if self.algorithm == "astar":
                    result = solve_astar(
                        problem=self.problem,
                        time_limit_sec=self.astar_time_limit_sec,
                        max_expanded_nodes=self.astar_max_expanded_nodes,
                        stop_check=self._stop_requested,
                    )
                    terminal_signal, terminal_args = self.solver_finished, (result,)
                elif self.algorithm == "firefly":
                    result = solve_firefly(
                        problem=self.problem,
                        config=self.firefly_config,
                        stop_check=self._stop_requested,
                    )
                    terminal_signal, terminal_args = self.solver_finished, (result,)
                elif self.algorithm == "compare":
                    astar_result = solve_astar(
                        problem=self.problem,
                        time_limit_sec=self.astar_time_limit_sec,
                        max_expanded_nodes=self.astar_max_expanded_nodes,
                        stop_check=self._stop_requested,
                    )
                    if not self.isInterruptionRequested():
                        firefly_result = solve_firefly(
                            problem=self.problem,
                            config=self.firefly_config,
                            stop_check=self._stop_requested,
                        )
                        terminal_signal = self.compare_finished
                        terminal_args = (astar_result, firefly_result)
                else:
                    raise ValueError(f"Unknown algorithm: {self.algorithm}")
        except Exception as exc:
            terminal_signal, terminal_args = self.error, (str(exc),)

        # Commit exactly one job outcome; QThread.finished remains lifecycle-only.
        # Do not recheck interruption after emitting a success/error outcome.
        if self.isInterruptionRequested():
            self.cancelled.emit(self.job_id)
        elif terminal_signal is not None:
            terminal_signal.emit(*terminal_args)


class ConvergenceCanvas(FigureCanvasQTAgg):
    def __init__(self, parent: QWidget | None = None) -> None:
        self.figure = Figure(figsize=(6.2, 3.4), layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)
        self.axes = self.figure.add_subplot(111)
        self._draw_empty()

    def _draw_empty(self) -> None:
        self.axes.clear()
        self.axes.set_title("Convergence / Reference")
        self.axes.set_xlabel("Iteration")
        self.axes.set_ylabel("Best value")
        self.axes.grid(True, alpha=0.3)
        self.draw()

    def plot_history(
        self,
        history: list[float],
        astar_value: float | None = None,
    ) -> None:
        self.axes.clear()
        if history:
            xs = list(range(1, len(history) + 1))
            self.axes.plot(xs, history, color="#1f6aa5", marker="o", markersize=3, label="Firefly")
        if astar_value is not None:
            self.axes.axhline(
                astar_value,
                color="#c0392b",
                linestyle="--",
                linewidth=1.4,
                label=f"A* = {astar_value:.4g}",
            )
        if history:
            self.axes.set_title("Firefly convergence")
            self.axes.set_xlabel("Iteration")
        elif astar_value is not None:
            self.axes.set_title("A* optimal reference (non-iterative)")
            self.axes.set_xlabel("")
            self.axes.set_xticks([])
        else:
            self.axes.set_title("No iterative convergence data")
            self.axes.set_xlabel("")
            self.axes.set_xticks([])
        self.axes.set_ylabel("Best value")
        self.axes.grid(True, alpha=0.3)
        if history or astar_value is not None:
            self.axes.legend(loc="best")
        self.draw()


class KnapsackMainWindow(QMainWindow):
    """Main application window for Knapsack AI visual solver."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.problem: KnapsackProblem | None = None
        self.worker: SolverWorker | None = None
        self._closing = False
        self._active_job_id = 0
        self._next_job_id = 0
        self._job_problem: KnapsackProblem | None = None
        self._capacity_exact: float | None = None
        self._astar_result: SolutionResult | None = None
        self._firefly_result: SolutionResult | None = None
        self.init_ui()

    def init_ui(self) -> None:
        self.setWindowTitle("0/1 Knapsack Solver - A* Search & Firefly Algorithm")
        self.resize(1280, 820)

        root = QWidget(self)
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(10)

        title = QLabel("0/1 Knapsack AI Solver")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        outer.addWidget(title)
        outer.addWidget(QLabel("A* Search (exact)  ·  Firefly Algorithm (metaheuristic)"))

        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(splitter, 1)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)
        splitter.addWidget(left)

        items_group = QGroupBox("Vật phẩm (ID, value, weight)")
        items_layout = QVBoxLayout(items_group)
        self.items_table = QTableWidget(0, 3)
        self.items_table.setHorizontalHeaderLabels(["id", "value", "weight"])
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        items_layout.addWidget(self.items_table)
        row_btns = QHBoxLayout()
        self.add_item_btn = QPushButton("Thêm dòng")
        self.del_item_btn = QPushButton("Xóa dòng")
        self.add_item_btn.clicked.connect(lambda _checked=False: self._add_item_row())
        self.del_item_btn.clicked.connect(lambda _checked=False: self._remove_item_row())
        row_btns.addWidget(self.add_item_btn)
        row_btns.addWidget(self.del_item_btn)
        items_layout.addLayout(row_btns)
        cap_form = QFormLayout()
        self.capacity_edit = QLineEdit()
        self._capacity_exact = 20.0
        self.capacity_edit.setText(_format_capacity(20.0))
        self.capacity_edit.editingFinished.connect(self._on_capacity_edited)
        cap_form.addRow("Capacity W", self.capacity_edit)
        items_layout.addLayout(cap_form)
        left_layout.addWidget(items_group, 1)

        io_group = QGroupBox("Nạp / sinh dữ liệu")
        io_layout = QVBoxLayout(io_group)
        load_row = QHBoxLayout()
        self.load_json_btn = QPushButton("Tải JSON")
        self.load_csv_btn = QPushButton("Tải CSV")
        self.load_json_btn.clicked.connect(self._load_json)
        self.load_csv_btn.clicked.connect(self._load_csv)
        load_row.addWidget(self.load_json_btn)
        load_row.addWidget(self.load_csv_btn)
        io_layout.addLayout(load_row)
        gen_form = QFormLayout()
        self.n_items_spin = QSpinBox()
        self.n_items_spin.setRange(1, 500)
        self.n_items_spin.setValue(10)
        self.ratio_spin = QDoubleSpinBox()
        self.ratio_spin.setRange(0.01, 1.0)
        self.ratio_spin.setSingleStep(0.05)
        self.ratio_spin.setValue(0.5)
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(-1, 10_000_000)
        self.seed_spin.setValue(42)
        self.seed_spin.setSpecialValueText("None")
        gen_form.addRow("n_items", self.n_items_spin)
        gen_form.addRow("capacity_ratio", self.ratio_spin)
        gen_form.addRow("seed", self.seed_spin)
        io_layout.addLayout(gen_form)
        self.gen_btn = QPushButton("Sinh dữ liệu")
        self.gen_btn.clicked.connect(self._generate_dataset)
        io_layout.addWidget(self.gen_btn)
        left_layout.addWidget(io_group)

        cfg_group = QGroupBox("Thuật toán")
        cfg_layout = QVBoxLayout(cfg_group)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("A* Search", "astar")
        self.mode_combo.addItem("Firefly Algorithm", "firefly")
        self.mode_combo.addItem("So sánh cả hai (A* vs Firefly)", "compare")
        cfg_layout.addWidget(self.mode_combo)

        astar_form = QFormLayout()
        self.astar_time_spin = QDoubleSpinBox()
        self.astar_time_spin.setRange(0.1, 600.0)
        self.astar_time_spin.setValue(5.0)
        self.astar_nodes_spin = QSpinBox()
        self.astar_nodes_spin.setRange(1, 10_000_000)
        self.astar_nodes_spin.setValue(100_000)
        astar_form.addRow("A* time_limit_sec", self.astar_time_spin)
        astar_form.addRow("A* max_expanded_nodes", self.astar_nodes_spin)
        cfg_layout.addLayout(astar_form)

        fa_form = QFormLayout()
        self.fa_pop_spin = QSpinBox()
        self.fa_pop_spin.setRange(2, 500)
        self.fa_pop_spin.setValue(20)
        self.fa_iter_spin = QSpinBox()
        self.fa_iter_spin.setRange(1, 10_000)
        self.fa_iter_spin.setValue(100)
        self.fa_alpha_spin = QDoubleSpinBox()
        self.fa_alpha_spin.setRange(0.0, 10.0)
        self.fa_alpha_spin.setDecimals(4)
        self.fa_alpha_spin.setValue(0.5)
        self.fa_decay_spin = QDoubleSpinBox()
        self.fa_decay_spin.setRange(0.0001, 1.0)
        self.fa_decay_spin.setDecimals(4)
        self.fa_decay_spin.setValue(0.98)
        self.fa_beta_spin = QDoubleSpinBox()
        self.fa_beta_spin.setRange(0.0, 20.0)
        self.fa_beta_spin.setDecimals(4)
        self.fa_beta_spin.setValue(1.0)
        self.fa_gamma_spin = QDoubleSpinBox()
        self.fa_gamma_spin.setRange(0.0, 20.0)
        self.fa_gamma_spin.setDecimals(4)
        self.fa_gamma_spin.setValue(1.0)
        self.fa_time_spin = QDoubleSpinBox()
        self.fa_time_spin.setRange(0.1, 600.0)
        self.fa_time_spin.setValue(5.0)
        self.fa_seed_spin = QSpinBox()
        self.fa_seed_spin.setRange(-1, 10_000_000)
        self.fa_seed_spin.setValue(42)
        self.fa_seed_spin.setSpecialValueText("None")
        fa_form.addRow("FA population_size", self.fa_pop_spin)
        fa_form.addRow("FA max_iterations", self.fa_iter_spin)
        fa_form.addRow("FA alpha", self.fa_alpha_spin)
        fa_form.addRow("FA alpha_decay", self.fa_decay_spin)
        fa_form.addRow("FA beta0", self.fa_beta_spin)
        fa_form.addRow("FA gamma", self.fa_gamma_spin)
        fa_form.addRow("FA time_limit_sec", self.fa_time_spin)
        fa_form.addRow("FA seed", self.fa_seed_spin)
        cfg_layout.addLayout(fa_form)

        self.status_label = QLabel("Sẵn sàng.")
        self.run_btn = QPushButton("Chạy")
        self.run_btn.clicked.connect(self._on_run_clicked)
        self.cancel_btn = QPushButton("Hủy")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_solver)
        actions = QHBoxLayout()
        actions.addWidget(self.run_btn)
        actions.addWidget(self.cancel_btn)
        cfg_layout.addWidget(self.status_label)
        cfg_layout.addLayout(actions)
        left_layout.addWidget(cfg_group)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        splitter.addWidget(right)

        result_group = QGroupBox("Kết quả")
        result_layout = QVBoxLayout(result_group)
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        result_layout.addWidget(self.result_text)
        self.selected_table = QTableWidget(0, 4)
        self.selected_table.setHorizontalHeaderLabels(["index", "id", "value", "weight"])
        self.selected_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        result_layout.addWidget(self.selected_table)
        right_layout.addWidget(result_group, 1)

        chart_group = QGroupBox("Biểu đồ hội tụ")
        chart_layout = QVBoxLayout(chart_group)
        self.canvas = ConvergenceCanvas(chart_group)
        chart_layout.addWidget(self.canvas)
        right_layout.addWidget(chart_group)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)

        self._add_item_row("item_0", 24.0, 12.0)
        self._add_item_row("item_1", 13.0, 7.0)
        self._add_item_row("item_2", 23.0, 11.0)
        self._add_item_row("item_3", 15.0, 8.0)

    def set_problem(self, problem: KnapsackProblem) -> None:
        self.problem = problem
        self._capacity_exact = float(problem.capacity)
        self.capacity_edit.blockSignals(True)
        self.capacity_edit.setText(_format_capacity(self._capacity_exact))
        self.capacity_edit.blockSignals(False)
        displayed = _parse_capacity_text(self.capacity_edit.text())
        if displayed != self._capacity_exact:
            QMessageBox.warning(
                self,
                "Capacity không hiển thị đủ chính xác",
                (
                    f"Capacity gốc {self._capacity_exact!r} không biểu diễn được "
                    f"trên ô nhập (đang hiện {displayed!r}). "
                    "Solver vẫn dùng giá trị gốc cho đến khi bạn sửa ô Capacity."
                ),
            )
        self.items_table.setRowCount(0)
        for item in problem.items:
            self._add_item_row(item.id, item.value, item.weight)

    def is_solver_busy(self) -> bool:
        # Keep the job busy until the QThread.finished cleanup callback clears
        # the reference. Native thread state can turn false before queued GUI
        # terminal signals have been delivered.
        return self.worker is not None

    def run_solver(self, algorithm: str) -> None:
        if self.problem is None or self.is_solver_busy() or self._closing:
            return
        self._start_worker(algorithm)

    def cancel_solver(self) -> None:
        worker = self.worker
        if worker is None or not worker.isRunning() or worker.isInterruptionRequested():
            return
        worker.requestInterruption()
        self.cancel_btn.setEnabled(False)
        self.status_label.setText("Đang hủy...")

    def _job_is_current(self, job_id: int | None = None) -> bool:
        if self._closing:
            return False
        sender = self.sender()
        if job_id is None and isinstance(sender, SolverWorker):
            job_id = sender.job_id
        if job_id is None:
            job_id = self._active_job_id
        return job_id == self._active_job_id

    def on_solver_finished(self, result: SolutionResult, job_id: int | None = None) -> None:
        if not self._job_is_current(job_id):
            return
        self.cancel_btn.setEnabled(False)
        if result.algorithm_name == "astar":
            self._astar_result = result
            self._firefly_result = None
        else:
            self._firefly_result = result
        self._render_results()

    def on_solver_error(self, message: str, job_id: int | None = None) -> None:
        if not self._job_is_current(job_id):
            return
        self.cancel_btn.setEnabled(False)
        self.status_label.setText("Lỗi.")
        QMessageBox.critical(self, "Lỗi thuật toán", message)

    def on_solver_cancelled(self, job_id: int | None = None) -> None:
        if not self._job_is_current(job_id):
            return
        self.cancel_btn.setEnabled(False)
        self.status_label.setText("Đã hủy.")

    def on_compare_finished(
        self,
        astar_result: SolutionResult,
        firefly_result: SolutionResult,
        job_id: int | None = None,
    ) -> None:
        if not self._job_is_current(job_id):
            return
        self.cancel_btn.setEnabled(False)
        self._astar_result = astar_result
        self._firefly_result = firefly_result
        self._render_results()

    def _on_run_clicked(self) -> None:
        problem = self._problem_from_table()
        if problem is None:
            return
        ok, message = validate_problem(problem)
        if not ok:
            QMessageBox.warning(self, "Dữ liệu không hợp lệ", message)
            return
        if self.is_solver_busy():
            return
        self.problem = problem
        mode = str(self.mode_combo.currentData())
        self._start_worker(mode)

    def _snapshot_problem(self, problem: KnapsackProblem) -> KnapsackProblem:
        return KnapsackProblem(
            items=list(problem.items),
            capacity=float(problem.capacity),
            name=problem.name,
        )

    def _on_worker_thread_finished(self) -> None:
        worker = self.sender()
        if not isinstance(worker, SolverWorker):
            return
        _LIVE_WORKERS.discard(worker)
        if self.worker is worker:
            self.worker = None
            if not self._closing:
                self._set_running(False)
        self._disconnect_worker(worker)
        worker.deleteLater()

    def _start_worker(self, algorithm: str) -> None:
        if self.problem is None or self._closing or self.is_solver_busy():
            return
        try:
            config = self._firefly_config()
        except ValueError as exc:
            QMessageBox.warning(self, "Tham số Firefly không hợp lệ", str(exc))
            return
        self._next_job_id += 1
        self._active_job_id = self._next_job_id
        snapshot = self._snapshot_problem(self.problem)
        self._job_problem = snapshot
        self._astar_result = None
        self._firefly_result = None
        # Do not parent the thread to the window: destroying the window must
        # not destroy a still-running QThread.
        self.worker = SolverWorker(
            problem=snapshot,
            algorithm=algorithm,
            firefly_config=config,
            astar_time_limit_sec=float(self.astar_time_spin.value()),
            astar_max_expanded_nodes=int(self.astar_nodes_spin.value()),
            parent=None,
        )
        self.worker.job_id = self._active_job_id
        self.worker.solver_finished.connect(self.on_solver_finished)
        self.worker.error.connect(self.on_solver_error)
        self.worker.compare_finished.connect(self.on_compare_finished)
        self.worker.cancelled.connect(self.on_solver_cancelled)
        self.worker.finished.connect(self._on_worker_thread_finished)
        self._set_running(True)
        self.status_label.setText("Đang chạy...")
        self.worker.start()

    def _disconnect_worker(self, worker: SolverWorker) -> None:
        for signal, slot in (
            (worker.solver_finished, self.on_solver_finished),
            (worker.error, self.on_solver_error),
            (worker.compare_finished, self.on_compare_finished),
            (worker.cancelled, self.on_solver_cancelled),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def closeEvent(self, event: Any) -> None:
        self._closing = True
        worker = self.worker
        if worker is None:
            event.accept()
            return
        self._disconnect_worker(worker)
        worker.requestInterruption()
        if worker.isRunning():
            worker.wait(_WORKER_WAIT_MS)
        if worker.isRunning():
            _LIVE_WORKERS.add(worker)
        else:
            self.worker = None
        event.accept()

    def _set_running(self, running: bool) -> None:
        self.run_btn.setEnabled(not running)
        self.cancel_btn.setEnabled(running)
        self.load_json_btn.setEnabled(not running)
        self.load_csv_btn.setEnabled(not running)
        self.gen_btn.setEnabled(not running)
        self.add_item_btn.setEnabled(not running)
        self.del_item_btn.setEnabled(not running)
        self.items_table.setEnabled(not running)
        self.capacity_edit.setEnabled(not running)

    def _on_capacity_edited(self) -> None:
        parsed = _parse_capacity_text(self.capacity_edit.text())
        if parsed is None:
            QMessageBox.warning(
                self,
                "Dữ liệu không hợp lệ",
                "Capacity phải là số hữu hạn dương.",
            )
            self.capacity_edit.setText(_format_capacity(self._capacity_exact or 20.0))
            return
        self._capacity_exact = parsed
        self.capacity_edit.setText(_format_capacity(parsed))

    def _firefly_config(self) -> FireflyConfig:
        seed_val = int(self.fa_seed_spin.value())
        return FireflyConfig(
            population_size=int(self.fa_pop_spin.value()),
            max_iterations=int(self.fa_iter_spin.value()),
            alpha=float(self.fa_alpha_spin.value()),
            alpha_decay=float(self.fa_decay_spin.value()),
            beta0=float(self.fa_beta_spin.value()),
            gamma=float(self.fa_gamma_spin.value()),
            time_limit_sec=float(self.fa_time_spin.value()),
            seed=None if seed_val < 0 else seed_val,
        )

    def _add_item_row(self, item_id: str = "", value: float = 1.0, weight: float = 1.0) -> None:
        if isinstance(item_id, bool):
            item_id = ""
        row = self.items_table.rowCount()
        self.items_table.insertRow(row)
        self.items_table.setItem(row, 0, QTableWidgetItem(str(item_id)))
        self.items_table.setItem(row, 1, QTableWidgetItem(str(value)))
        self.items_table.setItem(row, 2, QTableWidgetItem(str(weight)))

    def _remove_item_row(self) -> None:
        row = self.items_table.currentRow()
        if row >= 0:
            self.items_table.removeRow(row)
        elif self.items_table.rowCount() > 0:
            self.items_table.removeRow(self.items_table.rowCount() - 1)

    def _cell_text(self, row: int, col: int) -> str:
        item = self.items_table.item(row, col)
        return "" if item is None else item.text().strip()

    def _problem_from_table(self) -> KnapsackProblem | None:
        items: list[Item] = []
        try:
            for row in range(self.items_table.rowCount()):
                item_id = self._cell_text(row, 0)
                value = float(self._cell_text(row, 1))
                weight = float(self._cell_text(row, 2))
                items.append(Item(value=value, weight=weight, id=item_id))
            capacity = (
                float(self._capacity_exact)
                if self._capacity_exact is not None
                else _parse_capacity_text(self.capacity_edit.text())
            )
            if capacity is None:
                raise ValueError("Capacity must be a positive finite number.")
            problem = KnapsackProblem(
                items=items,
                capacity=capacity,
                name="gui_instance",
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Dữ liệu không hợp lệ", str(exc))
            return None
        return problem

    def _load_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Tải dataset JSON",
            str(DATASETS_DIR),
            "JSON (*.json)",
        )
        if not path:
            return
        try:
            self.set_problem(load_dataset_json(path))
            self.status_label.setText(f"Đã nạp JSON: {Path(path).name}")
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Lỗi nạp JSON", str(exc))

    def _load_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Tải dataset CSV",
            str(DATASETS_DIR),
            "CSV (*.csv)",
        )
        if not path:
            return
        try:
            self.set_problem(load_dataset_csv(path))
            self.status_label.setText(f"Đã nạp CSV: {Path(path).name}")
        except (OSError, ValueError) as ext:
            QMessageBox.critical(self, "Lỗi nạp CSV", str(ext))

    def _generate_dataset(self) -> None:
        seed_val = int(self.seed_spin.value())
        try:
            problem = generate_dataset(
                n_items=int(self.n_items_spin.value()),
                capacity_ratio=float(self.ratio_spin.value()),
                seed=None if seed_val < 0 else seed_val,
                name="generated_gui",
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Không sinh được dữ liệu", str(exc))
            return
        self.set_problem(problem)
        self.status_label.setText(f"Đã sinh {problem.num_items} vật phẩm.")

    def _format_result(self, result: SolutionResult, problem: KnapsackProblem) -> str:
        value, weight, feasible = evaluate_binary_solution(problem, result.binary_vector)
        display_value = result.total_value if result.total_value is not None else "vượt miền float"
        lines = [
            f"Thuật toán: {result.algorithm_name}",
            f"status: {result.status}",
            f"total_value: {display_value}",
            f"total_weight / W: {result.total_weight} / {problem.capacity}",
            f"is_feasible: {result.is_feasible} (eval={feasible}, value={value}, weight={weight})",
            f"execution_time_ms: {result.execution_time_ms:.3f}",
            f"selected_indices: {result.selected_indices}",
            f"binary_vector: {result.binary_vector}",
        ]
        metrics = result.metrics
        for key in ("expanded_nodes", "generated_nodes", "pruned_nodes", "iterations"):
            if key in metrics:
                lines.append(f"metrics.{key}: {metrics[key]}")
        history = metrics.get("convergence_history")
        if isinstance(history, list) and history:
            lines.append(f"metrics.convergence_history: {len(history)} điểm, cuối = {history[-1]}")
        return "\n".join(lines)

    def _fill_selected_table(self, result: SolutionResult, problem: KnapsackProblem) -> None:
        self.selected_table.setRowCount(0)
        for index in result.selected_indices:
            item = problem[index]
            row = self.selected_table.rowCount()
            self.selected_table.insertRow(row)
            self.selected_table.setItem(row, 0, QTableWidgetItem(str(index)))
            self.selected_table.setItem(row, 1, QTableWidgetItem(item.id))
            self.selected_table.setItem(row, 2, QTableWidgetItem(str(item.value)))
            self.selected_table.setItem(row, 3, QTableWidgetItem(str(item.weight)))

    def _render_results(self) -> None:
        problem = self._job_problem or self.problem
        if problem is None:
            return
        blocks: list[str] = []
        display = self._firefly_result or self._astar_result
        if self._astar_result is not None and self._firefly_result is not None:
            blocks.append(self._format_result(self._astar_result, problem))
            blocks.append("")
            blocks.append(self._format_result(self._firefly_result, problem))
            blocks.append("")
            blocks.extend(
                comparison_lines(self._astar_result, self._firefly_result)
            )
            display = self._firefly_result
        elif display is not None:
            blocks.append(self._format_result(display, problem))
            blocks.append("")
            blocks.append(
                "optimality_gap: chưa có dữ liệu để tính "
                "(cần cả A* đã chạy và Firefly để so sánh)"
            )

        self.result_text.setPlainText("\n".join(blocks))
        if display is not None:
            self._fill_selected_table(display, problem)

        history: list[float] = []
        if self._firefly_result is not None:
            raw = self._firefly_result.metrics.get("convergence_history", [])
            if isinstance(raw, list):
                history = [math.nan if v is None else float(v) for v in raw]
        astar_ref = None
        if (
            self._astar_result is not None
            and self._astar_result.status == "optimal"
            and self._astar_result.total_value is not None
            and self._astar_result.total_value > 0
        ):
            astar_ref = float(self._astar_result.total_value)
        self.canvas.plot_history(history, astar_ref)
        self.status_label.setText("Hoàn tất.")
