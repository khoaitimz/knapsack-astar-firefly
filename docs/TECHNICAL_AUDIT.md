# TECHNICAL AUDIT

**Dự án:** 0/1 Knapsack – A* Search & Firefly Algorithm  
**Ngày tổng hợp:** 13/12/2026, Asia/Ho_Chi_Minh  
**Source nền:** `78164e0bc9a9c7817100754fe3ef15d14a81584f`, nhánh `main`  
**Phạm vi:** 18 file Python, test, bốn tài liệu chính, dataset mẫu và artifact benchmark.

Source/test Python chưa thay đổi so với commit nền. `README.md`, `docs/DATA.md`,
`docs/INTERFACE_CONTRACT.md`, `docs/SUMMARY.md` đã được đồng bộ trong working tree
trước khi lập báo cáo, chưa commit. Báo cáo này không thực hiện các bản sửa
thuật toán, GUI hoặc test được đề xuất.

Các số dòng của source/test dưới đây đối chiếu trực tiếp với commit nền; links
dùng đường dẫn tương đối của repository. Manifest lưu SHA-256 của source,
bốn tài liệu và các bản chứng cứ để phát hiện thay đổi sau audit.

## 1. Executive Summary

**Đánh giá tổng thể: FAIL đối với bàn giao một exact solver đáng tin cậy hoặc
GUI dùng tự do. WARNING đối với demo CLI có kiểm soát trên các mẫu đã xác minh.**

Kiến trúc có đủ các tầng chính, cả hai solver chạy được, dùng chung model và
evaluator. 89/90 test hiện có đạt, 6/6 integration test đạt. Tuy nhiên A* có
phản ví dụ trả `optimal` sai; GUI có crash khi đóng cửa sổ giữa lượt chạy,
race khi đổi dataset và thay capacity âm thầm. Benchmark có số liệu snapshot
nhất quán nhưng chưa bảo vệ ranh giới kết quả và định danh dataset.

Phát hiện **20 lỗi xác nhận: 2 Critical, 7 High, 10 Medium, 1 Low**.
Đây là số finding, không phải số pytest thất bại. Pytest có đúng một test case
thất bại; các lỗi khác được xác nhận bằng oracle, fixture hoặc Qt thật.

| Hạng mục | Kết quả | Bằng chứng chính |
| :--- | :--- | :--- |
| Core | FAIL | Validation/repair cơ bản PASS; CSV có thể mất vật phẩm, tổng value tràn không có policy thống nhất |
| A* | FAIL | Cấu trúc state/heap PASS; A01–A03 phá bảo đảm optimality |
| Firefly | FAIL ở cấu hình cực trị; PASS trên các miền đã thử thông thường | Feasibility/best/seed/history PASS; F01 sai phép tính movement ở config được chấp nhận |
| Integration/GUI | FAIL | Chạy riêng/compare PASS; crash, race và capacity coercion xác nhận |
| Bộ test hiện có | FAIL | 89 passed, 1 failed; lỗi fixture timeout T01 |
| Artifact benchmark | PASS về nhất quán số liệu | 308 records, 28 summary, 35 ô README, 4 PNG đối chiếu được |
| API và phương pháp benchmark | FAIL / WARNING | B01–B04; budget thay đổi theo n, thiếu metadata và phép đo lặp A* |
| Bốn tài liệu sau đồng bộ | PASS trong phạm vi kiểm tra | 20 chữ ký/default, 16 link/anchor, 3 ví dụ Python, 3 lệnh CLI được kiểm tra |

Quy ước kết quả:

| Nhãn | Ý nghĩa |
| :--- | :--- |
| **PASS** | Đúng trong phạm vi nêu rõ và có bằng chứng; không suy rộng thành chứng minh mọi đầu vào |
| **WARNING** | Rủi ro, giới hạn thiết kế/phương pháp hoặc cần quyết định/kiểm tra thêm |
| **FAIL** | Có vi phạm đã xác nhận bằng phép thử hoặc đường code xác định |
| **NOT TESTED** | Chưa đủ điều kiện/phạm vi để xác minh; không được tính là PASS |

Severity được đánh giá theo tác động của dự án: **Critical** phá chứng nhận
exact/optimal; **High** gây crash, đổi bài toán, mất dữ liệu hoặc sai nhóm/
reference thống kê; **Medium** ảnh hưởng miền biên, lifecycle, validation,
báo cáo hoặc chất lượng test; **Low** lỗi dữ liệu hiển thị nhỏ, có đường né.
P0/P1/P2 là thứ tự triển khai đề xuất, không thay thế severity.

## 2. Source Code Inventory

### 2.1. Toàn bộ Python source/test ở commit nền

| File | Chức năng và phụ thuộc chính |
| :--- | :--- |
| `main.py` | CLI A*, chọn GUI mặc định, fallback khi import GUI lỗi; core + algorithms, GUI import theo mode |
| `core/knapsack.py` | Item, KnapsackProblem, SolutionResult và validation trường |
| `core/dataset.py` | Sinh/validate/load/save JSON/CSV; dùng core.knapsack |
| `core/evaluation.py` | Tổng dùng fsum, feasibility, repair, fractional bound |
| `core/__init__.py` | Export ba model dùng chung |
| `algorithms/astar.py` | State bất biến, heap, greedy incumbent, bound/pruning, giới hạn tài nguyên |
| `algorithms/firefly.py` | FireflyConfig, RNG riêng, encoding, movement, repair, best/history; dùng NumPy |
| `algorithms/__init__.py` | Eager export cả hai solver và cấu hình |
| `gui/main_window.py` | Form, SolverWorker/QThread, bảng kết quả và canvas hội tụ |
| `gui/__init__.py` | Eager export cửa sổ và worker |
| `experiments/benchmark.py` | Kịch bản, chạy lặp, summary, CSV/JSON/PNG; dùng Matplotlib Agg |
| `experiments/__init__.py` | Eager export run/export benchmark |
| `tests/test_core.py` | 54 test về model, dataset, evaluator, repair, bound |
| `tests/test_astar.py` | 12 test A*, brute-force nhỏ, trạng thái và giới hạn |
| `tests/test_firefly.py` | 11 test cấu hình, movement, seed, history, repair/timeout |
| `tests/test_main.py` | 7 test CLI, dữ liệu, forwarding và fallback |
| `tests/test_integration.py` | 6 test import, end-to-end dataset/solver và export benchmark |
| `tests/__init__.py` | Package test |

### 2.2. Tài nguyên hỗ trợ

| Nhóm | Nội dung |
| :--- | :--- |
| `README.md` | Cài đặt, chạy, protocol và bảng kết quả snapshot |
| `docs/DATA.md` | Model, schema, load/save/generator, phép tổng, feasibility và bound |
| `docs/INTERFACE_CONTRACT.md` | API, status, metrics, signals, flow và lỗi thực tế |
| `docs/SUMMARY.md` | Công thức A*/FA, giả thiết toán học và giới hạn đã xác minh |
| `assets/datasets/sample_01` đến `sample_06` | Sáu cặp JSON/CSV; README kèm nghiệm tối ưu tham khảo |
| `experiments/results/` | Hai cặp records/summary CSV/JSON và bốn PNG |
| `requirements.txt` | NumPy, PySide6, Matplotlib, pytest, chỉ có cận phiên bản dưới |
| `.gitignore` | Loại bytecode, venv, cache và file tạm |

Không thiếu module chính theo interface. Không còn stub NotImplementedError.
Repository chưa có workflow CI trong `.github/` hoặc bộ test GUI lifecycle riêng.
Thiếu các kiểm thử đó là WARNING, không chứng minh CI bên ngoài chưa được cấu hình.

## 3. Core Audit

### 3.1. Model, validation và dữ liệu biên

| Kiểm tra | Kết quả | Quan sát |
| :--- | :--- | :--- |
| Item immutable, weight dương, value không âm/hữu hạn | PASS | Constructor từ chối bool, chuỗi số trực tiếp, NaN/Inf và miền âm |
| Dataset rỗng/capacity 0 | PASS | Bị từ chối bằng ValueError theo contract hiện tại |
| Value 0 | PASS | Được chấp nhận; không tạo chia cho 0 vì weight vẫn dương |
| Item weight > capacity | PASS | Dataset hợp lệ; chọn item đó là không khả thi; tập rỗng luôn khả thi |
| Item/ID trùng | PASS theo contract; WARNING về định danh | Giữ từng vị trí, không khử trùng; ID không phải khóa duy nhất |
| JSON/CSV sai schema, số hoặc encoding | PASS trong ma trận đã thử | Báo lỗi phù hợp; file thiếu FileNotFoundError |
| Generation, seed và khoảng sinh | PASS | RNG riêng, giữ bounds nhỏ, seed tái lập, không đổi global RNG |
| CSV round-trip với ID # | FAIL | C01: mất row dữ liệu |
| Tổng value vượt float | FAIL về contract xuyên module | C02: evaluator trả inf nhưng result từ chối |

Đã chạy 122 ca bổ sung theo contract cơ bản và 640 so sánh tập con về tổng/
capacity/repair; đều đạt trong phạm vi đó. Các lỗi numeric và round-trip
chuyên biệt được kiểm tra riêng, không bị kết quả PASS cơ bản phủ nhận.

### 3.2. Tổng, constraint và result

Evaluator dùng `math.fsum` trên bit được chọn, so sánh `weight <= capacity`
không epsilon. Ví dụ weight 0.1 và 0.2 có tổng float lớn hơn capacity 0.3;
việc báo không khả thi là đúng theo quy ước hiện tại, không tự xếp là lỗi.
Property tổng của KnapsackProblem dùng sum; A* còn dùng cộng tuần tự. Sự
không thống nhất có hậu quả được chứng minh ở A01.

