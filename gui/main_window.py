"""Graphical User Interface and background Worker for 0/1 Knapsack.

Responsible member: TV4
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from algorithms.astar import solve_astar
from algorithms.firefly import FireflyConfig, solve_firefly
from core.dataset import generate_dataset, load_dataset_csv, load_dataset_json, validate_problem
from core.evaluation import evaluate_binary_solution
from core.knapsack import Item, KnapsackProblem, SolutionResult

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASETS_DIR = PROJECT_ROOT / "assets" / "datasets"

try:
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

    PYSIDE6_AVAILABLE = True
except ImportError:
    PYSIDE6_AVAILABLE = False

    class QThread:  # type: ignore[no-redef]
        def __init__(self, parent: Any = None) -> None:
            pass

        def start(self) -> None:
            pass

    class Signal:  # type: ignore[no-redef]
        def __init__(self, *types: Any) -> None:
            pass

        def emit(self, *args: Any) -> None:
            pass

        def connect(self, slot: Any) -> None:
            pass

    class QMainWindow:  # type: ignore[no-redef]
        def __init__(self, parent: Any = None) -> None:
            pass


class SolverWorker(QThread):
    """Background thread worker to execute Knapsack solvers asynchronously."""

    if PYSIDE6_AVAILABLE:
        finished = Signal(SolutionResult)
        compare_finished = Signal(object, object)
        error = Signal(str)
    else:
        finished = Signal(object)
        compare_finished = Signal(object, object)
        error = Signal(str)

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

    def run(self) -> None:
        try:
            if self.algorithm == "astar":
                result = solve_astar(
                    problem=self.problem,
                    time_limit_sec=self.astar_time_limit_sec,
                    max_expanded_nodes=self.astar_max_expanded_nodes,
                )
                self.finished.emit(result)
            elif self.algorithm == "firefly":
                result = solve_firefly(problem=self.problem, config=self.firefly_config)
                self.finished.emit(result)
            elif self.algorithm == "compare":
                astar_result = solve_astar(
                    problem=self.problem,
                    time_limit_sec=self.astar_time_limit_sec,
                    max_expanded_nodes=self.astar_max_expanded_nodes,
                )
                firefly_result = solve_firefly(problem=self.problem, config=self.firefly_config)
                self.compare_finished.emit(astar_result, firefly_result)
            else:
                raise ValueError(f"Unknown algorithm: {self.algorithm}")
        except Exception as exc:
            self.error.emit(str(exc))


if PYSIDE6_AVAILABLE:

    class ConvergenceCanvas(FigureCanvasQTAgg):
        def __init__(self, parent: QWidget | None = None) -> None:
            self.figure = Figure(figsize=(6.2, 3.4), layout="constrained")
            super().__init__(self.figure)
            self.setParent(parent)
            self.axes = self.figure.add_subplot(111)
            self._draw_empty()

        def _draw_empty(self) -> None:
            self.axes.clear()
            self.axes.set_title("Firefly convergence")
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
            self.axes.set_title("Firefly convergence")
            self.axes.set_xlabel("Iteration")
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
        self._astar_result: SolutionResult | None = None
        self._firefly_result: SolutionResult | None = None
        self.init_ui()

    def init_ui(self) -> None:
        if not PYSIDE6_AVAILABLE:
            return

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
        add_btn = QPushButton("Thêm dòng")
        del_btn = QPushButton("Xóa dòng")
        add_btn.clicked.connect(self._add_item_row)
        del_btn.clicked.connect(self._remove_item_row)
        row_btns.addWidget(add_btn)
        row_btns.addWidget(del_btn)
        items_layout.addLayout(row_btns)
        cap_form = QFormLayout()
        self.capacity_spin = QDoubleSpinBox()
        self.capacity_spin.setRange(0.01, 1e9)
        self.capacity_spin.setDecimals(4)
        self.capacity_spin.setValue(20.0)
        cap_form.addRow("Capacity W", self.capacity_spin)
        items_layout.addLayout(cap_form)
        left_layout.addWidget(items_group, 1)

        io_group = QGroupBox("Nạp / sinh dữ liệu")
        io_layout = QVBoxLayout(io_group)
        load_row = QHBoxLayout()
        load_json_btn = QPushButton("Tải JSON")
        load_csv_btn = QPushButton("Tải CSV")
        load_json_btn.clicked.connect(self._load_json)
        load_csv_btn.clicked.connect(self._load_csv)
        load_row.addWidget(load_json_btn)
        load_row.addWidget(load_csv_btn)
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
        gen_btn = QPushButton("Sinh dữ liệu")
        gen_btn.clicked.connect(self._generate_dataset)
        io_layout.addWidget(gen_btn)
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
        cfg_layout.addWidget(self.status_label)
        cfg_layout.addWidget(self.run_btn)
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
        if not PYSIDE6_AVAILABLE:
            return
        self.capacity_spin.setValue(float(problem.capacity))
        self.items_table.setRowCount(0)
        for item in problem.items:
            self._add_item_row(item.id, item.value, item.weight)

    def run_solver(self, algorithm: str) -> None:
        if self.problem is None:
            return
        if not PYSIDE6_AVAILABLE:
            return
        self._start_worker(algorithm)

    def on_solver_finished(self, result: SolutionResult) -> None:
        self._set_running(False)
        if result.algorithm_name == "astar":
            self._astar_result = result
            self._firefly_result = None
        else:
            self._firefly_result = result
        self._render_results()

    def on_solver_error(self, message: str) -> None:
        self._set_running(False)
        if PYSIDE6_AVAILABLE:
            QMessageBox.critical(self, "Lỗi thuật toán", message)
            self.status_label.setText("Lỗi.")

    def on_compare_finished(self, astar_result: SolutionResult, firefly_result: SolutionResult) -> None:
        self._set_running(False)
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
        self.problem = problem
        mode = str(self.mode_combo.currentData())
        self._start_worker(mode)

    def _start_worker(self, algorithm: str) -> None:
        if self.problem is None:
            return
        try:
            config = self._firefly_config()
        except ValueError as exc:
            if PYSIDE6_AVAILABLE:
                QMessageBox.warning(self, "Tham số Firefly không hợp lệ", str(exc))
            return
        self._astar_result = None
        self._firefly_result = None
        self.worker = SolverWorker(
            problem=self.problem,
            algorithm=algorithm,
            firefly_config=config,
            astar_time_limit_sec=float(self.astar_time_spin.value()) if PYSIDE6_AVAILABLE else 5.0,
            astar_max_expanded_nodes=int(self.astar_nodes_spin.value()) if PYSIDE6_AVAILABLE else 100_000,
            parent=self if PYSIDE6_AVAILABLE else None,
        )
        self.worker.finished.connect(self.on_solver_finished)
        self.worker.error.connect(self.on_solver_error)
        if PYSIDE6_AVAILABLE:
            self.worker.compare_finished.connect(self.on_compare_finished)
        self._set_running(True)
        self.worker.start()

    def _set_running(self, running: bool) -> None:
        if not PYSIDE6_AVAILABLE:
            return
        self.run_btn.setEnabled(not running)
        self.status_label.setText("Đang chạy..." if running else "Hoàn tất.")

    def _firefly_config(self) -> FireflyConfig:
        if not PYSIDE6_AVAILABLE:
            return FireflyConfig()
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
        if not PYSIDE6_AVAILABLE:
            return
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
        if not PYSIDE6_AVAILABLE:
            return self.problem
        items: list[Item] = []
        try:
            for row in range(self.items_table.rowCount()):
                item_id = self._cell_text(row, 0)
                value = float(self._cell_text(row, 1))
                weight = float(self._cell_text(row, 2))
                items.append(Item(value=value, weight=weight, id=item_id))
            problem = KnapsackProblem(
                items=items,
                capacity=float(self.capacity_spin.value()),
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
        lines = [
            f"Thuật toán: {result.algorithm_name}",
            f"status: {result.status}",
            f"total_value: {result.total_value}",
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
        if not PYSIDE6_AVAILABLE or self.problem is None:
            return
        blocks: list[str] = []
        display = self._firefly_result or self._astar_result
        if self._astar_result is not None and self._firefly_result is not None:
            blocks.append(self._format_result(self._astar_result, self.problem))
            blocks.append("")
            blocks.append(self._format_result(self._firefly_result, self.problem))
            if self._astar_result.total_value > 0:
                gap = (
                    (self._astar_result.total_value - self._firefly_result.total_value)
                    / self._astar_result.total_value
                    * 100.0
                )
                blocks.append("")
                blocks.append(f"optimality_gap % (so với A*): {gap:.4f}")
            display = self._firefly_result
        elif display is not None:
            blocks.append(self._format_result(display, self.problem))

        self.result_text.setPlainText("\n".join(blocks))
        if display is not None:
            self._fill_selected_table(display, self.problem)

        history: list[float] = []
        if self._firefly_result is not None:
            raw = self._firefly_result.metrics.get("convergence_history", [])
            if isinstance(raw, list):
                history = [float(v) for v in raw]
        astar_ref = None if self._astar_result is None else float(self._astar_result.total_value)
        self.canvas.plot_history(history, astar_ref)
        self.status_label.setText("Hoàn tất.")
