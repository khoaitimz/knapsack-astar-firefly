# ĐẶC TẢ DỮ LIỆU – 0/1 KNAPSACK PROBLEM

**Chủ sở hữu:** TV1

---

## 1. Mô hình dữ liệu chuẩn

### 1.1. Item (`core/knapsack.py`)
Mỗi vật phẩm được biểu diễn bởi class `Item`:
- `value: float` (hữu hạn, `>= 0.0`): Lợi ích thu được khi chọn vật phẩm.
- `weight: float` (hữu hạn, `> 0.0`): Trọng lượng vật phẩm chiếm dụng trong ba lô.
- `id: str` (tùy chọn): Định danh vật phẩm. Nếu để trống, tự động gán `"item_0"`, `"item_1"`...
- `density: float = value / weight`: Tỷ số mật độ giá trị/trọng lượng.

### 1.2. KnapsackProblem (`core/knapsack.py`)
Biểu diễn bài toán 0/1 Knapsack:
- `items: Sequence[Item]`: Tập hợp các vật phẩm khả dụng (`len >= 1`).
- `capacity: float` (hữu hạn, `> 0.0`): Sức chứa tối đa của ba lô.
- `name: str`: Tên bài toán (mặc định `"knapsack_01"`).

---

## 2. Định dạng lưu trữ dữ liệu

### 2.1. Định dạng JSON (`assets/datasets/*.json`)
```json
{
  "name": "sample_01",
  "capacity": 20.0,
  "items": [
    {"id": "item_a", "value": 24.0, "weight": 12.0},
    {"id": "item_b", "value": 13.0, "weight": 7.0},
    {"id": "item_c", "value": 23.0, "weight": 11.0},
    {"id": "item_d", "value": 15.0, "weight": 8.0}
  ]
}
```

### 2.2. Định dạng CSV (`assets/datasets/*.csv`)
```csv
# capacity: 20.0
id,value,weight
item_a,24.0,12.0
item_b,13.0,7.0
item_c,23.0,11.0
item_d,15.0,8.0
```

---

## 3. Sinh dữ liệu nhân tạo (`core/dataset.py`)
Hàm `generate_dataset(n_items, capacity_ratio, min_weight, max_weight, min_value, max_value, seed, name)`:
- `n_items`: Số lượng vật phẩm.
- `capacity_ratio`: Tỷ lệ sức chứa so với tổng trọng lượng (`0.0 < capacity_ratio <= 1.0`).
- `seed`: Giúp tái lập tập dữ liệu đồng nhất giữa các lần chạy.

`n_items` phải là số nguyên dương; `seed` là số nguyên hoặc `None`. Các khoảng
trọng lượng, giá trị và `capacity_ratio` phải hữu hạn; không chấp nhận `bool`.
Generator sử dụng bộ sinh số ngẫu nhiên riêng, không thay đổi trạng thái random
toàn cục. Giá trị và trọng lượng được làm tròn 2 chữ số khi kết quả vẫn nằm trong
khoảng yêu cầu. Sức chứa được tính bằng `sum(weights) * capacity_ratio`, không
làm tròn, để giữ đúng tỷ lệ với cả các trọng lượng rất nhỏ. Nếu sức chứa bị tràn
hoặc nhỏ đến mức trở thành 0 trong kiểu `float`, hàm báo `ValueError`.

## 4. Kiểm tra và nạp dữ liệu (`core/dataset.py`)

- `validate_problem(problem)` trả về `(True, message)` hoặc `(False, message)`;
  kiểm tra cấu trúc, kiểu dữ liệu, các giá trị hữu hạn và tính nhất quán giữa
  danh sách vật phẩm với cách truy cập theo chỉ số.
- `load_dataset_json(file_path)` yêu cầu `capacity` và danh sách `items` không
  rỗng; mỗi vật phẩm phải có `value`, `weight`. `name` mặc định là tên file
  không có phần mở rộng; `id` bỏ trống được tự động gán theo chỉ số.
- `load_dataset_csv(file_path)` yêu cầu các cột `value`, `weight`; `id` là tùy
  chọn. Thứ tự cột có thể thay đổi. Nếu không khai báo `# capacity: <value>`,
  sức chứa mặc định bằng `0.5 * sum(weights)`. Khai báo sức chứa sai hoặc lặp
  lại, tên cột trùng và dòng sai số cột đều bị từ chối.
- Hai loader hỗ trợ UTF-8 có hoặc không có BOM, chấp nhận chuỗi số hợp lệ,
  từ chối `bool`, `null`, NaN và vô cực trong trường số. File thiếu báo
  `FileNotFoundError`; nội dung sai báo `ValueError`.

## 5. Đánh giá và sửa nghiệm (`core/evaluation.py`)

### 5.1. `evaluate_binary_solution(problem, binary_vector)`