Repair sắp theo density tăng, cùng density bỏ item nặng trước, cùng cả hai
thì chỉ số nhỏ trước. Trọng lượng của suffix được tính lại bằng fsum, binary
search số item loại bỏ. Weight dương và suffix rỗng khả thi bảo đảm kết thúc.
5.918 vector repair ở phép thử mở rộng đều khả thi. Repair không hứa tối ưu.

SolutionResult kiểm tra list bit nguyên 0/1, indices duy nhất khớp bit,
status hợp lệ và tổng/thời gian hữu hạn không âm. **PASS về kiểm tra cấu
trúc; WARNING nếu caller coi đây là kiểm chứng theo problem.** Result không
giữ problem nên không tự xác minh tổng/capacity. Consumer phải đánh giá lại.
KnapsackProblem còn mutable; validate_problem phát hiện items công khai lệch
tuple nội bộ, nhưng solver chưa luôn gọi validator ở đầu vào.

## 4. A* Algorithm Audit

### 4.1. Phần đúng về cấu trúc và điều kiện

| Thuộc tính | Kết quả | Bằng chứng |
| :--- | :--- | :--- |
| State và mask theo chỉ số gốc | PASS | 200 bài toán, 1.139 state/heap pop kiểm tra invariant |
| Mỗi item tối đa một lần | PASS | Level tăng, cùng một hoán vị chỉ số; chọn/bỏ đúng một item mỗi mức |
| Heap và phá hòa | PASS | Lấy đúng minimum (f_cost,counter), không so sánh trực tiếp state |
| Lưu incumbent từ state một phần | PASS | Mọi item còn lại có thể bỏ; lưu trước khi tỉa/dừng |
| Số nút giới hạn | PASS trong phép thử | Mở rộng đúng ngân sách; hoàn tất ở nút cuối có thể trả optimal |
| Timeout/bảo toàn incumbent | PASS theo cơ chế hợp tác | Setup -> empty hoặc partial greedy; giữa search -> best khả thi |
| Optimality trên mọi input hợp lệ | FAIL | A01, A02; cận helper còn vi phạm invariant A03 |

### 4.2. Lập luận toán học và chỗ bị phá vỡ

Tại state s, gọi V_s là value đã chọn, B_s là optimum fractional relaxation
của các item chưa quyết định. Với density đúng và số học chính xác,
`OPT_s <= U_s = V_s + B_s`. Cắt `U_s <= L`, với L là incumbent khả thi,
là an toàn, kể cả dấu bằng. Biểu diễn cost bỏ lỡ cho
`g = value đã bỏ`, `h = max(0, V_remaining-B_s)`, `f = V_all-U_s` là phù hợp.

Code float chưa duy trì giả thiết bound. A01 làm mất số hạng trong V_s và
gate incumbent; A02 làm sai thứ tự tỷ lệ thực; A03 cho bound thấp hơn một
nghiệm khả thi. Vì thế hết frontier hiện chỉ có nghĩa hết các nhánh mà code
giữ lại, chưa luôn chứng minh tối ưu. Heap đúng không khắc phục pruning sai.
Margin `n * ulp(capacity)` không giải quyết toàn bộ sai số, và có A04 overflow.

### 4.3. So sánh độc lập với brute force

Oracle vét mọi vector, tự tính weight/value bằng math.fsum, không gọi solver,
bound hoặc evaluator của dự án. Nó xác minh optimum theo quy ước float của
core, không mặc định đây là chứng minh bài toán số thực vô hạn độ chính xác.

| Campaign | Miền | Khớp oracle | Kết quả |
| :--- | :--- | ---: | :--- |
| A, seed 20261212 | 6 dataset mẫu | 6/6 | PASS |
| A | 1.000 bộ integer, n=1–12 | 1000/1000 | PASS |
| A | 1.000 bộ phân số nhị phân, n=1–10 | 1000/1000 | PASS |
| A | 1.000 bộ decimal, n=1–10 | 1000/1000 | PASS trong tập mẫu |
| A | 1.000 bộ mixed magnitude, n=2–10 | 995/1000 | FAIL: 5 ca sai đều báo optimal |
| B, seed 20261213 | 6 mẫu + 500 integer + 500 decimal, n≤10 | 1005/1006 | FAIL: thêm một ca decimal lệch 1 ULP |
| Targeted regression | A01 + density overflow + density underflow | 0/3 | FAIL |

Các campaign có thể trùng dataset mẫu/phản ví dụ; không cộng các tỷ lệ này
thành một ước lượng xác suất lỗi. 4.200 cận suffix số nguyên không thấp hơn
optimum rời rạc; đây không chứng minh admissibility cho decimal/cực trị.
Phản ví dụ, seed và giá trị được giữ trong evidence.

Trên sample_01: ngân sách 1 nút -> value 38/max_expanded; 6 nút -> value
39/max_expanded; 7 nút -> value 39/optimal. Phân biệt tìm thấy optimum với
chứng minh đã xong là đúng về thiết kế; nhãn optimal còn bị A01–A03 làm sai.

## 5. Firefly Algorithm Audit

| Nội dung | Kết quả | Kết luận |
| :--- | :--- | :--- |
| Movement | PASS trong miền đã đối chiếu | Y_i += beta*(Y_j-Y_i)+alpha*noise rồi clip; 10 bước kiểm tra độc lập khớp |
| Distance/attractiveness | PASS thông thường; FAIL cực trị | r²=dot(delta,delta)/n, beta=beta0*exp(-gamma*r²); F01 overflow |
| Brightness/maximization | PASS | Value sau repair; chỉ đi về cá thể sáng hơn |
| Binary mapping | PASS | Dấu y>=0 tương đương ngưỡng sigmoid 0.5; không lấy mẫu Bernoulli |
| Feasibility/best-so-far | PASS trong campaigns | Mọi candidate được chấp nhận đã kiểm tra khả thi, best được giữ riêng |
| Alpha/beta/gamma | PASS thông thường | Alpha giảm sau vòng hoàn tất; gamma=0 dùng beta0 |
| Seed/history | PASS khi đủ vòng | Cùng seed/config/input cho cùng result và metrics; global RNG không đổi |
| Global convergence/optimum | WARNING, không được bảo đảm | Heuristic không hứa optimum; đồng hạng có thể không di chuyển |

Campaign 300 bài toán: 300 kết quả hợp lệ, best được bảo toàn, history không
giảm, seed tái lập và đủ vòng; đã quan sát 38.449 lượt đánh giá (gồm cả vector
trước repair có thể không khả thi). Campaign khác 200 lượt kiểm tra trực tiếp
14.178 candidate được chấp nhận và 200 kết quả cuối, không vi phạm capacity.
Hai tập đếm có ý nghĩa khác nhau, không được diễn giải mọi vector trước repair
đều phải khả thi.

Đã thử không item (constructor từ chối), toàn quá nặng (empty), toàn vừa,
capacity 1e-300/5e-324/float hữu hạn lớn nhất, đồng value, weight/value nhiều
thang độ lớn và weight tổng overflow. Các ca trả result có tổng biểu diễn
được đều khả thi trong phép thử. Tổng value overflow là C02.

History ghi best sau mỗi vòng hoàn tất, không ghi khởi tạo. Timeout giữa
vòng có thể giữ best tốt hơn history[-1], đúng tài liệu. `max_iter` không có
nghĩa hội tụ/tối ưu. Đồng hạng cả đàn không chuyển động dù alpha lớn là biến
thể được source mô tả; không tự thay công thức vì một lần không đạt optimum.

## 6. Integration Audit

Luồng thực tế:

```mermaid
flowchart TD
    I[File / Generator / Form] --> P[KnapsackProblem]
    P --> CLI[CLI A*]
    P --> W[GUI SolverWorker]
    P --> B[run_benchmark]
    CLI --> S[A* / Firefly theo mode]
    W --> S
    B --> S
    S --> R[SolutionResult]
    R --> G[GUI / CLI hiển thị]
    R --> E[Benchmark records / summary / CSV / JSON / PNG]
```

CLI hiện chỉ chọn A*; worker và benchmark có cả hai solver. Không có cạnh
GUI -> Benchmark tự động: benchmark chạy lại solver, không nhận result có sẵn.

| Kiểm tra | Kết quả | Bằng chứng |
| :--- | :--- | :--- |
| Cùng quy ước và cấu trúc | PASS | 24 đường JSON/CSV -> solver -> result, totals/indices đúng, input không đổi |
| GUI forwarding | PASS | Spy xác nhận time/node limits, P/I, alpha/decay/beta0/gamma/seed |
| A*, FA và compare | PASS bình thường | Qt thật chạy cả ba mode; compare A* rồi FA tuần tự |
| Thread affinity | PASS trong kịch bản thử | Solver ở background, callback render ở main thread |
| GUI responsiveness | PASS trong workload thử | Hai solver timeout khoảng .2s mỗi solver; timer GUI chạy 29 lần, gap lớn nhất khoảng 38.7ms |
| Đổi dataset/đóng cửa sổ/concurrent API | FAIL | G01, G02, G04; không thể tuyên bố GUI không có race/hang |
| Capacity qua form | FAIL | G03 thay dữ liệu đầu vào |
| Import độc lập | PASS về không có vòng gây lỗi | Ba thứ tự import mới đều thành công |
| Dependency tối thiểu | WARNING | algorithms.__init__ nạp NumPy khi chỉ cần A*; experiments nạp pyplot khi chưa vẽ |

Core chủ yếu dùng ValueError/FileNotFoundError; solver còn lọt TypeError/
AttributeError (I01). CLI bắt ValueError/OSError; worker chuyển Exception
thành chuỗi error; callback render có thể lọt lỗi; benchmark để exception
thoát ra và dừng. Đây chưa là một hợp đồng lỗi xuyên tầng nhất quán.

NOT TESTED: GUI tương tác native qua bàn phím/chuột trên nhiều OS; thử stress
luồng dài hạn/hiệu năng bộ nhớ; mọi lịch xen kẽ signal. Việc dùng Qt thật
offscreen xác nhận các tình huống nêu trên, không chứng minh hết mọi race.

