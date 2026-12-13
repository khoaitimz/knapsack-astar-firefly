# INTERFACE CONTRACT – KNAPSACK AI PROJECT (A* & FIREFLY ALGORITHM)

Tài liệu đối chiếu với working tree sau các sửa lỗi audit, kiểm chứng ngày
14/12/2026; source nền là `78164e0`, chưa phải một commit phát hành mới.
Hai lỗi hậu kiểm còn mở được nêu rõ ở phần Firefly và GUI.

## 1. Cấu trúc và phụ thuộc

| Phạm vi | Nội dung | Phụ trách |
| :--- | :--- | :--- |
| `core/`, `assets/datasets/`, `tests/test_core.py` | Model, dataset, đánh giá/repair/bound | TV1 |
| `algorithms/astar.py`, `main.py`, `tests/test_astar.py`, `tests/test_main.py` | A*, CLI và entry point GUI | TV2 |
| `algorithms/firefly.py`, `tests/test_firefly.py` | Firefly và cấu hình | TV3 |
| `gui/`, `experiments/`, `tests/test_integration.py` | GUI, worker, benchmark, export | TV4 |

`core` chỉ dùng thư viện chuẩn và nội bộ core. Algorithms dùng core; Firefly
thêm NumPy. GUI dùng core/algorithms, PySide6 và Matplotlib. Experiments dùng
core/algorithms và Matplotlib; không gọi GUI. Không có vòng import gây lỗi
trong các thứ tự import đã kiểm tra.

Các `__init__.py` hiện export bằng eager import: import A* cũng nạp Firefly/
NumPy, import `experiments` nạp benchmark/pyplot, import `gui` cần đủ thư viện
GUI. Tên hàm/biến theo `snake_case`, class theo `PascalCase`.

## 2. Model và tiện ích core

- `Item(value: float, weight: float, id: str = "")`: dataclass bất biến;
  weight dương, value không âm và hữu hạn; ID phải là chuỗi.
- `KnapsackProblem(items: Sequence[Item], capacity: float, name: str = "knapsack_01")`:
  ít nhất một Item, capacity dương hữu hạn, name là chuỗi. Sao chép items
  thành tuple, giữ thứ tự; ID rỗng/trắng được gán theo chỉ số. Không khử trùng.
- `SolutionResult(algorithm_name: str, selected_indices: list[int], binary_vector: list[int], total_value: float, total_weight: float, is_feasible: bool, execution_time_ms: float, status: str, metrics: dict[str, float | int | list[float]])`:
  `metrics` có thể bỏ qua và được tạo bằng `default_factory=dict`.

`SolutionResult` yêu cầu list bit nguyên 0/1, list chỉ số duy nhất khớp bit,
is_feasible là bool và tổng/thời gian hữu hạn không âm. Thứ tự chỉ số không
bắt buộc tăng dần. Nó không giữ problem để kiểm tra lại tổng, capacity hoặc
độ dài vector theo `num_items`; caller cần đánh giá lại khi kiểm chứng.

API trong `core/dataset.py`:

- `validate_problem(problem: KnapsackProblem) -> tuple[bool, str]`
- `generate_dataset(n_items: int, capacity_ratio: float = 0.5, min_weight: float = 1.0, max_weight: float = 20.0, min_value: float = 1.0, max_value: float = 50.0, seed: int | None = None, name: str = "synthetic") -> KnapsackProblem`
- `load_dataset_json(file_path: str) -> KnapsackProblem`
- `load_dataset_csv(file_path: str) -> KnapsackProblem`
- `save_dataset_json(problem: KnapsackProblem, file_path: str) -> None`
- `save_dataset_csv(problem: KnapsackProblem, file_path: str) -> None`

API trong `core/evaluation.py`:

- `evaluate_binary_solution(problem: KnapsackProblem, binary_vector: list[int] | tuple[int, ...]) -> tuple[float, float, bool]`
- `repair_solution(problem: KnapsackProblem, binary_vector: list[int] | tuple[int, ...], strategy: str = "density_asc") -> list[int]`
- `compute_upper_bound(problem: KnapsackProblem, start_index: int, remaining_capacity: float, sorted_indices: tuple[int, ...] | None = None) -> float`

Vector luôn theo vị trí gốc. Evaluator dùng `math.fsum` và so sánh weight ≤
capacity không có epsilon. Bound trả phần gain còn lại, chưa cộng current_value;
start_index là vị trí trong thứ tự mật độ. Xem [DATA.md](DATA.md) cho schema,
validation, tràn số và giới hạn CSV.

## 3. Solver, trạng thái và metrics

- `solve_astar(problem: KnapsackProblem, time_limit_sec: float = 5.0, max_expanded_nodes: int = 100_000, *, stop_check: object | None = None) -> SolutionResult`
- `solve_firefly(problem: KnapsackProblem, config: FireflyConfig | None = None, *, stop_check: object | None = None) -> SolutionResult`
- `FireflyConfig(population_size: int = 20, max_iterations: int = 100, alpha: float = 0.5, alpha_decay: float = 0.98, beta0: float = 1.0, gamma: float = 1.0, coord_min: float = -6.0, coord_max: float = 6.0, time_limit_sec: float = 5.0, seed: int | None = 42)`

A* yêu cầu time limit dương hữu hạn và max nodes là int ≥ 1, loại bool.
Firefly yêu cầu population ≥ 2, iterations ≥ 1, alpha/beta0/gamma không âm
hữu hạn, `0 < alpha_decay <= 1`, span tọa độ dương hữu hạn, time limit dương
hữu hạn, seed int hoặc None. Các tham số số/nguyên trên từ chối bool;
problem/config sai kiểu bị từ chối bằng `ValueError` tại điểm vào solver.
`stop_check` là keyword-only; nếu callable không đối số trả true, solver dừng
hợp tác, trả incumbent với status `time_limit` (không có status `cancelled`
riêng ở SolutionResult). Đối số không callable hiện không được dùng làm hook.

