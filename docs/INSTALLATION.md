# Hướng dẫn cài đặt và sử dụng

## Yêu cầu

- Windows 10/11 x64.
- Git để tải source.
- Kết nối Internet trong lần cài đặt đầu tiên.
- Script sẽ tự tải Python 3.12 và các dependency qua `uv`.

## Cách 1 – Thành viên phát triển dùng source

1. Cài Git từ trang chính thức của Git.
2. Clone repository.
3. Mở Command Prompt trong thư mục dự án.
4. Chạy:

```bat
setup.bat
```

Script cài `uv` nếu cần, tải Python 3.12, tạo `.venv`, đồng bộ `uv.lock` và
kiểm tra import NumPy, PySide6, Matplotlib cùng hai solver.

5. Chạy ứng dụng:

```bat
run.bat
```

Không truyền đối số sẽ mở GUI. Để chạy A* CLI:

```bat
run.bat --cli --dataset assets/datasets/sample_01.json
```

Hoặc sinh dữ liệu:

```bat
run.bat --n-items 20 --seed 42
```

## Kiểm thử

Mở lại Command Prompt sau khi cài uv để nạp PATH mới. Nếu lệnh uv vẫn chưa
được nhận diện và trình cài đặt dùng vị trí mặc định, chạy
`set "PATH=%USERPROFILE%\.local\bin;%PATH%"` trong cửa sổ đó.

```bat
uv run --locked --all-extras --all-groups python -m pytest tests -q
```

## Cách 2 – Người dùng thông thường

Tải file ZIP từ GitHub Actions artifact hoặc GitHub Release do chủ repository
đính kèm. Giải nén toàn bộ ZIP vào một thư mục rồi mở `KnapsackSolver.exe`
ngay trong thư mục đó. Giữ thư mục `_internal` cạnh file EXE.

Bản ZIP onedir đã chứa Python runtime và dependency cần thiết. Người dùng không
cần cài Python, NumPy, Matplotlib hoặc PySide6 riêng.

Windows SmartScreen có thể cảnh báo vì file chưa được ký số. Chỉ chọn cho phép
chạy khi ZIP được tải từ nguồn phát hành đáng tin cậy.

Dataset mẫu nằm trong `_internal/assets/datasets/` của bản giải nén và trong
`assets/datasets/` của mã nguồn. Các file xuất benchmark được ghi ở
đường dẫn do chương trình hoặc benchmark API trả về. Khi báo lỗi, gửi ảnh lỗi,
phiên bản Windows, lệnh đã dùng và dataset liên quan.

## Cách 3 – Chạy từ source trên macOS / Linux

File `.bat` và bản đóng gói `.exe` chỉ hỗ trợ Windows. Trên macOS (MacBook) hoặc
Linux, dùng Terminal tại thư mục gốc của project:

```bash
# Cài uv nếu chưa có: curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
uv sync --locked --all-extras --all-groups
uv run --locked --all-extras --all-groups python main.py
```

Hoặc dùng `python3` (yêu cầu Python 3.12) với `venv` và `pip`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install ".[full]"
python main.py
```

Chạy A* CLI trên macOS / Linux:

```bash
python main.py --cli --dataset assets/datasets/sample_01.json
```

## Giới hạn

- Build chưa được xác nhận trên máy Windows sạch trong phiên làm việc hiện tại.
- GUI cần môi trường hiển thị Windows.
- Firefly là heuristic và không chứng minh tối ưu.
