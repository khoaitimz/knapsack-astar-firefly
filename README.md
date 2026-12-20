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
pyproject.toml          dependency declaration
uv.lock                 locked reproducible environment
setup.bat               Windows setup through uv
run.bat                 launch source application
build.bat               build Windows onedir package
KnapsackSolver.spec     PyInstaller configuration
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

## Cài đặt từ source trên Windows

Môi trường chuẩn là Python 3.12 x64 được `uv` quản lý. Thành viên mới chỉ cần
cài Git, clone repository, mở Command Prompt tại thư mục gốc và chạy:

```bat
setup.bat
```

Script tự cài `uv` nếu thiếu, tải Python 3.12, tạo `.venv`, cài dependency theo
`uv.lock` và kiểm tra import. Không cần cài Python hoặc từng thư viện thủ công.

Sau đó chạy GUI bằng:

```bat
run.bat
```

Chạy A* CLI bằng:

```bat
run.bat --cli --dataset assets\datasets\sample_01.json
run.bat --n-items 20 --seed 42 --time-limit 5 --max-expanded-nodes 100000
```

Chạy test:

```bat
uv run --locked --all-extras --all-groups python -m pytest tests -q
```

Chi tiết cài đặt nằm trong [docs/INSTALLATION.md](docs/INSTALLATION.md).

`requirements.txt` được giữ để tham khảo tương thích. Quy trình chính thức dùng
`pyproject.toml` và `uv.lock`.

## Cài đặt & chạy từ source trên macOS / Linux

File `.bat` và `.exe` chỉ dùng cho Windows. Trên macOS (MacBook) hoặc Linux,
mở Terminal tại thư mục gốc của repository. Quy trình khuyên dùng là dùng `uv`
để cài đúng Python 3.12 và các dependency của dự án.

Nếu chưa có `uv`, cài bằng lệnh sau. Sau khi trình cài đặt báo thành công, phải
nạp `PATH` trong **chính cửa sổ Terminal hiện tại**:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"
```

Nếu `uv` đã được cài nhưng Terminal báo `command not found: uv`, chỉ cần chạy:

```bash
source "$HOME/.local/bin/env"
```

Kiểm tra trước khi tiếp tục:

```bash
uv --version
```

Sau đó cài Python và đồng bộ môi trường:

```bash
uv python install 3.12
uv sync --locked --all-extras --all-groups
```

Nếu `uv` báo không có quyền tạo thư mục cache trong `~/.cache/uv`, đặt cache
trong thư mục dự án rồi chạy lại bước đồng bộ:

```bash
export UV_CACHE_DIR="$PWD/uv-cache"
uv sync --locked --all-extras --all-groups
```

Mở GUI:

```bash
uv run --locked --all-extras --all-groups python main.py
```

Hoặc chạy A* CLI với dataset mẫu:

```bash
uv run --locked --all-extras --all-groups python main.py --cli --dataset assets/datasets/sample_01.json
```

Chạy từng dòng lệnh riêng; không thêm dấu `\` ở cuối dòng. Nếu chỉ cần chạy
CLI và đã có Python 3.12, có thể bỏ qua dependency GUI:

```bash
python3 main.py --cli --dataset assets/datasets/sample_01.json
```

Hoặc dùng `python3` (phiên bản 3.12) và `pip` chuẩn:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[full]"
python main.py
```
## Hướng dẫn chạy demo nhanh (GUI)

1. **Mở ứng dụng:**
   - **Windows (từ bản đóng gói):** tải và giải nén `KnapsackSolver-windows-x64.zip`, mở `KnapsackSolver.exe` (giữ thư mục `_internal` nằm cạnh file `.exe`).
   - **Windows (từ source):** chạy `run.bat`.
   - **macOS / Linux (từ source):** chạy `uv run --locked --all-extras --all-groups python main.py` (hoặc `python main.py` trong `.venv`).
2. **Nạp hoặc sinh dữ liệu bài toán** (cột trái):
   - Bấm **Tải JSON** hoặc **Tải CSV** và chọn các bộ mẫu trong `assets/datasets/` (ví dụ `sample_01.json`), hoặc
   - Điều chỉnh `n_items`, `capacity_ratio`, `seed` rồi bấm **Sinh dữ liệu**, hoặc nhập/chỉnh trực tiếp bảng vật phẩm và `Capacity W`.
3. **Chọn chế độ thuật toán:**
   - Chọn **So sánh cả hai (A\* vs Firefly)** để đối chiếu trực tiếp nghiệm và tốc độ (hoặc chọn riêng **A\* Search** / **Firefly Algorithm**), chỉnh tham số nếu cần.
4. **Bấm `Chạy` và đọc kết quả** (cột phải):
   - Khung **Kết quả** hiển thị `status` (`optimal` với A\* khi chứng minh tối ưu), `total_value`, `total_weight / W`, `execution_time_ms`, các chỉ số mở rộng/cắt tỉa và danh sách vật phẩm được chọn.
   - Khung **Biểu đồ hội tụ** hiển thị đường hội tụ qua từng vòng lặp của Firefly và đường tham chiếu tối ưu của A\* (khi A\* chứng minh được `optimal`).

## Chạy GUI

```bat
run.bat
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
Xem [interface](docs/INTERFACE_CONTRACT.md#5-gui-và-solverworker) để biết
contract của worker và các giới hạn đã ghi nhận.

## Đóng gói Windows

Sau khi `setup.bat` hoàn tất, tạo bản onedir và ZIP bằng:

```bat
build.bat
```

Kết quả là `dist\KnapsackSolver\KnapsackSolver.exe` và
`dist\KnapsackSolver-windows-x64.zip`. Bản phân phối đã chứa runtime Python và
dependency cần thiết. Bản build local và CLI frozen đã được smoke test. Khả năng
chạy trên máy sạch chưa có Python vẫn cần xác minh riêng.

Workflow GitHub Actions tại
`.github/workflows/build-windows.yml` chạy test và upload ZIP. Workflow không tự
push code hoặc tạo release. Hướng dẫn build nằm trong
[docs/BUILD_WINDOWS.md](docs/BUILD_WINDOWS.md).

CLI:

```bat
run.bat --cli --dataset assets\datasets\sample_01.json
run.bat --n-items 20 --seed 42 --time-limit 5 --max-expanded-nodes 100000
run.bat --help
```

CLI hiện chỉ chạy A*. `--dataset` hoặc `--n-items` cũng chọn CLI. Firefly chạy
qua GUI, Python API hoặc benchmark. `--seed` trong CLI điều khiển generator.

Luồng dùng chung là input → `KnapsackProblem` → solver → `SolutionResult`.
GUI hiển thị kết quả của worker; benchmark tự gọi solver và xuất bản ghi.
GUI chưa chuyển kết quả sang benchmark. Xem [dữ liệu](docs/DATA.md),
[interface](docs/INTERFACE_CONTRACT.md) và [công thức](docs/SUMMARY.md).

## Chạy thực nghiệm

```bat
uv run --locked --all-extras --all-groups python experiments/benchmark.py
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
Khi solver dừng theo yêu cầu hủy, kết quả giữ nghiệm khả thi với `status=feasible`
và `termination_reason=cancelled`. Worker phát signal hủy riêng.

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

Các test tích hợp cần extra `full` và nhóm `dev`. Để chạy ở chế độ offscreen
trong Command Prompt, dùng lệnh sau.

```bat
set "QT_QPA_PLATFORM=offscreen"
uv run --locked --all-extras --all-groups python -m pytest tests -q -ra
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