## 7. Testing Results

### 7.1. Môi trường và lệnh

Python mặc định thiếu pytest/PySide6/Matplotlib: **lỗi môi trường đã nhận diện**.
Đã tạo venv tạm, không thay Python chính hoặc requirements, rồi chạy với:

- Python 3.12.7; NumPy 2.5.4; pytest 9.2.0.
- PySide6 6.12.1; Matplotlib 3.11.2; macOS 27.0.1 arm64.
- Qt offscreen; MPLCONFIGDIR trỏ thư mục tạm có quyền ghi.

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -v
```

| Bộ test | Passed | Failed |
| :--- | ---: | ---: |
| Core | 54 | 0 |
| A* | 12 | 0 |
| Firefly | 10 | 1 |
| CLI/main | 7 | 0 |
| Integration | 6 | 0 |
| **Tổng** | **89** | **1** |

614 subtest cũng đạt; chúng không phải 614 test case độc lập bổ sung vào 90.
Exit code pytest là 1, nên toàn suite **FAIL**, không được ghi all tests passed.

### 7.2. Phân biệt nguyên nhân

| Nhóm | Kết quả |
| :--- | :--- |
| Môi trường | Thiếu dependency ở Python mặc định; đã khắc phục điều kiện chạy bằng venv |
| Test T01 | Expected/clock fixture cũ; repair đã thành công trước deadline, solver giữ best là đúng |
| Thuật toán | A01/A02/F01 và vi phạm bound A03 xác nhận riêng, chưa bị test hiện có bắt |
| Integration | Test hiện có xanh nhưng chưa test lifecycle; kịch bản Qt bổ sung xác nhận G01/G02/G03 |

Không sửa test chỉ để xanh, không làm solver bỏ incumbent đúng để đáp ứng
expected cũ. Phân biệt fixture sai với lỗi thuật toán không miễn trừ các
regression độc lập đã tìm thấy.

### 7.3. Phần chưa được xác minh

**NOT TESTED:** ma trận Python >=3.10 trên Windows/Linux/native macOS GUI,
toàn miền NumPy/PySide6/Matplotlib cho phép bởi requirements, CI remote hiện
tại, thời gian/máy của benchmark gốc và bài toán lớn hơn suite n=200.
Không có báo cáo coverage phần trăm được đo; không suy diễn 89 test đạt thành
một tỷ lệ code coverage.

## 8. Benchmark Audit

### 8.1. Protocol thực tế

- 28 dataset: 7 kích thước (10,15,20,30,50,100,200), mỗi kích thước 4 dạng.
- Random/tight/wide: seed generator lần lượt 1000+n/3000+n/4000+n, ratio
  .5/.25/.8. Correlated: seed 2000+n, value=round(weight*2.4,2), ratio .5.
- A*: một lượt/dataset, time limit 5s, max nodes 100000.
- FA: full experiment chạy 10 lượt/dataset, seed 42–51, time limit 5s/lượt.
  Hàm run_benchmark gọi riêng mặc định 5 lượt.

| n | Population | Iterations |
| :--- | ---: | ---: |
| 10/15/20 | 20 | 80 |
| 30/50 | 16 | 50 |
| 100/200 | 12 | 30 |

Runtime lấy từ perf_counter trong solver, gồm setup/search/repair, loại sinh
dataset và export/plot. Đo wrapper ngoài solver cho sai khác mean khoảng
.537ms A* và .0146ms FA ở lần chạy audit; vị trí mốc timer và scheduling có
ảnh hưởng. Không có phép đo lặp A* để ước lượng nhiễu runtime.

Mean dùng fmean; std dùng pstdev, chia cho N. Đây là thống kê mô tả 10 run;
nếu báo ước lượng độ lệch chuẩn của phân phối từ mẫu thì cần chọn stdev và
nêu rõ. Ví dụ random_n10: population std=10.949366; sample std=11.541646.
Best-of-10 hưởng ngân sách tổng 10 run; không được diễn giải runtime mean
một run là chi phí tìm best-of-10.

### 8.2. Gap, artifact và tính công bằng

Gap summary = 100*(A* value - FA mean)/A* value, chỉ khi status optimal và
value dương. Ngoài ra sentinel -1 và gap_available=False, gồm cả optimum 0.
Điều kiện gate đúng hướng nhưng chưa kiểm tra độc lập feasibility/chứng nhận
(B02). Kịch bản A01 có thể làm gap âm dù reference mang nhãn optimal.

| Kiểm chứng artifact snapshot | Kết quả |
| :--- | :--- |
| 308 records, 28 summary; mỗi bài 1 A* + 10 FA, run_id FA 0–9 | PASS |
| Records/summary CSV so với JSON | PASS: không có chênh lệch |
| Tính lại summary từ records | PASS: mọi trường khớp |
| 35 ô số liệu README sau làm tròn và status | PASS |
| Tái tạo 4 PNG từ dữ liệu snapshot | PASS: giống từng byte |
| Kiểm tra lại vector của lượt chạy gốc | NOT TESTED trực tiếp: artifact không lưu vector |
| Chạy lại source/config hiện tại | PASS trong suite: 308 result đều đánh giá lại khả thi |

Chạy lại đủ 28 kịch bản mất khoảng 36.65s. 280 bản ghi FA khớp mọi trường
ngoài runtime; value/weight A* khớp. Một dòng correlated_n200 đổi time_limit
(71935 expanded) thành max_expanded (100000 expanded); runtime khác nhau là
bình thường giữa môi trường. Không gán runtime audit mới cho bảng README cũ.

Bốn PNG đúng với dữ liệu hiện tại nhưng cách trình bày còn WARNING: gộp bốn
dạng che khác biệt; không error bar; biểu đồ endpoint chỉ là run 0 theo n,
không là đường hội tụ theo iteration. Nhánh thiếu gap vẽ 0 là FAIL B03.

Kết luận FA nhanh hơn ở n lớn chỉ đúng với trung bình protocol này. Ví dụ
n=200 trong snapshot: A* khoảng 34.38/36.02/32.59ms trên random/tight/wide,
FA tương ứng 130.85/251.37/60.12ms; riêng correlated A* khoảng 5000ms kéo
trung bình tăng. Đồng thời P/I của FA giảm theo n. Cần giữ ngân sách so sánh
rõ, lặp runtime A*, nhiều seed dataset và tách scenario trước khi khái quát.

Records thiếu seed/config, source commit, môi trường, thời điểm và vector.
PNG chỉ có metadata Matplotlib. Việc tái tạo số liệu không chứng minh được
máy/thời điểm thực hiện lần đo gốc. B01/B02/B04 là lỗi API đã xác nhận, không
khẳng định mọi số liệu snapshot sai.

## 9. Documentation Audit

| Tài liệu sau đồng bộ | Kết quả | Nội dung đã chỉnh/đối chiếu |
| :--- | :--- | :--- |
| README.md | PASS trong phạm vi kiểm tra | Cài đặt hai hệ shell, CLI/GUI/benchmark, seed/budget, nguồn snapshot, giới hạn và test fail thực tế |
| docs/DATA.md | PASS | Item/Problem, validation, duplicate IDs, load/save, tổng fsum, capacity, inf và bound float |
| docs/INTERFACE_CONTRACT.md | PASS | Chữ ký/default, result/status/metrics, signal worker, flow thực tế và ngoại lệ |
| docs/SUMMARY.md | PASS | Công thức normalized distance, mapping xác định, branch-and-bound có giả thiết, phản ví dụ numeric |

Đã kiểm tra 20 chữ ký/default với source, 16 link/anchor, chạy 3 ví dụ Python
và 3 lệnh CLI, đối chiếu lại 35 ô số liệu. Ví dụ full experiment trong kiểm
tra tài liệu dùng một dataset và output tạm để tránh ghi đè; suite đầy đủ
đã chạy riêng trong benchmark audit.

WARNING: Source docstring/comment còn mô tả admissibility không kèm giới hạn
float (astar.py:20) và cách cộng input-order cũ (astar.py:137); core còn gọi
ID là unique dù constructor không enforce (knapsack.py:51). Đây là việc cần
đồng bộ tiếp khi sửa source, không được xem bốn tài liệu đã sửa là đã sửa bug.
Lệnh PowerShell/native Windows được đối chiếu cú pháp nhưng chưa chạy trên Windows.

## 10. Critical Bugs

Mục này là danh mục tất cả lỗi xác nhận, gồm các severity Critical/High/
Medium/Low. Mỗi finding có function, dòng, cơ chế, tác động, bằng chứng và
tiêu chí sửa. Chi tiết số liệu xem thư mục evidence; các fixture lỗi được
ghi rõ để không nhầm với lỗi xuất hiện tự nhiên trong snapshot.

### A01. A* cắt mất nhánh tốt hơn và báo optimal sai

**Kết quả: FAIL · Severity: Critical · Ưu tiên: P0**

- **File/function/dòng:** [algorithms/astar.py:136](../algorithms/astar.py#L136) — `solve_astar.consider_solution` — `if value > best_value:`; [algorithms/astar.py:242](../algorithms/astar.py#L242) — `solve_astar.enqueue_child` — `child_upper = value + remaining_gain`; [algorithms/astar.py:245](../algorithms/astar.py#L245) — `solve_astar.enqueue_child` — `child_upper <= best_value`; [algorithms/astar.py:267](../algorithms/astar.py#L267) — `solve_astar` — `value=state.current_value + item.value`.
- **Mô tả:** Tổng value tuần tự làm mất số hạng nhỏ. Gate trước evaluator có thể bỏ qua candidate tốt hơn; cận child cũng có thể thấp hơn completion thực.
- **Vì sao là lỗi:** Pruning chỉ đúng khi cận bao phủ mọi completion và incumbent được cập nhật theo cùng objective với evaluator. Code trộn tổng tuần tự với math.fsum.
- **Tác động:** Mất nghiệm tối ưu trong miền đầu vào hợp lệ nhưng vẫn trả status optimal; gap và kết luận thực nghiệm dựa vào nhãn này có thể sai.
- **Bằng chứng:** Items (value, weight) = [(1e16,1), (0.9,1), (0.6,0.9), (0.6,0.9)], capacity=2.8. A* trả [1,1,0,0], value=10000000000000000; vét cạn bằng math.fsum đạt [1,0,1,1], value=10000000000000002. Trace: state mask=5, level=3 có child_upper=best=1e16 và bị cắt, trong khi completion đạt 1e16+2. Dùng bound rất rộng vẫn còn gate cập nhật incumbent gây sai.
- **Khắc phục đề xuất:** Chốt một quy ước số học chung cho core và state; đánh giá candidate bằng objective chuẩn, không để tổng kém chính xác chặn evaluator. Tính tổng và cận bảo thủ có chứng minh, bao phủ cả quy tắc làm tròn feasibility của core. Không dùng epsilon cố định hoặc nới assertion để che sai lệch.
- **Điều kiện nghiệm thu:** Phản ví dụ, dữ liệu nhiều thang độ lớn và randomized oracle đều khớp; mọi nhánh bị tỉa phải có cận an toàn theo objective đã công bố.
- **Dấu vết:** astar_verification.json; additional_checks.json

### A02. Density overflow/underflow làm fractional bound không còn là cận trên

**Kết quả: FAIL · Severity: Critical · Ưu tiên: P0**

- **File/function/dòng:** [core/knapsack.py:68](../core/knapsack.py#L68) — `Item.density` — `return self.value / self.weight`; [algorithms/astar.py:108](../algorithms/astar.py#L108) — `solve_astar` — `key=lambda index: problem[index].density`; [core/evaluation.py:179](../core/evaluation.py#L179) — `compute_upper_bound` — `problem[left].density < problem[right].density`; [algorithms/astar.py:215](../algorithms/astar.py#L215) — `solve_astar` — `if state.upper_bound <= best_value:`.
- **Mô tả:** Các tỷ lệ khác nhau về toán học cùng bị biểu diễn thành inf hoặc 0. Sort giữ thứ tự input khi hòa; kiểm tra thứ tự dùng lại cùng tỷ lệ nên không phát hiện.
- **Vì sao là lỗi:** Greedy fractional knapsack chỉ cho bound tối ưu của relaxation khi thứ tự mật độ thực đúng. Tỷ lệ đã mất thông tin không đáp ứng giả thiết này.
- **Tác động:** Có thể cắt ngay root và trả optimal sai nhiều bậc độ lớn.
- **Bằng chứng:** [(1e210,1e-100),(1e150,1e-210),(1e200,1e-200)], capacity=1e-200: mọi density thành inf; bound khoảng 1e110, A* trả optimal=1e150, oracle=1e200. Trường hợp underflow: [(1e-210,1e210),(1e-200,1e190),(1e-150,1e200)], capacity=1e200: trả 1e-200 thay vì 1e-150.
- **Khắc phục đề xuất:** So sánh tỷ lệ bằng biểu diễn không mất miền giá trị, ví dụ cross-product số nguyên tùy ý từ as_integer_ratio, hoặc hệ số nguyên đã được định nghĩa trong schema. Dùng chung thứ tự này trong A*, bound và repair; kiểm tra rounding của bound độc lập với sort.
- **Điều kiện nghiệm thu:** Cả hai phản ví dụ khớp oracle; thứ tự tỷ lệ khớp phép so sánh rational trên các số float hợp lệ.
- **Dấu vết:** astar_verification.json; additional_checks.json

### A03. Hàm upper bound có thể thấp hơn một completion khả thi

**Kết quả: FAIL · Severity: High · Ưu tiên: P0**

- **File/function/dòng:** [core/evaluation.py:195](../core/evaluation.py#L195) — `compute_upper_bound` — `rem_cap -= item.weight`; [core/evaluation.py:201](../core/evaluation.py#L201) — `compute_upper_bound` — `gains.append((rem_cap / item.weight) * item.value)`; [core/evaluation.py:204](../core/evaluation.py#L204) — `compute_upper_bound` — `return _sum_nonnegative(gains)`.
- **Mô tả:** Cộng/trừ và phép nhân phân số không được làm tròn theo hướng bảo thủ; dùng fsum cho gain chưa bù được sai số trước đó.
- **Vì sao là lỗi:** Một upper bound nhỏ hơn giá trị của nghiệm khả thi vi phạm invariant cần cho branch-and-bound. Bù ulp vào capacity ở A* chưa chứng minh an toàn cho toàn bộ phép tính.
- **Tác động:** Có thể gây pruning sai khi incumbent nằm sát bound. Phản ví dụ helper dưới đây xác nhận invariant sai; riêng dataset đó greedy vẫn tìm đúng nên không suy diễn nó luôn làm solver trả sai.
- **Bằng chứng:** Items [(4.4,1.2),(5.9,0.7),(4.3,1.9)], capacity=3.8: weight tổng math.fsum=3.8; value khả thi=14.600000000000001; compute_upper_bound trả 14.6.
- **Khắc phục đề xuất:** Sửa cùng A01/A02: dùng số học chính xác hoặc khoảng cận và rounding ra ngoài có chứng minh theo quy ước core. Chỉ cộng một ulp hay một epsilon tùy ý không đủ bảo đảm tổng thể.
- **Điều kiện nghiệm thu:** Property test: bound không thấp hơn bất cứ completion khả thi nào, gồm decimal boundary và dữ liệu nhiều thang độ lớn.
- **Dấu vết:** Phản ví dụ tái chạy khi lập báo cáo; astar_verification.json ghi 4.200 bound số nguyên không vi phạm.

### G01. Đóng cửa sổ khi solver chạy làm tiến trình abort

**Kết quả: FAIL · Severity: High · Ưu tiên: P0**

- **File/function/dòng:** [gui/main_window.py:379](../gui/main_window.py#L379) — `KnapsackMainWindow._start_worker` — `self.worker = SolverWorker(`; [gui/main_window.py:385](../gui/main_window.py#L385) — `KnapsackMainWindow._start_worker` — `parent=self`; [gui/main_window.py:137](../gui/main_window.py#L137) — `KnapsackMainWindow` — `class KnapsackMainWindow(QMainWindow):`.
- **Mô tả:** Worker có parent là cửa sổ; lớp không xử lý closeEvent để bảo vệ vòng đời thread khi cửa sổ hoặc ứng dụng bị hủy.
- **Vì sao là lỗi:** QThread không được hủy khi phần run vẫn đang chạy. Đóng cửa sổ cuối kết thúc event loop và có thể hủy worker đang tính.
- **Tác động:** Crash ứng dụng, mất kết quả đang chạy.
- **Bằng chứng:** Qt thật/offscreen: khởi động solver có trì hoãn có kiểm soát rồi đóng cửa sổ cuối. Tiến trình con exit 134, stderr: QThread: Destroyed while thread is still running. Kịch bản hủy QObject đang chạy cũng tái hiện cùng lỗi.
- **Khắc phục đề xuất:** Dùng signal kết quả riêng và signal QThread.finished cho cleanup; chặn đóng hoặc trì hoãn hủy cho tới thread kết thúc. Nếu hỗ trợ cancel, solver phải kiểm tra yêu cầu dừng hợp tác. Không terminate thread và không wait dài chặn luồng GUI; quit/requestInterruption một mình không ngắt vòng tính Python.
- **Điều kiện nghiệm thu:** Test đóng ứng dụng giữa A*, Firefly và compare trong subprocess: không abort, không treo, tài nguyên được giải phóng.
- **Dấu vết:** integration_verification.json

### G02. Race logic khi đổi dataset giữa lượt chạy

**Kết quả: FAIL · Severity: High · Ưu tiên: P0**

- **File/function/dòng:** [gui/main_window.py:326](../gui/main_window.py#L326) — `KnapsackMainWindow.set_problem` — `self.problem = problem`; [gui/main_window.py:394](../gui/main_window.py#L394) — `KnapsackMainWindow._set_running` — `self.run_btn.setEnabled(not running)`; [gui/main_window.py:529](../gui/main_window.py#L529) — `KnapsackMainWindow._render_results` — `self._format_result(self._astar_result, self.problem)`.
- **Mô tả:** Chỉ nút Chạy bị khóa. Load/generate thay self.problem trong khi worker giữ problem cũ; callback gắn kết quả cũ với problem mới.
- **Vì sao là lỗi:** Kết quả phải được đánh giá và hiển thị với đúng snapshot đầu vào của lượt chạy. Đây là race về trạng thái ứng dụng, không phải bằng chứng solver ghi đồng thời vào cùng một vùng nhớ.
- **Tác động:** Exception không được bắt trong callback, hoặc hiển thị vật phẩm/tổng theo sai dataset nếu cùng số vật phẩm.
- **Bằng chứng:** Đang chạy bài 4 vật phẩm, sinh bài 1 vật phẩm rồi nhận kết quả cũ: ValueError: Binary vector length (4) must match problem items (1). Các nút load/generate vẫn enabled.
- **Khắc phục đề xuất:** Khóa mọi thao tác thay input trong lúc chạy hoặc gắn job_id cùng snapshot bất biến vào kết quả; render theo job.problem và từ chối callback cũ. Guard mọi điểm vào, không chỉ nút GUI.
- **Điều kiện nghiệm thu:** Thay dataset trước/sau khi signal đến không gây lỗi hoặc gắn nhầm kết quả; thêm ca hai dataset cùng độ dài.
- **Dấu vết:** integration_verification.json

### G03. GUI âm thầm thay capacity hợp lệ của dataset

**Kết quả: FAIL · Severity: High · Ưu tiên: P0**

- **File/function/dòng:** [gui/main_window.py:191](../gui/main_window.py#L191) — `KnapsackMainWindow.init_ui` — `self.capacity_spin.setRange(0.01, 1e9)`; [gui/main_window.py:192](../gui/main_window.py#L192) — `KnapsackMainWindow.init_ui` — `self.capacity_spin.setDecimals(4)`; [gui/main_window.py:327](../gui/main_window.py#L327) — `KnapsackMainWindow.set_problem` — `self.capacity_spin.setValue(float(problem.capacity))`; [gui/main_window.py:438](../gui/main_window.py#L438) — `KnapsackMainWindow._problem_from_table` — `capacity=float(self.capacity_spin.value())`.
- **Mô tả:** Nạp dữ liệu qua widget làm clamp hoặc làm tròn capacity; nút Chạy dựng lại bài toán từ giá trị đã đổi.
- **Vì sao là lỗi:** Core nhận mọi capacity dương hữu hạn; UI phải bảo toàn dữ liệu hoặc báo không hỗ trợ, không lặng lẽ giải bài toán khác.
- **Tác động:** Nghiệm GUI có thể khác CLI/API dù cùng dataset đầu vào.
- **Bằng chứng:** 0.0001 chuyển thành 0.01; 1e12 thành 1e9; 0.123456789 thành 0.1235 khi đọc lại bằng _problem_from_table.
- **Khắc phục đề xuất:** Dùng input số giữ được độ chính xác/miền được hỗ trợ hoặc giữ giá trị gốc tới khi người dùng sửa. Nếu không hiển thị được chính xác, báo validation rõ trước khi giải.
- **Điều kiện nghiệm thu:** Round-trip qua GUI giữ nguyên capacity hoặc từ chối rõ ràng cho cả ba ca; nghiệm khớp API với cùng bài toán.
- **Dấu vết:** integration_verification.json

### C01. CSV bỏ mất vật phẩm có ID bắt đầu bằng #

**Kết quả: FAIL · Severity: High · Ưu tiên: P0**

- **File/function/dòng:** [core/dataset.py:243](../core/dataset.py#L243) — `load_dataset_csv` — `if first_cell.startswith("#"):`; [core/dataset.py:254](../core/dataset.py#L254) — `load_dataset_csv` — `continue`; [core/dataset.py:311](../core/dataset.py#L311) — `save_dataset_csv` — `writer.writerow([item.id, item.value, item.weight])`.
- **Mô tả:** Loader xem mọi row có ô đầu bắt đầu bằng # là comment, kể cả row dữ liệu hợp lệ mà saver vừa ghi.
- **Vì sao là lỗi:** Item chấp nhận ID này và saver không mã hóa để phân biệt comment. Vòng save/load không bảo toàn vật phẩm.
- **Tác động:** Mất dữ liệu im lặng nếu còn row khác; nếu chỉ có một row thì báo No items found.
- **Bằng chứng:** Ghi hai Item có ID #valid và normal; nạp lại chỉ còn normal. Ca một Item #valid_id báo ValueError.
- **Khắc phục đề xuất:** Quy định grammar comment không nhập nhằng với row dữ liệu, kết hợp escape nếu cần; duy trì round-trip ID. Không sửa bằng cách xóa vật phẩm hoặc đổi ID âm thầm.
- **Điều kiện nghiệm thu:** Save/load JSON và CSV giữ đủ vật phẩm với ID #, dấu phẩy, Unicode và khoảng trắng theo policy công bố.
- **Dấu vết:** integration_verification.json và phép tái hiện CSV hỗn hợp khi lập báo cáo

### B01. Benchmark gộp nhầm các bài toán trùng tên

**Kết quả: FAIL · Severity: High · Ưu tiên: P1**

- **File/function/dòng:** [experiments/benchmark.py:124](../experiments/benchmark.py#L124) — `_group_records` — `name = str(row["problem_name"])`; [experiments/benchmark.py:126](../experiments/benchmark.py#L126) — `_group_records` — `grouped.setdefault(name, {}).setdefault(algo, []).append(row)`; [experiments/benchmark.py:140](../experiments/benchmark.py#L140) — `summarize_benchmark` — `astar = astar_rows[0]`.
- **Mô tả:** Chỉ dùng tên làm khóa, rồi lấy dòng A* đầu tiên để so sánh với mọi lượt FA đã gộp.
- **Vì sao là lỗi:** Tên mặc định synthetic hoặc tên hiển thị không định danh duy nhất nội dung dataset.
- **Tác động:** Mean, std, số lượt và gap sai; hai bài toán có thể biến thành một dòng summary.
- **Bằng chứng:** sample_01 và sample_02 cùng đặt tên same_name: có 2 bài toán nhưng 1 summary, gap=-229.48717948717947%.
- **Khắc phục đề xuất:** Thêm problem_id hoặc fingerprint nội dung/capacity/thứ tự vật phẩm vào records; nhóm bằng ID và giữ name chỉ để hiển thị. Quy định rõ cách tổng hợp nhiều lượt A*.
- **Điều kiện nghiệm thu:** Hai dataset trùng tên vẫn có hai nhóm đúng; cùng dataset lặp lại được tổng hợp theo policy rõ ràng.
- **Dấu vết:** integration_verification.json; benchmark_verification.json

### B02. Benchmark tin tổng và feasibility chưa được kiểm chứng

**Kết quả: FAIL · Severity: High · Ưu tiên: P1**

- **File/function/dòng:** [experiments/benchmark.py:66](../experiments/benchmark.py#L66) — `run_benchmark` — `"total_value": astar_res.total_value`; [experiments/benchmark.py:103](../experiments/benchmark.py#L103) — `run_benchmark` — `"total_value": fa_res.total_value`; [experiments/benchmark.py:142](../experiments/benchmark.py#L142) — `summarize_benchmark` — `fa_values = [float(r["total_value"]) for r in fa_rows]`; [experiments/benchmark.py:149](../experiments/benchmark.py#L149) — `summarize_benchmark` — `if astar["status"] == "optimal" and astar_value > 0.0:`.
- **Mô tả:** Không đối chiếu vector với core, không lọc nghiệm không khả thi trước thống kê/gap. Chỉ status và value dương được dùng để nhận reference.
- **Vì sao là lỗi:** SolutionResult kiểm tra cấu trúc, không thể xác minh tổng/capacity. Một reference mang nhãn optimal nhưng không khả thi không được dùng làm chuẩn.
- **Tác động:** Nhận số liệu sai và tính gap như hợp lệ. Lỗi A* A01/A02 còn cho thấy nhãn optimal chưa đủ chứng nhận.
- **Bằng chứng:** Fixture hợp lệ về cấu trúc báo value=999 cho vector thực đạt 39 vẫn được benchmark ghi nhận. Fixture is_feasible=False, status=optimal vẫn có gap_available=True. Đây là kiểm thử lỗi tại ranh giới bằng fixture, không khẳng định 308 bản ghi đang lưu đều sai.
- **Khắc phục đề xuất:** Tạo validate_solution_result(problem,result), kiểm tra vector/chỉ số/tổng/feasibility trước ghi nhận. Chỉ thống kê các lượt hợp lệ; reference phải khả thi và có chứng nhận phù hợp. Sửa A* trước khi dựa vào status optimal.
- **Điều kiện nghiệm thu:** Fixture sai bị từ chối/ghi lỗi rõ; không đi vào mean/std/gap. Vector và cấu hình đủ để audit lại được lưu cùng records.
- **Dấu vết:** integration_verification.json; benchmark_verification.json

### A04. Nới search_capacity có thể gây overflow

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [algorithms/astar.py:100](../algorithms/astar.py#L100) — `solve_astar` — `search_capacity = capacity + n_items * math.ulp(capacity)`; [core/evaluation.py:159](../core/evaluation.py#L159) — `compute_upper_bound` — `if not valid_capacity:`.
- **Mô tả:** Capacity dương hữu hạn có thể thành inf sau khi cộng margin ulp.
- **Vì sao là lỗi:** Model chấp nhận đầu vào nhưng phép biến đổi nội bộ đẩy nó khỏi miền mà helper chấp nhận.
- **Tác động:** Solver không trả kết quả cho một số đầu vào hợp lệ, dù bài toán rất đơn giản.
- **Bằng chứng:** Một Item(1,1), capacity=sys.float_info.max: solve_astar báo ValueError: remaining_capacity must be a finite number.
- **Khắc phục đề xuất:** Tính margin có kiểm soát overflow và chứng minh nó bao phủ sai số feasibility. Nếu cần giới hạn miền số, kiểm tra sớm và công bố nhất quán trong model/API.
- **Điều kiện nghiệm thu:** Ca capacity hữu hạn lớn nhất có hành vi được định nghĩa, không lỗi từ biến đổi trung gian.
- **Dấu vết:** Tái hiện trong phiên A* audit; giới hạn đã ghi ở SUMMARY.md

### C02. Hợp đồng về tổng value tràn số không thống nhất

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [core/evaluation.py:22](../core/evaluation.py#L22) — `_sum_nonnegative` — `except OverflowError:`; [core/evaluation.py:23](../core/evaluation.py#L23) — `_sum_nonnegative` — `return math.inf`; [core/knapsack.py:164](../core/knapsack.py#L164) — `SolutionResult.__post_init__` — `_validate_number(self.total_value, "total_value")`; [algorithms/firefly.py:193](../algorithms/firefly.py#L193) — `solve_firefly` — `return SolutionResult(`.
- **Mô tả:** Từng value hữu hạn được model chấp nhận; evaluator cho phép tổng inf, nhưng result bắt tổng hữu hạn.
- **Vì sao là lỗi:** Thiếu policy xuyên suốt cho dữ liệu vượt miền biểu diễn của objective.
- **Tác động:** Cả A* và Firefly có thể tính xong rồi ném ValueError thay vì trả kết quả theo policy đã công bố.
- **Bằng chứng:** Hai Item(1e308,1), capacity=2; evaluator([1,1])=(inf,2,True). Cả hai solver báo total_value must be a non-negative finite number, got inf.
- **Khắc phục đề xuất:** Chọn policy: từ chối sớm tổng objective không biểu diễn được, hoặc dùng biểu diễn rộng/chính xác cùng thay đổi interface có kiểm soát. Không chỉ cho inf đi qua result mà vẫn gọi nó là số liệu benchmark hợp lệ.
- **Điều kiện nghiệm thu:** Model, evaluator, solver, result và export cùng một policy; test cả tràn weight lẫn tràn value.
- **Dấu vết:** firefly_verification.json; các phép kiểm tra core trong phiên

### F01. Tính bình phương distance trước gamma gây sai attractiveness

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [algorithms/firefly.py:161](../algorithms/firefly.py#L161) — `solve_firefly.update_positions` — `squared_distance = float(np.dot(delta, delta)) / item_count`; [algorithms/firefly.py:162](../algorithms/firefly.py#L162) — `solve_firefly.update_positions` — `attraction *= math.exp(-config.gamma * squared_distance)`.
- **Mô tả:** Với tọa độ cực lớn, dot overflow trước khi nhân gamma rất nhỏ, trong khi tích gamma*r² thực vẫn hữu hạn.
- **Vì sao là lỗi:** Không phải chỉ thiếu optimum của một heuristic: giá trị di chuyển không còn khớp công thức chính thuật toán đã khai báo.
- **Tác động:** Attractiveness thành 0 sai; có thể bỏ lỡ cải thiện mà bước di chuyển đã định nghĩa phải tạo ra. Phản ví dụ dùng miền config cực trị, không phải miền tọa độ mặc định.
- **Bằng chứng:** P=2,I=1,alpha=0,beta0=1,gamma=2e-310, miền [-1e155,1e155], hai vị trí [-1e154,5e154] và [5e154,-1e154]. Tính độ chính xác cao cho gamma*r²≈0.72 và beta≈0.48675225596; code tính beta=0. Với hai Item(1,1), Item(2,1), C=2, bước đúng tạo [1,1] value=3, code giữ best=2.
- **Khắc phục đề xuất:** Dùng norm/biểu thức có scale để tính tích gamma*r² ổn định, hoặc giới hạn miền config với validation rõ. Chứng minh biến đổi tương đương công thức rồi kiểm thử; không tự đổi luật di chuyển.
- **Điều kiện nghiệm thu:** Đối chiếu với Decimal/high-precision cho cấu hình cực trị và với công thức hiện tại cho miền mặc định; giữ feasibility và reproducibility.
- **Dấu vết:** firefly_verification.json

### I01. Validation kiểu và exception không đồng nhất

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [algorithms/astar.py:81](../algorithms/astar.py#L81) — `solve_astar` — `math.isfinite(time_limit_sec)`; [algorithms/astar.py:95](../algorithms/astar.py#L95) — `solve_astar` — `n_items = problem.num_items`; [algorithms/firefly.py:72](../algorithms/firefly.py#L72) — `FireflyConfig.__post_init__` — `isinstance(self.max_iterations, int)`; [algorithms/firefly.py:95](../algorithms/firefly.py#L95) — `FireflyConfig.__post_init__` — `isinstance(self.seed, int)`; [experiments/benchmark.py:45](../experiments/benchmark.py#L45) — `run_benchmark` — `if fa_runs < 1:`.
- **Mô tả:** Bool bị nhận như int ở một số tham số; None/config/chuỗi sai kiểu có thể thoát dưới AttributeError hoặc TypeError thay vì validation error.
- **Vì sao là lỗi:** Caller không có một hợp đồng lỗi ổn định. CLI chỉ bắt ValueError/OSError; tham số chương trình sai có thể vượt qua kiểm tra hoặc gây lỗi ngoài đường xử lý dự kiến.
- **Tác động:** Cấu hình không như ý hoặc dừng API/benchmark khó chẩn đoán.
- **Bằng chứng:** A* chấp nhận time_limit_sec=True; Firefly nhận max_iterations=True, seed=True. solve_astar(None)/solve_firefly(None) gây AttributeError; config={} gây AttributeError. fa_runs=True chạy 1 lượt, fa_runs=1.5 gây TypeError.
- **Khắc phục đề xuất:** Dùng validator dùng chung cho finite number/int loại bool; validate problem/config tại ranh giới API; chuẩn hóa lỗi thành ValueError có tên trường mà vẫn giữ nguyên nhân.
- **Điều kiện nghiệm thu:** Ma trận bool/None/str/float/int/NaN/Inf được kiểm tra nhất quán; vẫn chấp nhận mọi giá trị đúng kiểu đã công bố.
- **Dấu vết:** firefly_verification.json; benchmark_verification.json; integration_verification.json

### G04. Public API cho phép khởi động worker chồng nhau

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [gui/main_window.py:335](../gui/main_window.py#L335) — `KnapsackMainWindow.run_solver` — `self._start_worker(algorithm)`; [gui/main_window.py:379](../gui/main_window.py#L379) — `KnapsackMainWindow._start_worker` — `self.worker = SolverWorker(`.
- **Mô tả:** Không kiểm tra worker.isRunning trước khi thay tham chiếu và tạo worker mới.
- **Vì sao là lỗi:** Khóa nút Chạy không bảo vệ các caller chương trình hoặc callback đã xếp hàng.
- **Tác động:** Hai kết quả có thể ghi đè nhau theo thời điểm hoàn tất; khó quản lý đóng/cancel.
- **Bằng chứng:** Gọi run_solver hai lần khi solver thứ nhất đang chờ: có hai QThread khác nhau cùng chạy và hai child worker.
- **Khắc phục đề xuất:** Guard tại _start_worker, quản lý một active job hoặc thiết kế hàng đợi/job ID rõ ràng.
- **Điều kiện nghiệm thu:** Gọi liên tiếp qua API chỉ tạo một job hoặc xếp hàng có định danh; callback cũ không thay kết quả job mới.
- **Dấu vết:** integration_verification.json

### G05. Worker hoàn tất tích lũy theo số lượt chạy

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [gui/main_window.py:385](../gui/main_window.py#L385) — `KnapsackMainWindow._start_worker` — `parent=self`; [gui/main_window.py:387](../gui/main_window.py#L387) — `KnapsackMainWindow._start_worker` — `self.worker.finished.connect(self.on_solver_finished)`; [gui/main_window.py:337](../gui/main_window.py#L337) — `KnapsackMainWindow.on_solver_finished` — `def on_solver_finished(self, result: SolutionResult) -> None:`.
- **Mô tả:** Không có cleanup khi native thread kết thúc. Parent giữ QObject cùng problem/config của mỗi lượt cho tới khi cửa sổ bị hủy.
- **Vì sao là lỗi:** Đổi self.worker không xóa các child cũ còn được parent sở hữu.
- **Tác động:** Bộ nhớ tăng theo lượt dùng, đặc biệt với dataset lớn. Đây là retention trong vòng đời cửa sổ, không phải bằng chứng bộ nhớ không bao giờ được giải phóng sau khi đóng.
- **Bằng chứng:** 5 lượt A* liên tiếp đã hoàn tất nhưng findChildren(SolverWorker) vẫn trả 5.
- **Khắc phục đề xuất:** Tách result_ready khỏi QThread.finished, nối cleanup/deleteLater sau khi thread dừng và giải phóng tham chiếu job an toàn.
- **Điều kiện nghiệm thu:** Sau nhiều lượt, số QObject worker còn sống trở về mức ổn định; kết quả đang hiển thị vẫn tồn tại độc lập.
- **Dấu vết:** integration_verification.json

### G06. GUI gọi chênh lệch với nghiệm chưa chứng minh là optimality gap

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [gui/main_window.py:532](../gui/main_window.py#L532) — `KnapsackMainWindow._render_results` — `if self._astar_result.total_value > 0:`; [gui/main_window.py:539](../gui/main_window.py#L539) — `KnapsackMainWindow._render_results` — `optimality_gap % (so với A*)`.
- **Mô tả:** Chỉ kiểm tra A* value dương, không kiểm tra status optimal khi hiển thị nhãn gap.
- **Vì sao là lỗi:** Nghiệm best-so-far sau timeout/node limit không phải reference tối ưu đã chứng minh.
- **Tác động:** Người dùng có thể hiểu nhầm chênh lệch là độ lệch tối ưu; GUI khác điều kiện benchmark.
- **Bằng chứng:** Đường code tính gap cho mọi kết quả A* dương. Trên bài sample, giới hạn 1 node trả 38 và max_expanded, trong khi nghiệm 39 có thể được FA tìm thấy; nhãn optimality_gap vẫn được tạo.
- **Khắc phục đề xuất:** Dùng chung hàm tính gap đã kiểm chứng với benchmark; nếu thiếu reference, hiển thị unavailable hoặc ghi rõ chênh lệch so với best-so-far.
- **Điều kiện nghiệm thu:** Test GUI có reference optimal, time_limit, max_expanded và optimum 0; nhãn luôn đúng nghĩa.
- **Dấu vết:** integration_verification.json; astar_verification.json cho mẫu giới hạn nút

### T01. Test timeout Firefly phụ thuộc hành vi repair cũ

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P1**

- **File/function/dòng:** [tests/test_firefly.py:231](../tests/test_firefly.py#L231) — `TestFireflyInterface.test_time_limit_stops_repeated_repair` — `side_effect=[0.0, 0.0, 0.0, 1.0, 1.0]`; [tests/test_firefly.py:235](../tests/test_firefly.py#L235) — `TestFireflyInterface.test_time_limit_stops_repeated_repair` — `self.assertEqual(result.binary_vector, [0, 0, 0])`.
- **Mô tả:** Expected yêu cầu nghiệm rỗng dù repair hiện đã trả nghiệm hợp lệ trước deadline giả lập.
- **Vì sao là lỗi:** Solver phải giữ best-so-far khả thi đã đánh giá; việc bỏ nghiệm này để thỏa test sẽ làm sai hợp đồng solver.
- **Tác động:** Bộ test đỏ và ca test không còn kiểm tra đúng tình huống repeated repair như tên gọi.
- **Bằng chứng:** Trace clock: start=0; init=0; kiểm tra trước repair=0; repair [1,1,1] -> [0,1,0], value=1 khả thi; lần clock tiếp theo=1 vượt limit .5. Solver trả đúng time_limit, best=[0,1,0].
- **Khắc phục đề xuất:** Thiết kế lại fixture/đồng hồ theo sự kiện để thật sự hết giờ trước repair, và tách test giữ nghiệm repair thành công. Nếu kiểm tra vòng phòng vệ khi repair không tiến triển, ghi rõ dùng stub bất thường. Không chỉ đổi assertion hoặc sửa thuật toán để làm test pass.
- **Điều kiện nghiệm thu:** Hai tình huống timeout và bảo toàn incumbent được kiểm tra độc lập, không dựa số lần gọi clock ngầm; toàn bộ suite xanh sau sửa đúng nghĩa.
- **Dấu vết:** pytest.log; firefly_verification.json

### B03. Biểu đồ biến gap không khả dụng thành 0%

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P2**

- **File/function/dòng:** [experiments/benchmark.py:195](../experiments/benchmark.py#L195) — `_save_plots` — `gaps.append(statistics.fmean(usable) if usable else 0.0)`.
- **Mô tả:** Nếu tất cả reference của một n đều không khả dụng, đường gap vẫn có điểm 0.
- **Vì sao là lỗi:** Thiếu dữ liệu không có nghĩa là FA đạt optimum.
- **Tác động:** Biểu đồ có thể thể hiện chất lượng hoàn hảo ở nhóm chưa chứng minh được optimum. Bốn PNG snapshot hiện tại chưa gặp nhánh này vì mỗi n có ít nhất 3 reference.
- **Bằng chứng:** Đưa summary có gap_available=False vào _save_plots và ghi lại series: y=[0.0].
- **Khắc phục đề xuất:** Dùng giá trị thiếu hoặc bỏ điểm, kèm số reference hợp lệ/chú thích; giữ sentinel của dữ liệu tách khỏi giá trị vẽ.
- **Điều kiện nghiệm thu:** Nhóm không có reference không tạo điểm gap 0; các điểm có reference vẫn khớp summary.
- **Dấu vết:** benchmark_verification.json

### B04. Export rỗng để lại summary CSV và PNG cũ

**Kết quả: FAIL · Severity: Medium · Ưu tiên: P2**

- **File/function/dòng:** [experiments/benchmark.py:287](../experiments/benchmark.py#L287) — `export_benchmark_results` — `if summaries:`; [experiments/benchmark.py:181](../experiments/benchmark.py#L181) — `_save_plots` — `if not summaries:`; [experiments/benchmark.py:299](../experiments/benchmark.py#L299) — `export_benchmark_results` — `"summary_csv_path": str(summary_csv)`.
- **Mô tả:** Chỉ ghi summary CSV khi có summary, và không dọn PNG nếu không có dữ liệu để vẽ.
- **Vì sao là lỗi:** Bộ file export phải đại diện cùng một lượt; code trả đường dẫn có thể cũ hoặc chưa tồn tại.
- **Tác động:** CSV/PNG trái với JSON rỗng; người đọc có thể dùng nhầm kết quả lượt trước.
- **Bằng chứng:** Export một bộ hợp lệ rồi export [] cùng thư mục: records/summary JSON đều [], nhưng summary CSV còn 2 dòng và 4 PNG cũ còn nguyên.
- **Khắc phục đề xuất:** Ghi file rỗng/header đúng schema và xóa riêng các output đã quản lý khi không áp dụng, hoặc dùng thư mục mỗi lượt và manifest/ghi atomic.
- **Điều kiện nghiệm thu:** Export rỗng vào thư mục mới/cũ đều có bundle nhất quán; không xóa file ngoài phạm vi output của benchmark.
- **Dấu vết:** benchmark_verification.json

### G07. Nút Thêm dòng nhận bool làm ID vật phẩm

**Kết quả: FAIL · Severity: Low · Ưu tiên: P2**

- **File/function/dòng:** [gui/main_window.py:184](../gui/main_window.py#L184) — `KnapsackMainWindow.init_ui` — `add_btn.clicked.connect(self._add_item_row)`; [gui/main_window.py:410](../gui/main_window.py#L410) — `KnapsackMainWindow._add_item_row` — `def _add_item_row(self, item_id: str = "", value: float = 1.0, weight: float = 1.0)`; [gui/main_window.py:413](../gui/main_window.py#L413) — `KnapsackMainWindow._add_item_row` — `QTableWidgetItem(str(item_id))`.
- **Mô tả:** Signal clicked(bool) được truyền vào đối số item_id.
- **Vì sao là lỗi:** Giá trị của signal điều khiển không phải dữ liệu ID người dùng nhập hoặc ID rỗng để core tự gán.
- **Tác động:** Dòng mới mang ID chuỗi False; nhiều lần bấm tạo ID trùng, gây nhầm khi hiển thị.
- **Bằng chứng:** Qt thật: bấm QPushButton Thêm dòng, ô ID của row mới bằng "False".
- **Khắc phục đề xuất:** Nối qua slot/lambda bỏ đối số checked rồi gọi _add_item_row() với mặc định.
- **Điều kiện nghiệm thu:** Bấm nút tạo ID rỗng hoặc ID tự sinh đúng quy ước; thêm nhiều row không lấy bool làm dữ liệu.
- **Dấu vết:** integration_verification.json

## 11. Improvement Recommendations

### 11.1. Danh sách sửa theo thứ tự ưu tiên

A01/A02/A03 là một nhóm sửa tính đúng đắn số học, phải kiểm chứng cùng nhau.
G01/G02/G03 là các điều kiện trước demo GUI tự do. T01 có thể sửa song song
với source nhưng phải bảo toàn mục tiêu kiểm thử, không chỉ thay expected.

| Thứ tự | ID | Severity | Nhóm | Việc cần chốt |
| ---: | :--- | :--- | :--- | :--- |
| 1 | A01 | Critical | P0 | A* cắt mất nhánh tốt hơn và báo optimal sai |
| 2 | A02 | Critical | P0 | Density overflow/underflow làm fractional bound không còn là cận trên |
| 3 | A03 | High | P0 | Hàm upper bound có thể thấp hơn một completion khả thi |
| 4 | G01 | High | P0 | Đóng cửa sổ khi solver chạy làm tiến trình abort |
| 5 | G02 | High | P0 | Race logic khi đổi dataset giữa lượt chạy |
| 6 | G03 | High | P0 | GUI âm thầm thay capacity hợp lệ của dataset |
| 7 | C01 | High | P0 | CSV bỏ mất vật phẩm có ID bắt đầu bằng # |
| 8 | B01 | High | P1 | Benchmark gộp nhầm các bài toán trùng tên |
| 9 | B02 | High | P1 | Benchmark tin tổng và feasibility chưa được kiểm chứng |
| 10 | A04 | Medium | P1 | Nới search_capacity có thể gây overflow |
| 11 | C02 | Medium | P1 | Hợp đồng về tổng value tràn số không thống nhất |
| 12 | F01 | Medium | P1 | Tính bình phương distance trước gamma gây sai attractiveness |
| 13 | I01 | Medium | P1 | Validation kiểu và exception không đồng nhất |
| 14 | G04 | Medium | P1 | Public API cho phép khởi động worker chồng nhau |
| 15 | G05 | Medium | P1 | Worker hoàn tất tích lũy theo số lượt chạy |
| 16 | G06 | Medium | P1 | GUI gọi chênh lệch với nghiệm chưa chứng minh là optimality gap |
| 17 | T01 | Medium | P1 | Test timeout Firefly phụ thuộc hành vi repair cũ |
| 18 | B03 | Medium | P2 | Biểu đồ biến gap không khả dụng thành 0% |
| 19 | B04 | Medium | P2 | Export rỗng để lại summary CSV và PNG cũ |
| 20 | G07 | Low | P2 | Nút Thêm dòng nhận bool làm ID vật phẩm |

### 11.2. Kế hoạch khắc phục theo module

| Giai đoạn/module | Finding và công việc | Bằng chứng nghiệm thu |
| :--- | :--- | :--- |
| 0. Tests/fixtures – TV1/TV2/TV3/TV4 | Đưa các phản ví dụ vào test trước khi sửa; fixture ghi đúng mục tiêu; dùng fake clock theo sự kiện. Tái hiện crash trong subprocess để không giết pytest | Test hồi quy đỏ đúng nguyên nhân, seed/input lỗi được lưu |
| 1. Core numeric – TV1 cùng TV2 | A02/A03/C02/I01: chốt quy ước số học và overflow; helper tổng/so sánh tỷ lệ/cận; policy lỗi chung. C01: grammar CSV không mất row | Bound property, density rational oracle, aggregate overflow và round-trip đạt |
| 2. A* – TV2 | A01/A04: state totals/incumbent/bound cùng quy ước core; bỏ gate thiếu chính xác; guard margin overflow; chỉ chứng nhận khi cận an toàn | Brute-force integer/decimal/mixed/cực trị khớp; node/time limit giữ incumbent |
| 3. GUI – TV4 | G01–G07: job snapshot/ID, guard chạy chồng, khóa input hoặc bỏ callback cũ; xử lý close/cancel hợp tác, cleanup; capacity lossless; signal/nhãn đúng | Cả ba mode, thay input, đóng app, lỗi solver, repeated runs đều không crash/gắn sai kết quả |
| 4. Firefly – TV3 | F01/I01/C02: cách tính distance ổn định, validation và overflow theo core; giữ nguyên công thức sau chứng minh tương đương | So với high-precision reference; mọi candidate accepted/final khả thi; seed/history/best không đổi ngoài lỗi đã sửa |
| 5. Experiments – TV4 | B01–B04: problem ID, validate result, tách valid/error, gap unavailable/zero policy; export atomic/nhất quán; lưu metadata/cấu hình/vector | Recompute thống kê độc lập; CSV/JSON/PNG cùng run, không gộp tên hoặc nhận tổng sai |
| 6. Tests/CI/docs – cả nhóm | T01; thêm GUI lifecycle và numeric regression vào CI; cập nhật docstrings và bốn docs; benchmark lại vào snapshot mới | Suite xanh có ý nghĩa, không giảm assertion; report/cấu hình/commit gắn đúng artifact |

Với A*: dùng coefficient nguyên khi schema thật sự định nghĩa độ chính xác
thập phân cố định, hoặc số học chính xác/khoảng cận cho float tổng quát.
Nếu chọn rational theo giá trị float, phải chứng minh bound bao phủ cả quy
tắc core làm tròn tổng weight/value, không tự chuyển sang một bài toán số học
khác. Không coi `math.nextafter` một lần hay epsilon tương đối là bằng chứng
đủ cho mọi phép tính cộng dồn. Mọi thay đổi miền dữ liệu/interface phải được
công bố và test cùng core, solver, GUI, benchmark.

### 11.3. Rủi ro và quyết định thiết kế, chưa coi là bug mới

| Mục | Status / Severity | File/function/dòng | Tác động và đề xuất |
| :--- | :--- | :--- | :--- |
| FA đồng hạng không di chuyển | WARNING / Medium | algorithms/firefly.py, update_positions, dòng 155 | Fixture hai item cùng value, C=2: best=1, optimum=2, history phẳng 5 vòng. Phù hợp biến thể hiện tại; thêm metric stagnation, chỉ thử restart/jitter ở biến thể có thiết kế/đánh giá riêng |
| Timeout hợp tác | WARNING / Medium | algorithms/astar.py solve_astar:209; algorithms/firefly.py update_positions:153, evaluate_position:138 | Một phép sort/repair/evaluate không bị ngắt tức thì; công bố rõ latency và thêm checkpoint/cancel hợp tác khi cần |
| Compare mất kết quả thành công một phần | WARNING / Medium | gui/main_window.py SolverWorker.run:81,87,91 | Nếu FA lỗi sau A*, GUI chỉ nhận error. Quyết định rõ compare atomic hay hỗ trợ partial success; nếu hỗ trợ, trả trạng thái riêng từng solver |
| Model mutable/ID không duy nhất | WARNING / Low | core/knapsack.py KnapsackProblem.__post_init__:102; Item.__post_init__:59 | Không trái contract hiện tại; cân nhắc immutable job snapshot và ID riêng khi persistence/grouping, không dùng display ID thay khóa ổn định |
| Result chỉ validate cấu trúc | WARNING / Medium | core/knapsack.py SolutionResult.__post_init__:159 | Thiết kế class không giữ problem là hợp lệ; bổ sung validator dùng lại ở consumer thay vì giả định constructor xác minh objective |
| Eager dependency | WARNING / Low | algorithms/__init__.py:9,10; experiments/__init__.py:3 | Import A* nạp NumPy, import experiments nạp pyplot; cân nhắc lazy export/import plotting cục bộ, giữ public API |
| Benchmark provenance/công bằng | WARNING / Medium | experiments/benchmark.py run_benchmark:35, _config_for_size:359, run_full_experiment:367 | Lưu metadata, lặp A*, nhiều seed dataset, tách scenario, công bố budget và std; không suy ưu thế tổng quát từ trung bình bốn bài |
| Test thiếu lifecycle/numeric extremes | WARNING / High | tests/test_integration.py:41,51,84; tests/test_astar.py:78 | Test hiện tại không phát hiện các blocker; đưa case xác nhận vào suite/CI trước khi sửa source |
| Source comment chưa đồng bộ | WARNING / Low | algorithms/astar.py:20,137; core/knapsack.py:51 | Tránh người đọc hiểu admissibility/ID uniqueness như bảo đảm hiện có; sửa comment cùng implementation |

### 11.4. Bộ kiểm thử cần bổ sung

- **Unit:** tỷ lệ không overflow, bound >= mọi completion, cập nhật incumbent
  khi số hạng nhỏ cộng vào số lớn, capacity boundary, overflow policy,
  validator kiểu, serialization ID; movement FA đối chiếu high precision.
- **Integration:** JSON/CSV -> cùng problem -> cả solver -> evaluator ->
  GUI và benchmark; forwarding, callback thread, lỗi solver, partial success,
  thay input, đóng cửa sổ, worker cleanup, grouping/exports.
- **Edge:** dataset rỗng, value 0, weight/capacity 0 hoặc âm, NaN/Inf,
  toàn quá nặng/toàn vừa, duplicate metadata, khoảng cách/capacity cực trị,
  ID #/Unicode/quoted CSV và export rỗng.
- **Randomized:** seed cố định, lưu input khi fail; phân tầng integer,
  decimal, binary fractions, mixed magnitude. Không chỉ sinh số nhỏ nguyên.
- **A* oracle:** n≤12, vét cạn bằng phép tổng độc lập; xác minh optimal chỉ
  khi trạng thái chứng nhận đúng, dừng sớm phải khả thi và không vượt oracle.
- **FA properties:** kiểm tra mọi candidate accepted/sau repair và final,
  indices/bit/totals, capacity, best không giảm, history đếm vòng đúng;
  reproducibility loại thời gian đo và kiểm soát deadline. Không ép heuristic
  đạt optimum trên mọi seed.
- **Benchmark:** fixture invalid result, duplicate names, zero/missing
  reference, population so với sample std có chủ đích; kiểm tra series trước
  khi vẽ, CSV/JSON round-trip và stale file.

Không nới tolerance để che false optimal, không skip regression để làm xanh.
Chưa thay công thức thuật toán chỉ vì chất lượng heuristic thấp; phân biệt
lỗi phép tính với thay đổi thiết kế tìm kiếm.

## 12. Final Project Readiness Assessment

| Mục tiêu | Quyết định hiện tại | Điều kiện tiếp theo |
| :--- | :--- | :--- |
| Học tập/demo CLI trên mẫu đã xác minh | WARNING – có thể demo có kiểm soát | Công bố giới hạn, không hứa mọi float được chứng nhận chính xác |
| Exact solver tổng quát | FAIL – chưa sẵn sàng | Đóng A01/A02/A03/A04 và xác minh oracle/property |
| GUI để người dùng chạy tự do | FAIL – chưa sẵn sàng | Đóng G01/G02/G03/G04, lifecycle regression và cleanup |
| Firefly trong miền thông thường đã thử | PASS trong phạm vi thử / WARNING khi mở rộng config | Giữ feasibility/seed/history; đóng F01/C02/I01 trước khi bảo đảm toàn miền |
| Dùng bảng/PNG snapshot để mô tả phép đo đã lưu | PASS về nhất quán | Giữ metadata/source note, không đổi thành số đo máy hiện tại |
| Kết luận khoa học phổ quát hoặc chứng nhận gap | FAIL / WARNING | Sửa exact reference và B01/B02; protocol nhiều dataset/budget rõ, metadata và thống kê |
| Bàn giao cuối cùng | FAIL ở thời điểm audit | Đóng blocker, suite có ý nghĩa xanh, re-audit và benchmark lại |

Gate nghiệm thu đề xuất:

1. A01–A03, G01–G03 và C01 không còn tái hiện; cận an toàn theo policy số học.
2. Các regression xác nhận được đưa vào suite, toàn pytest đạt mà không đổi
   kỳ vọng chỉ để pass; CI chạy numeric và Qt lifecycle được cô lập an toàn.
3. Không đổi bài toán khi qua GUI/serialization, không nhận tổng/feasibility sai
   vào benchmark; grouping/export có định danh và kết quả nhất quán.
4. Chạy lại benchmark bằng source đã sửa, lưu input/seed/config/commit/môi
   trường; chỉ cập nhật README từ artifact mới đã kiểm tra.
5. Những cấu hình/OS chưa thử vẫn ghi NOT TESTED; có quyết định chấp nhận
   rủi ro rõ nếu phạm vi bàn giao hẹp hơn miền API hiện được chấp nhận.

### Chứng cứ kèm theo

Các JSON là bản tổng hợp phép thử của phiên audit, không phải lời khẳng định
chúng đã là test hồi quy trong repository. Log pytest ghi bộ test hiện có.
Đường dẫn máy cục bộ trong log đã thay bằng placeholder để đọc được ở nơi khác.

| File | Nội dung |
| :--- | :--- |
| [manifest.json](audit_evidence/2026-12-13/manifest.json) | Commit, môi trường, SHA-256 source/docs/evidence |
| [pytest.log](audit_evidence/2026-12-13/pytest.log) | Lệnh pytest -v, danh sách case và traceback test lỗi |
| [astar_verification.json](audit_evidence/2026-12-13/astar_verification.json) | Campaign A, heap/state invariant và ba phản ví dụ |
| [firefly_verification.json](audit_evidence/2026-12-13/firefly_verification.json) | 300 ca seed/best/history, repair và movement overflow |
| [additional_checks.json](audit_evidence/2026-12-13/additional_checks.json) | Campaign B A* và 14.178 candidate FA/200 result |
| [integration_verification.json](audit_evidence/2026-12-13/integration_verification.json) | Qt modes, thread affinity, crash/race/capacity và benchmark boundary |
| [benchmark_verification.json](audit_evidence/2026-12-13/benchmark_verification.json) | CSV/JSON/README/PNG, hashes và tái chạy full suite |
| [findings.json](audit_evidence/2026-12-13/findings.json) | Danh mục lỗi có cấu trúc để theo dõi khắc phục |

Không có finding nào được đánh dấu đã sửa chỉ vì tài liệu đã bổ sung giới hạn.
Readiness cần được đánh giá lại trên commit sửa source cùng bằng chứng mới.
