# 0/1 Knapsack Problem Solver: A* Search & Firefly Algorithm

Đồ án môn **Trí tuệ nhân tạo**. Hạn nộp: 16/12/2026.

Dự án cài đặt và so sánh hai phương pháp giải 0/1 Knapsack:

- **A\* Search:** tìm kiếm nhánh cận, cắt tỉa bằng cận thư giãn phân số. Các phản ví dụ số học trong audit đã có regression test; bộ oracle vét cạn đã đạt trên các trường hợp được thử, không phải chứng minh cho mọi đầu vào float.
- **Firefly Algorithm:** metaheuristic liên tục, ánh xạ nhị phân (ngưỡng 0), `repair_solution` khi vượt sức chứa.

## Phân công

| Thành viên | Phạm vi |
| :--- | :--- |
| TV1 | `core/`, `docs/DATA.md`, `assets/datasets/`, `tests/test_core.py` |
| TV2 | `algorithms/astar.py`, `main.py`, `requirements.txt`, `.gitignore`, `tests/test_astar.py`, `docs/INTERFACE_CONTRACT.md` |
| TV3 | `algorithms/firefly.py`, `docs/SUMMARY.md`, `tests/test_firefly.py` |
| TV4 | `gui/`, `experiments/`, `tests/test_integration.py`, `README.md` |

## Cấu trúc

```text
main.py
requirements.txt
core/                 Item, KnapsackProblem, dataset, evaluation
algorithms/           solve_astar, solve_firefly, FireflyConfig
gui/main_window.py    PySide6 + SolverWorker (QThread)
experiments/
  benchmark.py
  results/            CSV, JSON, PNG
tests/
docs/
assets/datasets/
```

## Cài đặt

Python >= 3.10. Chạy các lệnh từ thư mục gốc của repository.

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Thư viện: `numpy`, `PySide6`, `matplotlib`, `pytest`. Dùng `python -m pytest`
trong môi trường vừa kích hoạt để tránh chọn nhầm Python. Không có dependency
runtime mới sau các sửa lỗi audit. Lượt kiểm chứng dưới đây dùng Python 3.12.7
và pytest 9.2.0 (có báo cáo subtest); với pytest cũ, `pytest-subtests` là tùy chọn
để có thống kê subtest tương tự, không bắt buộc để chạy các unittest.
Import A* hiện cũng nạp Firefly và NumPy qua `algorithms/__init__.py`.

## Chạy GUI

```powershell
python main.py
```

Cửa sổ `KnapsackMainWindow`: nhập bảng vật phẩm, tải JSON/CSV từ `assets/datasets/`,
sinh dữ liệu, chọn A*, Firefly hoặc so sánh. `SolverWorker` chạy ngoài luồng GUI;
chế độ so sánh chạy A* rồi Firefly tuần tự. GUI cần cả PySide6 và Matplotlib.
Nếu import thư viện/module GUI phát sinh `ImportError`, entry point chuyển sang
CLI; thông báo hiện tại chỉ nêu PySide6. Trên môi trường không có màn hình,
chọn `--cli` để tránh khởi tạo Qt.