Firefly đã tránh overflow trung gian khi tính `gamma * r²` bằng Fraction,
nhưng vẫn có lỗi cắt attractiveness về 0 khi tích > 709 dù kết quả có thể
biểu diễn được; xem [SUMMARY.md](SUMMARY.md#4-giới-hạn-đã-xác-minh).

Model chấp nhận sáu trạng thái:

| Status | Hành vi solver hiện tại |
| :--- | :--- |
| `optimal` | A* hết frontier sau các phép pruning; tính đúng đắn còn phụ thuộc cận/số học float |
| `time_limit` | A* hoặc Firefly dừng theo thời gian, trả best-so-far |
| `max_expanded` | A* còn công việc chưa chứng minh xong khi hết ngân sách mở rộng |
| `max_iter` | Firefly hoàn tất số vòng cho phép trước deadline; không chứng minh tối ưu |
| `feasible`, `no_feasible_solution` | Hợp lệ ở model; hai solver hiện không phát sinh |

Không vật phẩm nào vừa vẫn có nghiệm rỗng khả thi. Tìm được giá trị tối ưu
trước khi dừng không tự đổi `max_expanded`/`time_limit` thành `optimal`.
Xem [SUMMARY.md](SUMMARY.md) về các sửa lỗi số học đã có regression test,
giới hạn objective tràn và thời gian dừng theo từng bước.

| Metrics A* | Ý nghĩa |
| :--- | :--- |
| `expanded_nodes` | Số nút đã mở rộng, không vượt max nodes |
| `generated_nodes` | Root và các child đã tạo; nhánh take vượt search_capacity không tạo child |
| `pruned_nodes` | Nút bị loại bởi bound hoặc vì đã quyết định hết vật phẩm; gồm cả nút loại khi pop |
| `max_frontier_size` | Kích thước heap lớn nhất |
| `initial_incumbent_value` | Giá trị greedy khả thi trước tìm kiếm |

Nếu hết giờ trong setup, các số đếm nút có thể bằng 0. Firefly có
`iterations` và `convergence_history`: số vòng hoàn tất và best sau mỗi vòng.
History không có mốc khởi tạo, có thể rỗng; khi timeout giữa vòng, total_value
có thể lớn hơn mốc cuối history. `execution_time_ms` là thời gian do solver
đo bằng `perf_counter`, không bao gồm phần hiển thị/export bên ngoài.

## 4. Benchmark và định dạng đầu ra

- `run_benchmark(problems: list[KnapsackProblem], firefly_config: FireflyConfig | None = None, fa_runs: int = 5, astar_time_limit_sec: float = 5.0, astar_max_expanded_nodes: int = 100_000) -> list[dict[str, float | int | str | bool]]`
- `problem_fingerprint(problem: KnapsackProblem) -> str`: định danh nội dung ổn định.
- `validate_solver_result(problem: KnapsackProblem, result: SolutionResult, algorithm: str) -> tuple[float, float]`: kiểm tra độc lập và trả tổng value/weight tính lại.
- `summarize_benchmark(records: list[dict[str, float | int | str | bool]]) -> list[dict[str, float | int | str | bool | None]]`
- `export_benchmark_results(records: list[dict[str, float | int | str | bool]], output_dir: str = "experiments/results") -> dict[str, str]`
- `build_experiment_suite() -> list[KnapsackProblem]`
- `run_full_experiment(output_dir: str | Path = DEFAULT_RESULTS_DIR, fa_runs: int = 10, astar_time_limit_sec: float = 5.0) -> dict[str, str]`

`DEFAULT_RESULTS_DIR` là đường dẫn tuyệt đối tới `experiments/results/`.
Mỗi problem chạy A* một lần, rồi fa_runs lần FA với seed gốc cộng run_id;
seed None được giữ None. Bản ghi chung gồm:

| Nhóm | Trường |
| :--- | :--- |
| Bài toán/lượt chạy | `problem_id`, `problem_name`, `num_items`, `capacity`, `algorithm`, `run_id` |
| Kết quả | `total_value`, `total_weight`, `is_feasible`, `execution_time_ms`, `status` |
| Thống kê | `expanded_nodes`, `generated_nodes`, `pruned_nodes`, `iterations`, `final_history_value` |

Các số đếm không áp dụng cho thuật toán được ghi 0. `final_history_value`
là mốc cuối history hoặc 0 nếu history rỗng, có thể khác total_value khi FA
timeout. Records không lưu vector/chỉ số chọn, seed/config hay metadata môi trường.

Summary nhóm theo `problem_id`, không theo tên hiển thị. `run_benchmark` tạo
`problem_id` dạng `sha256:...` từ schema `knapsack-v1`, capacity và danh sách
vật phẩm theo thứ tự (ID, value, weight). Số được mã hóa bằng float hex để
tránh làm tròn; tên không tham gia fingerprint. Records và summaries đều có
`problem_id`, còn `problem_name` giữ nguyên để hiển thị (summary dùng tên ở
record A* được chọn). Records cũ thiếu ID bị từ chối bằng ValueError; không thể
suy ra fingerprint an toàn từ name/num_items/capacity, cần chạy lại benchmark.
Summary chọn dòng A* `optimal` đầu tiên nếu có, nếu không dùng A* đầu tiên;
không có A* thì reference `unavailable`. Tính best/mean/std tổng thể (`pstdev`)
của FA và runtime mean/std. Gap dùng FA mean, chỉ tính khi A* báo optimal,
value > 0 và có FA. Thiếu gap ghi `None` / JSON `null` / CSV ô trống,
`gap_available=False`; series biểu đồ dùng NaN, không thay bằng 0.
`reference_kind` là `optimal`, `best_known` hoặc `unavailable`;
`best_known_difference_pct` chỉ có khi A* chưa optimal, value > 0 và có FA.
Không có A* thì value/time là None, status `unavailable`; không có FA thì
`fa_runs=0`, các thống kê FA hiện là 0 nhưng gap vẫn thiếu.

`run_benchmark` kiểm tra lại vector bit, chỉ số chọn, tổng bằng `math.fsum`,
capacity, feasibility, thời gian và tên/status solver trước khi ghi records.
A* chỉ được dùng `optimal/time_limit/max_expanded`, FA `max_iter/time_limit`.
Sai kết quả gây `ValueError`, dừng pipeline, không đưa vào thống kê. Validator
không chứng minh độc lập global optimality. Summary cũng từ chối dòng không
khả thi. `fa_runs` phải là int ≥ 1, không nhận bool; danh sách problems rỗng
bị `run_benchmark` từ chối, nhưng export records rỗng được hỗ trợ.

Export trả các khóa `csv_path`, `json_path`, `summary_csv_path`,
`summary_json_path` và thêm `plot_dir` nếu có biểu đồ. Đường dẫn tương đối
được tính từ gốc repository. Mỗi lần export tạo thư mục riêng `run-<uuid>/`
trong output_dir; các đường dẫn trả về đều thuộc lượt đó. CSV/JSON/PNG được
viết trong thư mục tạm `.export-*`, rồi đổi tên thư mục để công bố sau khi
thành công. Nếu lỗi, exception được truyền ra và chỉ thư mục tạm của lượt đó
được dọn; không ghi đè hoặc xóa artifact lịch sử, kể cả file cũ ở output_dir.
Với records rỗng, cả hai CSV tồn tại nhưng rỗng (không header), cả hai JSON
chứa `[]`, không tạo PNG và không trả `plot_dir`. Caller phải dùng các đường
dẫn trả về, không dùng file cố định ở output_dir làm kết quả mới.
Protocol thực nghiệm, cấu hình theo n và nguồn bảng số liệu nằm ở
[README](../README.md#chạy-thực-nghiệm).

## 5. GUI và SolverWorker

`SolverWorker(problem, algorithm="astar", firefly_config=None,
astar_time_limit_sec=5.0, astar_max_expanded_nodes=100_000, parent=None)`
kế thừa QThread. `run()` gọi solver và emit:

| Mode/kết quả | Signal |
| :--- | :--- |
| `astar` hoặc `firefly` thành công | `solver_finished(SolutionResult)` |
| `compare` thành công | `compare_finished(object, object)`, thứ tự A* rồi FA |
| Exception không bị hủy trong worker | `error(str)`; chỉ giữ thông điệp exception |
| Hủy hợp tác | `cancelled(int)` với job ID, trừ lỗi nhánh Compare nêu dưới |
| Thread kết thúc | `finished()` gốc của QThread, dùng cho cleanup |

Compare chạy tuần tự. Nếu FA lỗi sau A*, worker chỉ gửi error và không gửi
kết quả A* riêng. Kết quả/error bị chặn sau interruption. **Lỗi còn mở:** khi
hủy trong bước A* của Compare, `run()` return trước `cancelled.emit`; native
`finished()` vẫn kết thúc thread nhưng thiếu signal thông báo hủy.

`KnapsackMainWindow.set_problem(problem)` nạp bảng/ô capacity.
`run_solver(algorithm)` dùng self.problem đã lưu; nút Chạy dựng lại bài toán
từ bảng với tên gui_instance, kiểm tra rồi gọi `_start_worker`.
Mỗi job giữ bản sao bài toán và job ID; callback cũ không được áp vào job mới.
`run_solver`, `_start_worker` và nút Chạy chặn khởi chạy chồng khi worker đang
chạy. `cancel_solver()` gọi `requestInterruption()`, không dùng terminate.
Các điều khiển nạp/sinh/sửa dataset bị khóa trong lúc chạy.

Capacity là `QLineEdit`, hiển thị `.17g`, giữ float gốc khi nạp; khi
`editingFinished`, parse số hữu hạn dương, cảnh báo và khôi phục nếu sai.
Không còn giới hạn `[0.01, 1e9]`/4 chữ số. Giá trị được cache; thay text qua
API mà không hoàn tất edit không bảo đảm cập nhật cache trước khi dựng problem.
FA coord_min/max dùng mặc định; seed -1 trên GUI biểu diễn None.
Nút Thêm dòng bỏ đối số bool của clicked; ID rỗng được core tự gán.

Worker không có parent là cửa sổ. Native `finished()` xóa tham chiếu, ngắt
signal và gọi `deleteLater()`. `closeEvent` ngắt callback kết quả, yêu cầu
interruption, chờ tối đa 2000 ms và giữ worker còn chạy trong `_LIVE_WORKERS`.
Không có chờ vô hạn hoặc `QThread.terminate()`. Subprocess tests đạt cho đóng
cả ba mode với solver hợp tác; chưa bảo đảm cleanup sau khi event loop đã tắt
hoặc với solver không hợp tác.

GUI chỉ gọi chênh lệch là optimality gap khi A* khả thi, `optimal` và value > 0;
A* chưa optimal thì ghi best-known difference; thiếu tham chiếu/mẫu số hợp lệ
thì ghi chưa đủ dữ liệu, không tự đổi thành 0%.

## 6. Luồng dữ liệu và xử lý lỗi

```text
CLI / GUI / File / Generator -> KnapsackProblem -> solver -> SolutionResult
GUI: SolverWorker gọi solver -> signal -> bảng nghiệm / đồ thị
Benchmark: run_benchmark gọi solver -> records -> summary -> CSV / JSON / PNG
```

Benchmark không nhận SolutionResult có sẵn từ GUI; nó tự chạy lại solver.
Caller giữ ánh xạ giữa problem và kết quả vì SolutionResult không chứa
problem hoặc run ID.

| Điểm vào | Hành vi lỗi hiện tại |
| :--- | :--- |
| Core model/loader/evaluator | Chủ yếu ValueError; file thiếu FileNotFoundError; lỗi I/O có thể là OSError |
| Solver | Problem/config sai kiểu và tham số ngoài miền được kiểm tra bằng ValueError; hook stop_check có thể truyền exception của caller ra ngoài |
| CLI | Bắt ValueError/OSError, in stderr và trả mã 2; thành công trả 0 |
| Worker | Bắt Exception trong run rồi emit error(str) |
| GUI callback | Dùng job ID/snapshot để bỏ kết quả cũ; chưa có bảo đảm xử lý mọi exception khi render |
| Benchmark | Để exception thoát ra, dừng lượt chạy; chưa có bản ghi status error riêng |

## 7. Ví dụ tích hợp

Chạy từ gốc repository sau khi cài requirements:

```python
from algorithms.astar import solve_astar
from algorithms.firefly import FireflyConfig, solve_firefly
from core.dataset import load_dataset_json
from core.evaluation import evaluate_binary_solution
from experiments.benchmark import run_benchmark, summarize_benchmark

problem = load_dataset_json("assets/datasets/sample_01.json")
config = FireflyConfig(population_size=6, max_iterations=4, seed=42)
astar_res = solve_astar(problem, time_limit_sec=5.0, max_expanded_nodes=100_000)
fa_res = solve_firefly(problem, config)
for result in (astar_res, fa_res):
    assert evaluate_binary_solution(problem, result.binary_vector) == (
        result.total_value, result.total_weight, True
    )
benchmark_rows = run_benchmark([problem], config, fa_runs=3)
assert len(benchmark_rows) == 4
print(summarize_benchmark(benchmark_rows))
```
