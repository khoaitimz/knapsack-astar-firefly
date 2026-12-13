# TỔNG QUAN THUẬT TOÁN & BẢNG SO SÁNH – KNAPSACK AI PROJECT

**Chủ sở hữu:** TV3

Mô tả đối chiếu với working tree sau sửa audit, kiểm chứng ngày 14/12/2026.
Phân biệt cơ chế số học đã sửa, phạm vi regression đã đạt và hai lỗi còn mở;
không coi số liệu lịch sử của source nền `78164e0` là benchmark mới.

---

## 1. So sánh phương pháp giải

| Tiêu chí | A* Search (TV2) | Firefly Algorithm (TV3) |
| :--- | :--- | :--- |
| **Bản chất** | Tìm kiếm nhánh cận chính xác (Exact Tree Search) | Metaheuristic tiến hóa bầy đàn (Swarm Intelligence) |
| **Đảm bảo tối ưu** | Khi cận an toàn và frontier được xử lý hết, trong miền objective biểu diễn được; oracle nhỏ/regression đã đạt, chưa chứng minh mọi float | Không bảo đảm tối ưu hoặc hội tụ toàn cục |
| **Độ phức tạp thời gian** | Số nút xấu nhất $O(2^n)$; mỗi bound/đánh giá có thể tốn $O(n)$, cùng chi phí heap | $O(I P^2)$ lượt so sánh; mỗi di chuyển/đánh giá $O(n)$, repair có thể thêm $O(n\log n)$ |
| **Không gian trạng thái** | Cây quyết định nhị phân có thứ tự mật độ giảm dần | Không gian liên tục $\mathbb{R}^n$ ánh xạ qua Sigmoid $\sigma(y) \ge 0.5$ |
| **Xử lý vi phạm sức chứa** | Cắt nhánh trực tiếp khi vượt capacity hoặc bị tỉa cận | Hàm `repair_solution(..., strategy="density_asc")` loại vật phẩm mật độ thấp |
| **Độ phụ thuộc ngẫu nhiên** | Thứ tự tìm kiếm tất định; best-so-far có thể đổi khi timeout ở bước khác | RNG riêng với `seed`; tái lập khi cùng dữ liệu/config/môi trường và chạy đủ vòng |

---

## 2. Thông số điều khiển (Hyperparameters)

### 2.1. A* Search

- `time_limit_sec`: Mặc định 5.0s.
- `max_expanded_nodes`: Mặc định 100,000 nút.

### 2.2. Firefly Algorithm (`FireflyConfig`)

- `population_size`: Kích thước đàn đom đóm (mặc định 20).
- `max_iterations`: Số vòng lặp tối đa (mặc định 100).
- `alpha`: Hệ số nhiễu ngẫu nhiên ban đầu (mặc định 0.5).
- `alpha_decay`: Hệ số giảm dần của nhiễu sau mỗi vòng lặp (mặc định 0.98).
- `beta0`: Độ hấp dẫn cực đại tại khoảng cách $r = 0$ (mặc định 1.0).
- `gamma`: Hệ số hấp thụ ánh sáng của môi trường (mặc định 1.0).
- `coord_min`, `coord_max`: Biên tọa độ liên tục (mặc định $[-6.0, 6.0]$).
- `seed`: Hạt giống ngẫu nhiên phục vụ tái lập (mặc định 42).
- `time_limit_sec`: Ngưỡng ngắt thời gian (mặc định 5.0s).

Firefly trả nghiệm khả thi tốt nhất đã đánh giá với trạng thái `max_iter` hoặc `time_limit`. `metrics["iterations"]` đếm số vòng đã hoàn tất. `metrics["convergence_history"]` ghi giá trị tốt nhất sau mỗi vòng đã hoàn tất, nên nghiệm trả về khi hết giờ vẫn có thể tốt hơn mốc cuối nếu thuật toán tìm được nghiệm mới trong vòng đang chạy.

