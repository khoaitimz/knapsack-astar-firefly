# TỔNG QUAN THUẬT TOÁN – KNAPSACK AI PROJECT

Tài liệu này mô tả implementation hiện tại của A* và Firefly trong bài toán
0/1 Knapsack. Nội dung bám theo source code trong working tree.

## 1. Bài toán

Với `n` vật phẩm, mỗi vật phẩm `i` có giá trị `v_i` và trọng lượng `w_i`, cần
chọn biến nhị phân `x_i` để tối đa hóa

```text
maximize  Σ v_i x_i
subject to Σ w_i x_i ≤ C
           x_i ∈ {0, 1}
```

Trong đó `C` là sức chứa. Model được định nghĩa tại
[`core/knapsack.py`](../core/knapsack.py). `value` không âm, `weight` dương và
capacity dương theo contract hiện tại.

## 2. A* Search

A* trong dự án là branch-and-bound trên cây quyết định. Mỗi state ghi level,
trọng lượng, giá trị, mask và cận trên. Vật phẩm được sắp theo tỷ lệ
`value / weight` bằng `Fraction` tại
[`algorithms/astar.py:121-145`](../algorithms/astar.py#L121).

Cận phân số dùng fractional relaxation. Nếu state đã có giá trị `V_s` và phần
giá trị phân số còn lại là `B_s`, thì

```text
U_s = V_s + B_s
```

`U_s` là upper bound cho mọi nghiệm nhị phân hoàn thiện state. Khi
`U_s ≤ incumbent`, state có thể bị loại.

A* dùng `Fraction` cho objective, bound và thứ tự density. Nghiệm cuối được
đánh giá lại bằng exact evaluator tại
[`core/evaluation.py:49-59`](../core/evaluation.py#L49).

## 3. Firefly Algorithm

Firefly là metaheuristic. Một cá thể là vector liên tục
`Y_i ∈ [coord_min, coord_max]^n`. Brightness là objective exact của vector nhị
phân sau repair.

### 3.1. Chuyển đổi liên tục sang nhị phân

Source dùng quy tắc:

```text
x_d = 1 nếu Y_id ≥ 0
x_d = 0 nếu Y_id < 0
```

Đây tương đương với việc dùng sigmoid
`σ(y) = 1 / (1 + exp(-y))` rồi chọn bit 1 khi `σ(y) ≥ 0.5`, vì
`σ(y) ≥ 0.5` tương đương với `y ≥ 0`. Implementation thực tế dùng phép so sánh
dấu tại [`algorithms/firefly.py:210-214`](../algorithms/firefly.py#L210).

### 3.2. Khoảng cách và độ hấp dẫn

Với hai vị trí `Y_i` và `Y_j`, code dùng

```text
r² = Σ_d (Y_jd - Y_id)² / n
β = β0 exp(-γ r²)
```

`β0` là độ hấp dẫn cực đại, `γ` là hệ số hấp thụ và `n` là số chiều. Hàm
`gamma_times_r_squared()` tích lũy bình phương bằng `Fraction` để tránh việc
`delta²` bị overflow trước khi nhân với gamma. Hàm `attractiveness()` dùng
đường tính toán thông thường khi kết quả là số normal và Decimal precision cao
cho miền subnormal tại [`algorithms/firefly.py:108-162`](../algorithms/firefly.py#L108).

### 3.3. Cập nhật vị trí

Khi firefly `j` sáng hơn `i`, code cập nhật

```text
Y_i ← Y_i + β (Y_j - Y_i) + α_t ε
```

Trong đó `ε` được sinh đều trong `[-0.5, 0.5]`. Sau đó tọa độ được giới hạn
bằng `np.clip`. Các trung gian non-finite bị dừng trước khi clipping tại
[`algorithms/firefly.py:229-254`](../algorithms/firefly.py#L229).

Sau mỗi vòng hoàn tất:

```text
α_{t+1} = α_t × alpha_decay
```

### 3.4. Repair nghiệm

Vector nhị phân vượt capacity được đưa qua
`repair_solution(problem, bits, strategy="density_asc")`. Repair loại dần các
vật phẩm có density thấp hơn, sau đó đánh giá lại bằng exact evaluator. Repair
chỉ bảo đảm tạo nghiệm khả thi, không bảo đảm nghiệm tối ưu.

### 3.5. Đồng hạng, seed và history

- Firefly chỉ di chuyển về cá thể có brightness lớn hơn.
- Hai brightness bằng nhau không tạo movement.
- Best-so-far chỉ thay đổi khi objective exact lớn hơn objective hiện tại.
- `np.random.default_rng(seed)` tạo RNG riêng cho mỗi lượt.
- Seed âm được mã hóa thành entropy `[abs(seed), 1]`.
- `seed=None` dùng entropy không cố định.
- `convergence_history` ghi best exact sau mỗi vòng hoàn tất.
- History được chiếu về float. Objective ngoài miền float được ghi `None`.
- Khi timeout giữa vòng, nghiệm cuối có thể tốt hơn mốc cuối history.

Implementation nằm tại
[`algorithms/firefly.py:165-302`](../algorithms/firefly.py#L165).

## 4. Điều kiện dừng

`FireflyConfig` kiểm tra population, iteration, alpha, alpha decay, beta0,
gamma, khoảng tọa độ, time limit và seed tại
[`algorithms/firefly.py:49-105`](../algorithms/firefly.py#L49).

Solver kết thúc với:

- `max_iter` khi hoàn tất số vòng cho phép.
- `time_limit` khi chạm deadline.
- `feasible` với `termination_reason="cancelled"` khi stop hook yêu cầu dừng.
- `feasible` với `termination_reason="numerical_failure"` khi trung gian số
  không hữu hạn.

Firefly không đưa ra chứng nhận optimality.

## 5. Kiểm thử

Test Firefly được chia thành ba nhóm:

| File | Nội dung | Số test method |
|---|---|---:|
| `tests/test_firefly.py` | Config, interface, movement, seed, repair và history | 22 |
| `tests/test_firefly_v2.py` | Exact objective và non-finite movement | 8 |
| `tests/test_firefly_consistency.py` | 48 dataset, edge cases và consistency | 5 |

Các test này yêu cầu NumPy. Trong môi trường audit hiện tại NumPy chưa được
cài, nên Firefly runtime chưa được xác nhận ở lượt kiểm tra này.

Core test độc lập đã chạy thành công với 63 test. A* CLI cũng đã chạy thành
công sau khi package import được chuyển sang lazy loading.

## 6. Kết quả thực nghiệm

Artifact đang lưu trong `experiments/results/` là snapshot lịch sử. Snapshot có
308 records và 28 summaries nhưng records cũ không có `problem_id`, trong khi
benchmark hiện tại yêu cầu trường này để nhóm dữ liệu. Vì vậy các số liệu đó
không được trình bày như kết quả mới của working tree.

Benchmark mới đang chờ dependency Matplotlib, NumPy và một lượt chạy riêng.

## 7. Ưu điểm và giới hạn

### Ưu điểm

- Biểu diễn binary rõ ràng.
- Brightness dùng objective exact sau repair.
- Best-so-far được giữ riêng với vị trí hiện tại.
- Có seed để tái lập khi dùng cùng input và config.
- Có history và metadata termination.
- Có kiểm tra non-finite trước khi clipping và binarization.

### Giới hạn

- Firefly là heuristic và không chứng minh nghiệm tối ưu.
- Chất lượng phụ thuộc population, iteration, alpha, beta0, gamma và seed.
- Repair density có thể loại bỏ tổ hợp tốt hơn.
- Đồng brightness tạo plateau vì source không di chuyển về cá thể ngang bằng.
- Miền tọa độ chỉ tạo bit qua dấu của tọa độ.
- Runtime, độ ổn định đa seed và optimality gap cần benchmark mới để kết luận.

## 8. Xác minh cuối cùng

Lượt xác minh cuối dùng Python 3.14.5 trên Windows 11. Không có Python 3.12
hoặc 3.13 trong môi trường hiện tại. Một virtual environment tạm ngoài
repository đã được tạo tại
`%TEMP%/knapsack-audit-venv/`.

Việc cài NumPy bị **BLOCKED** vì pip không tìm thấy wheel tương thích cho
Python 3.14 và chuyển sang build source, nhưng backend yêu cầu Ninja/CMake phù
hợp. Vì vậy các test Firefly, benchmark và GUI không được ghi là PASS.

Các kết quả đã xác nhận:

- A* CLI chạy được sau khi package export chuyển sang lazy import.
- 104 test A*, core và main chạy thành công.
- Firefly runtime: **BLOCKED** vì NumPy.
- Benchmark: **BLOCKED** vì Matplotlib và NumPy.
- GUI: **BLOCKED** vì PySide6, Matplotlib và NumPy.
- Artifact lịch sử trong `experiments/results/` không bị ghi đè.