GUI khóa các thao tác chỉnh dataset khi chạy, dùng snapshot bài toán và job ID
để bỏ callback cũ, đồng thời chặn khởi chạy worker chồng. Capacity dùng ô văn bản
và định dạng `.17g` để giữ giá trị float khi nạp. Đóng cửa sổ yêu cầu interruption
hợp tác, chờ tối đa 2 giây, không dùng `terminate()`.
**Giới hạn còn mở:** hủy Compare trong bước A* chưa phát signal `cancelled`;
xem [interface](docs/INTERFACE_CONTRACT.md#5-gui-và-solverworker).

CLI:

```powershell
python main.py --cli --dataset assets/datasets/sample_01.json
python main.py --n-items 20 --seed 42 --time-limit 5 --max-expanded-nodes 100000
python main.py --help
```

CLI hiện chỉ chạy A*. `--dataset` hoặc `--n-items` cũng chọn CLI. Firefly chạy
qua GUI, Python API hoặc benchmark. `--seed` trong CLI điều khiển generator.

Luồng dùng chung là input → `KnapsackProblem` → solver → `SolutionResult`.
GUI hiển thị kết quả của worker; benchmark tự gọi solver và xuất bản ghi.
GUI chưa chuyển kết quả sang benchmark. Xem [dữ liệu](docs/DATA.md),
[interface](docs/INTERFACE_CONTRACT.md) và [công thức](docs/SUMMARY.md).

## Chạy thực nghiệm

```powershell
python experiments/benchmark.py
```

Bộ kịch bản có 28 dataset: n = 10, 15, 20, 30, 50, 100, 200 và bốn dạng:

| Dạng | Capacity / tổng weight | Seed generator | Giá trị vật phẩm |
| :--- | ---: | :--- | :--- |
| `random` | 0.5 | `1000 + n` | Sinh độc lập với weight |
| `correlated` | 0.5 | `2000 + n` | `round(weight * 2.4, 2)` |
| `tight` | 0.25 | `3000 + n` | Sinh độc lập với weight |
| `wide` | 0.8 | `4000 + n` | Sinh độc lập với weight |

Mỗi dataset chạy A* một lần (`time_limit_sec=5`, `max_expanded_nodes=100000`)
và Firefly 10 lần với seed 42–51: tổng cộng 308 bản ghi. Hàm `run_benchmark()`
gọi riêng có mặc định `fa_runs=5`; `run_full_experiment()` dùng 10.

Firefly trong bộ thực nghiệm dùng cấu hình theo kích thước:

| n | Population | Max iterations | Time limit mỗi lượt |
| :--- | ---: | ---: | ---: |
| 10, 15, 20 | 20 | 80 | 5 s |
| 30, 50 | 16 | 50 | 5 s |
| 100, 200 | 12 | 30 | 5 s |

Các tham số còn lại dùng mặc định `FireflyConfig`. Runtime lấy từ đồng hồ
`perf_counter` trong solver, gồm setup/tìm kiếm/repair, không gồm sinh dataset,
ghi file hoặc vẽ biểu đồ. Giới hạn thời gian được kiểm tra giữa các bước và có
thể bị vượt trong một bước đang chạy.

Mỗi lần export ghi vào thư mục riêng `experiments/results/run-<uuid>/`:

| File | Nội dung |
| :--- | :--- |
| `benchmark_records.csv` / `.json` | Từng lần chạy A* (1) và FA (`fa_runs`) |
| `benchmark_summary.csv` / `.json` | best / mean / std tổng thể FA, thời gian, gap của FA mean khi A* báo `optimal` và value > 0 |
| `runtime_vs_n.png` | Thời gian theo n |
| `quality_vs_n.png` | Giá trị nghiệm theo n |
| `optimality_gap_vs_n.png` | Gap FA so với A* |
| `fa_convergence_endpoint.png` | Scatter mốc cuối history của FA run 0 theo n; không phải đường hội tụ theo vòng |

Mean dùng `statistics.fmean`; std dùng `statistics.pstdev` (chia cho N).
Gap là `100 * (astar_value - fa_mean) / astar_value`, chỉ có khi A* báo
`optimal`, value > 0 và có lượt FA hợp lệ. Ngoài ra summary ghi
`gap_available=False`, `optimality_gap_pct=None` (JSON `null`, CSV ô trống,
biểu đồ dùng NaN, không thay bằng 0). Khi A* chưa chứng minh tối ưu,
`best_known_difference_pct` là chênh lệch so với best-known, không phải optimality
gap. GUI cũng phân biệt tối ưu / best-known / chưa đủ dữ liệu.

`optimal` nghĩa là A* đã xử lý/tỉa hết frontier; `max_expanded` và `time_limit`
chỉ cho nghiệm tốt nhất hiện có. Firefly `max_iter` không chứng minh tối ưu.
Cancellation ở API solver hiện dùng chung status `time_limit`; worker thường
phát signal hủy riêng và không công bố kết quả bị hủy.

Export chỉ công bố thư mục `run-<uuid>/` khi đã ghi xong CSV/JSON/PNG;
lỗi giữa chừng được truyền ra và thư mục tạm của lượt đó được dọn. Không ghi
đè hoặc xóa các lượt trước hay file lịch sử ở thư mục gốc. Với records rỗng,
hai CSV rỗng (không header), hai JSON chứa `[]`, không có PNG. Dùng các đường
dẫn API trả về hoặc CLI in ra để xác định kết quả mới. Có thể chọn thư mục
cha khác qua Python API:

```python
from experiments.benchmark import run_full_experiment

paths = run_full_experiment(output_dir="experiments/results/local_run")
print(paths)
```

Benchmark nhóm theo `problem_id` (SHA-256 của capacity, ID/value/weight và thứ
tự vật phẩm), không theo tên. Trước khi ghi records, benchmark kiểm tra lại
vector, chỉ số chọn, tổng value/weight, capacity, feasibility và status; kết quả
không hợp lệ gây `ValueError`. Đây không phải phép chứng minh độc lập rằng A*
đã tối ưu. Records chưa lưu vector nghiệm, seed/config, thông tin máy hay commit.

## Kiểm thử

```powershell
python -m pytest tests/ -v
```

Hoặc: `python -m unittest discover -s tests -v`.

Test integration import cả GUI và benchmark, cần đủ thư viện trong
`requirements.txt`. Trên Linux/macOS headless:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -v
```

Kết quả kiểm chứng ngày 14/12/2026 trên working tree sau sửa audit:
**167 test method được collect; 165 method đạt hoàn toàn, 2 method không đạt**,
không skip. Pytest in `166 passed, 1107 subtests passed, 2 failed` vì một failure
nằm trong subtest của method cha vẫn được ghi pass. Unit/component riêng đạt
137 test và 1.099 subtest. Hai lỗi còn mở: Compare thiếu signal cancellation
khi hủy trong A*, và Firefly cắt attractiveness về 0 quá sớm khi tích > 709.
Các ca tái hiện nằm ở `tests/test_audit_integration.py`; không được bỏ qua chúng.

Chạy riêng nhóm integration/GUI và ca hậu kiểm:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_integration.py tests/test_audit_integration.py tests/test_gui_worker.py tests/test_gui_dataset.py tests/test_gui_lifecycle.py -q -ra
```

GUI được kiểm tra tự động offscreen và đóng cửa sổ qua subprocess, không thay
thế kiểm thử thủ công. Tính tái lập đã được kiểm tra cho CSV → Benchmark với
cùng seed/config và các lượt hoàn tất: records/summary khớp ngoài runtime và
tên hiển thị (CSV lấy tên file). Không đòi runtime hoặc UUID export giống nhau.
Bộ test xanh trong miền đã thử không chứng minh đúng trên mọi đầu vào.

## Kết quả thực nghiệm đang lưu

**Snapshot lịch sử của source nền `78164e0`, không phải kết quả benchmark mới
sau sửa audit.** Chưa chạy lại bộ 28 dataset để thay bảng dưới đây bằng số đo
của working tree hiện tại. Kiểm chứng mới chỉ xác nhận luồng Benchmark, tính
nhất quán export và tái lập trên dataset nhỏ; không suy ra kết luận hiệu năng
mới. Records lịch sử thiếu `problem_id` không được đưa trực tiếp vào summary
API hiện tại. Các nhãn optimal/gap lịch sử chưa được chứng nhận lại bằng solver
đã sửa; bảng chỉ giữ để truy vết, không dùng làm kết luận khoa học hiện tại.

Bảng được tổng hợp và làm tròn từ
[`benchmark_records.json`](experiments/results/benchmark_records.json) và
[`benchmark_summary.json`](experiments/results/benchmark_summary.json).
CSV/JSON khớp nhau; cả 35 ô số liệu khớp phép tính lại và bốn PNG tái tạo được
giống hệt từ dữ liệu này. Records chưa lưu CPU/OS, thời điểm hoặc commit của
lần đo gốc; metadata PNG chỉ nêu phiên bản Matplotlib, chưa đủ mô tả môi trường.

Runtime và value là trung bình 4 kịch bản mỗi n; thời gian FA là mean của
10 lượt mỗi kịch bản. Cột gap là trung bình các gap khả dụng: 4 kịch bản ở
n ≤ 20, 3 kịch bản ở n ≥ 30. Nó không bằng gap tính từ hai cột value đã gộp.
Trạng thái `optimal` trong bảng là trạng thái do A* ghi nhận.

| n | A* (ms) | FA (ms) | A* value | FA mean | Gap % (khi A* optimal) | A* status |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 10 | 0.71 | 179 | 170 | 156 | 5.2 | 4/4 optimal |
| 15 | 11.4 | 207 | 249 | 226 | 7.5 | 4/4 optimal |
| 20 | 112 | 229 | 343 | 308 | 8.6 | 4/4 optimal |
| 30 | 327 | 110 | 535 | 444 | 19.2 | 3 optimal, 1 `max_expanded` (correlated) |
| 50 | 496 | 146 | 969 | 777 | 21.5 | 3 optimal, 1 `max_expanded` (correlated) |
| 100 | 789 | 79 | 1828 | 1375 | 28.4 | 3 optimal, 1 `max_expanded` (correlated) |
| 200 | 1276 | 147 | 3574 | 2637 | 30.5 | 3 optimal, 1 `time_limit` (correlated, ~5000 ms) |

Trong snapshot, A* báo `optimal` trên `random` / `tight` / `wide` tới n=200;
các bài correlated chạm giới hạn từ n=30. FA có runtime trung bình thấp hơn
từ n=30, nhưng kết quả này chịu ảnh hưởng mạnh của correlated. Riêng n=200,
A* vẫn nhanh hơn trên ba dạng còn lại. Population/iterations FA cũng giảm
khi n tăng, nên bảng chưa tách được tác động kích thước khỏi cấu hình.

Đã chạy lại đầy đủ với source nền `78164e0`: cả 280 bản ghi Firefly khớp các
trường ngoài runtime; value/weight A* cũng khớp. `correlated_n200` lần chạy
lại chạm 100000 nút thay vì timeout, cho thấy trạng thái giới hạn phụ thuộc
tốc độ môi trường. Runtime trong bảng là số đo snapshot, không phải cam kết
cho máy khác. A* chỉ được đo một lần/dataset; 10 seed FA cùng một dataset
chưa thay thế cho nhiều seed dataset khi kết luận hiệu năng tổng quát.