Đây là mặc định của solver. Bộ benchmark đầy đủ thay population/iterations
theo n và chạy 10 seed; xem [protocol và số liệu](../README.md#chạy-thực-nghiệm).

## 3. Công thức và logic thực tế

### 3.1. A*: relaxation phân số và branch-and-bound

Bài toán tối đa hóa $\sum_i v_i x_i$ với $\sum_i w_i x_i\le C$,
$x_i\in\{0,1\}$, $v_i\ge0$, $w_i>0$, $C>0$, $n\ge1$.
Sắp vật phẩm theo mật độ giảm dần thành hoán vị $\pi$. Một state ghi
`level=k`, weight/value đã chọn và mask bit theo chỉ số gốc. Mỗi bước quyết
định lấy/bỏ vật phẩm $\pi_k$ rồi tăng level, nên mỗi vật phẩm được xét một lần.

Trong mô hình số học chính xác, gọi $V_s,W_s$ là tổng đã chọn, $R=C-W_s$.
Fractional bound $B_s$ tối đa hóa phần giá trị còn lại với ràng buộc
$0\le x_i\le1$. Lấy vật phẩm theo mật độ, rồi lấy một phần vật phẩm đầu tiên
không vừa, giải đúng relaxation này. Mọi completion nhị phân đều thuộc miền
relaxation, nên:

$$
OPT_s \le U_s = V_s + B_s.
$$

Với $L$ là giá trị incumbent khả thi, cắt nhánh khi $U_s\le L$ là an toàn
nếu $U_s$ thực sự là cận trên. Chi phí A* được biểu diễn bằng giá trị bỏ lỡ:

$$
g(s)=\sum_{j<k}v_{\pi_j}(1-x_{\pi_j}),\qquad
h(s)=\max(0,V_{rem}(s)-B_s),\qquad
f(s)=g(s)+h(s)=V_{all}-U_s.
$$

Các đẳng thức và admissibility ở đây xét trong số học chính xác. Heap dùng
`(f_cost, counter, state)`; counter phá hòa. Solver tạo incumbent tham lam,
lưu nghiệm từ các state một phần và kiểm tra lại bound khi pop. Không cần
đợi leaf để lưu nghiệm vì có thể bỏ toàn bộ vật phẩm chưa quyết định.

Mật độ được so bằng `Fraction(value)/Fraction(weight)`, tránh gộp tỷ lệ khác
nhau thành inf hoặc 0. Solver tính lại tổng từ mask bằng `math.fsum`, không
cộng dồn value theo đường đi. `finite_search_capacity` nới capacity bằng biên
ulp hữu hạn, chặn ở float lớn nhất; incumbent luôn kiểm tra với capacity gốc.
Bound dùng phân số cho sức chứa/gain rồi làm tròn lên khi chuyển float;
remaining capacity và phép cộng current value với gain cũng theo hướng lên.
`g_cost/h_cost` vẫn dùng float để xếp heap, còn pruning dùng `upper_bound`
riêng. Các đẳng thức chi phí ở trên là mô hình toán học, không phải đẳng thức
bit-for-bit của phép tính float.

### 3.2. Firefly: tọa độ, ánh xạ và di chuyển

Mỗi cá thể là $Y_i\in[coord\_min,coord\_max]^n$, khởi tạo bằng uniform.
Bit được tính trực tiếp bằng `int(y >= 0)`, tương đương ngưỡng toán học
$\sigma(y)\ge0.5$ với $\sigma(y)=1/(1+e^{-y})$. Không lấy mẫu Bernoulli theo
sigmoid. Nếu vượt capacity, sửa vector và đánh giá lại; brightness là total
value của vector khả thi sau repair. Tọa độ liên tục vẫn được giữ để di chuyển.

Chỉ khi $brightness_j>brightness_i$:

$$
r_{ij}^2=\frac{\sum_{d=1}^{n}(Y_{jd}-Y_{id})^2}{n},\qquad
\beta_{ij}=\beta_0 e^{-\gamma r_{ij}^2},
$$

$$
Y_i\leftarrow\operatorname{clip}\bigl(
Y_i+\beta_{ij}(Y_j-Y_i)+\alpha_t\epsilon,
coord\_min,coord\_max\bigr),\qquad
\epsilon_d\sim U(-0.5,0.5).
$$

Khi gamma bằng 0, code dùng beta0 trực tiếp. Với gamma dương, hàm
`gamma_times_r_squared` tích lũy bình phương delta bằng Fraction rồi nhân gamma
trước khi chuyển float, tránh overflow r² trung gian. Tuy nhiên nhánh
`product > 709` trong attractiveness vẫn trả 0 quá sớm; xem mục 4.
Alpha bắt đầu từ config.alpha
và nhân alpha_decay sau mỗi vòng hoàn tất. Vị trí/brightness cập nhật ngay
trong vòng lặp cặp, nên thứ tự xét có ảnh hưởng. Bước mới có thể kém hơn;
best-so-far được giữ riêng và chỉ thay khi tìm thấy giá trị lớn hơn.

Không có bước nhiễu riêng cho cá thể sáng nhất hoặc các cặp đồng hạng. Nếu
toàn đàn có cùng brightness thì không có di chuyển, kể cả alpha lớn. Vì
binary mapping chỉ phụ thuộc dấu, nhiều tọa độ khác nhau cùng objective;
history phẳng không chứng minh tối ưu. Miền tọa độ nằm hoàn toàn một phía
của 0 cũng hạn chế các vector có thể sinh ra.

Firefly dùng `np.random.default_rng(seed)`; seed âm được mã hóa thành
`[abs(seed), 1]`. RNG Python/NumPy toàn cục không bị thay đổi.

### 3.3. Dừng, history và kết quả

Cả hai dùng `perf_counter`; setup được tính vào thời gian. Đây là kiểm tra
theo từng bước, không ngắt tức thì sorting, repair hoặc một lần đánh giá.
Vì vậy thời gian thực có thể vượt deadline trong bước đang chạy.

A* trả `max_expanded` khi còn công việc sau ngân sách nút; nếu toàn bộ
frontier đã xử lý/tỉa, trả `optimal` theo các cận hiện tại. Firefly dừng theo
max_iterations hoặc deadline, không có ngưỡng dừng do hội tụ. Status FA ưu
tiên `time_limit` nếu đồng hồ kết thúc đã chạm deadline, còn lại `max_iter`.

Cả hai nhận keyword-only `stop_check`; callable trả true yêu cầu dừng hợp tác,
solver trả incumbent với `time_limit`. GUI dùng interruption của QThread làm
hook, nhưng signal hủy riêng còn thiếu ở một nhánh Compare (xem interface).

History FA không ghi mốc khởi tạo và chỉ append sau vòng hoàn tất. History
không giảm, có thể rỗng nếu timeout sớm. `iterations == len(history)`; khi
chạy đủ vòng, mốc cuối bằng total_value. Khi timeout giữa vòng, total_value
có thể tốt hơn mốc cuối. Không bắt buộc FA tìm optimum dù mọi vật phẩm đều vừa.

## 4. Giới hạn đã xác minh

- **Các lỗi A* trong audit đã có regression:** tổng mất số hạng nhỏ, mật độ
  overflow/underflow, cận làm tròn xuống và search capacity tràn đã được sửa.
  Bộ brute-force oracle nhỏ đạt cho các trường hợp thử; oracle dùng chung
  evaluator Core nên độc lập về tìm kiếm, không độc lập hoàn toàn về số học.
- **Firefly còn lỗi cắt attractiveness:** `beta0=1e100`, gamma `710`, delta
  `[1]`, n=1 phải cho `4.47628622567513e-209`, nhưng nhánh tích > 709 trả 0.
  Đây là failure của `tests/test_audit_integration.py`, chưa được sửa. Cơ chế
  Fraction đã sửa overflow r² trước gamma, không giải quyết lỗi cutoff này.
- **Tràn tổng value:** evaluator trả inf nếu tổng vượt miền float. Hai solver
  chỉ lưu incumbent khả thi có tổng hữu hạn, nên có thể bỏ ứng viên objective
  không biểu diễn được. Không chứng nhận `optimal` như tối ưu tổng thực trên
  miền objective tràn; không đánh đồng hữu hạn từng Item với hữu hạn tổng.
- **Repair:** dùng tỷ lệ chính xác để sắp thứ tự và kiểm tra feasibility theo
  Core, nhưng không bảo đảm tối ưu. Dataset rỗng/capacity 0 vẫn bị từ chối.
- **GUI:** Compare bị hủy trong bước A* không phát signal `cancelled` do return
  sớm. Đóng cửa sổ với solver hợp tác đã qua subprocess tests, không phải bảo
  đảm cho mọi thời điểm shutdown/event loop hay solver không hợp tác.

Kiểm chứng ngày 14/12/2026: 167 test method; 165 đạt toàn bộ, 2 không đạt,
không skip. Pytest ghi `166 passed, 1107 subtests passed, 2 failed` vì một lỗi
là subtest Compare của method cha vẫn được ghi pass. Các test cũ không phát
hiện regression trong lượt chạy này; không suy ra dự án đúng toàn miền.

Các trạng thái, metrics và giới hạn GUI/benchmark nằm trong
[INTERFACE_CONTRACT.md](INTERFACE_CONTRACT.md); quy tắc tổng và định dạng file
nằm trong [DATA.md](DATA.md). Kết quả thực nghiệm trong README là các bản ghi
đang lưu, với nhãn optimal do solver báo và cấu hình cụ thể, không thay thế
chứng minh đúng đắn cho mọi đầu vào float.