Vector quyết định là `list[int]` hoặc `tuple[int, ...]`, có đúng `num_items`
phần tử. Mỗi phần tử phải là số nguyên `0` hoặc `1`; không chấp nhận `bool`,
`float` hoặc chuỗi. Vị trí `i` luôn ứng với vật phẩm thứ `i` trong bài toán.

Hàm trả về `(total_value, total_weight, is_feasible)`, trong đó hai tổng chỉ
tính các vật phẩm có bit bằng `1`, và `is_feasible = (total_weight <= capacity)`.
Vector toàn số `0` có giá trị và trọng lượng bằng `0.0`, luôn khả thi. Vector
vượt sức chứa vẫn được tính tổng và trả về `False`, không tự động sửa nghiệm.
Đầu vào không đúng kiểu hoặc sai độ dài/nội dung báo `ValueError`.

Các tổng dùng `math.fsum` để hạn chế mất các số hạng nhỏ. Tổng vượt giới hạn
biểu diễn của `float` trả về `inf`; tổng trọng lượng như vậy không khả thi.

### 5.2. `repair_solution(problem, binary_vector, strategy="density_asc")`

Hàm trả về một `list[int]` mới và không thay đổi vector đầu vào. Nghiệm đã
khả thi được giữ nguyên các bit. Với nghiệm vượt sức chứa, loại vật phẩm đang
được chọn theo thứ tự:

1. Mật độ `value / weight` thấp nhất trước.
2. Cùng mật độ: trọng lượng lớn nhất trước.
3. Cùng cả mật độ và trọng lượng: chỉ số ban đầu nhỏ nhất trước.

Dừng ở tiền tố loại bỏ ngắn nhất khiến phần còn lại vừa sức chứa. Trọng lượng
còn lại được tính trực tiếp để tránh sai số khi trừ một vật phẩm rất nặng.
Hàm chỉ đổi bit `1` thành `0`, bảo đảm nghiệm trả về khả thi; đây là heuristic
và không bảo đảm tối ưu. Nếu mọi vật phẩm được chọn đều quá nặng, kết quả là
vector toàn `0`. Chiến lược khác `"density_asc"` và vector sai báo `ValueError`.
Độ phức tạp là `O(n log n)`, gồm sắp xếp và tìm số vật phẩm cần loại.

## 6. Cận trên phân số cho A* (`core/evaluation.py`)

`compute_upper_bound(problem, start_index, remaining_capacity, sorted_indices=None)`
trả về phần giá trị có thể cộng thêm từ các vật phẩm còn lại, dùng phép nới
lỏng cho phép lấy một phần vật phẩm. Hàm xét vật phẩm theo mật độ giảm dần,
lấy nguyên vật phẩm khi vừa sức chứa, rồi lấy phần có thể chứa của vật phẩm
đầu tiên không vừa và dừng.

- `start_index` là số nguyên trong `[0, num_items]`, chỉ vị trí trong thứ tự
  đã sắp xếp, không phải chỉ số gốc của vật phẩm.
- `sorted_indices`, nếu truyền, phải là tuple chứa mỗi chỉ số gốc đúng một
  lần và đã sắp theo mật độ giảm dần. Các vật phẩm cùng mật độ có thể đổi chỗ.
  Nếu bỏ qua, hàm tự sắp xếp; các trường hợp bằng nhau giữ thứ tự gốc.
- `remaining_capacity` phải hữu hạn. Sức chứa không dương hoặc
  `start_index == num_items` cho cận bằng `0.0`.
- Tham số sai báo `ValueError`. Hàm không thay đổi bài toán hoặc thứ tự truyền vào.

Kết quả **chưa bao gồm `current_value`**. A* dùng
`current_value + compute_upper_bound(...)` để ước lượng giá trị toàn nghiệm.
Không dùng ngưỡng dừng tuyệt đối cho sức chứa rất nhỏ vì có thể bỏ sót vật phẩm.

Ví dụ với `assets/datasets/sample_01.json`:

```python
from core.dataset import load_dataset_json
from core.evaluation import (
    compute_upper_bound,
    evaluate_binary_solution,
    repair_solution,
)

problem = load_dataset_json("assets/datasets/sample_01.json")
assert evaluate_binary_solution(problem, [1, 0, 0, 1]) == (39.0, 20.0, True)
assert repair_solution(problem, [1, 1, 1, 1]) == [0, 0, 1, 0]
assert compute_upper_bound(problem, 0, 20.0) == 41.0

# Thứ tự mật độ: item_c, item_a, item_d, item_b.
# Bắt đầu ở vị trí 1: chỉ xét item_a, item_d, item_b.
assert compute_upper_bound(problem, 1, 20.0, (2, 0, 3, 1)) == 39.0
```

Các kiểm thử trong `tests/test_core.py` đối chiếu tổng của mọi tập con,
kiểm tra tính khả thi của nghiệm sửa và dùng vét cạn các tập con còn lại để
kiểm chứng cận trên. Các bộ dữ liệu mẫu và nghiệm tối ưu tham khảo được mô tả
tại [`assets/datasets/README.md`](../assets/datasets/README.md).
