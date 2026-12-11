# 0/1 Knapsack Problem Solver: A* Search & Firefly Algorithm

Đồ án môn **Trí tuệ nhân tạo**. Hạn nộp: 16/12/2026.

Dự án cài đặt và so sánh hai phương pháp giải 0/1 Knapsack:

- **A\* Search:** tìm kiếm chính xác, cắt tỉa bằng cận thư giãn phân số.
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

Python >= 3.10.

```powershell
cd knapsack-astar-firefly
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Linux/macOS: `source .venv/bin/activate`.

Thư viện: `numpy`, `PySide6`, `matplotlib`, `pytest`.

## Chạy GUI

```powershell
python main.py
```

Cửa sổ `KnapsackMainWindow`: nhập bảng vật phẩm, tải JSON/CSV từ `assets/datasets/`, sinh dữ liệu (`generate_dataset`), chọn A*, Firefly hoặc so sánh, chạy trên `SolverWorker`. Thiếu PySide6 thì chương trình chuyển CLI A*.

CLI:

```powershell
python main.py --cli --dataset assets/datasets/sample_01.json
python main.py --n-items 20 --seed 42 --time-limit 5
```

## Chạy thực nghiệm

```powershell
python experiments/benchmark.py
```

Bộ kịch bản: n = 10, 15, 20, 30, 50, 100, 200; bốn dạng `random` / `correlated` / `tight` / `wide`. A* `time_limit_sec=5`. Firefly `fa_runs=10` (seed lệch nhau).

Kết quả ghi vào `experiments/results/`:

| File | Nội dung |
| :--- | :--- |
| `benchmark_records.csv` / `.json` | Từng lần chạy A* (1) và FA (`fa_runs`) |
| `benchmark_summary.csv` / `.json` | best / mean / std FA, thời gian, optimality gap % khi A* `optimal` |
| `runtime_vs_n.png` | Thời gian theo n |
| `quality_vs_n.png` | Giá trị nghiệm theo n |
| `optimality_gap_vs_n.png` | Gap FA so với A* |
| `fa_convergence_endpoint.png` | Giá trị cuối lịch sử hội tụ FA (run 0) |

Gap không tính khi A* dừng `time_limit` hoặc `max_expanded`.

## Kiểm thử

```powershell
pytest tests/ -v
```

Hoặc: `python -m unittest discover -s tests -v`.

## Kết quả thực nghiệm (chạy trên máy này)

Trung bình 4 kịch bản mỗi n; thời gian FA là mean 10 run.

| n | A* (ms) | FA (ms) | A* value | FA mean | Gap % (khi A* optimal) | A* status |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 10 | 0.71 | 179 | 170 | 156 | 5.2 | 4/4 optimal |
| 15 | 11.4 | 207 | 249 | 226 | 7.5 | 4/4 optimal |
| 20 | 112 | 229 | 343 | 308 | 8.6 | 4/4 optimal |
| 30 | 327 | 110 | 535 | 444 | 19.2 | 3 optimal, 1 `max_expanded` (correlated) |
| 50 | 496 | 146 | 969 | 777 | 21.5 | 3 optimal, 1 `max_expanded` (correlated) |
| 100 | 789 | 79 | 1828 | 1375 | 28.4 | 3 optimal, 1 `max_expanded` (correlated) |
| 200 | 1276 | 147 | 3574 | 2637 | 30.5 | 3 optimal, 1 `time_limit` (correlated, ~5000 ms) |

A* nhanh và đúng tối ưu trên `random` / `tight` / `wide` tới n=200. Dữ liệu tương quan mạnh làm A* nổ nút từ n=30 (`max_expanded`), n=200 chạm `time_limit`. FA chậm hơn A* khi n nhỏ, nhanh hơn khi n lớn, gap tăng theo n (khoảng 5% ở n=10, khoảng 30% ở n=200 trên các bộ A* còn chứng minh tối ưu). FA bám sát A* trên `correlated` (gap ~0.1–0.3% khi A* kịp optimal).
