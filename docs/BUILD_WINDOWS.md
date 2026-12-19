# Build Windows bằng PyInstaller

## Build local

Sau khi chạy `setup.bat`, thực hiện:

```bat
build.bat
```

Script dùng `uv.lock`, gọi PyInstaller theo
[`KnapsackSolver.spec`](../KnapsackSolver.spec), tạo bản onedir và đóng gói:

```text
dist/KnapsackSolver/KnapsackSolver.exe
dist/KnapsackSolver-windows-x64.zip
```

ZIP chứa `KnapsackSolver.exe` và thư mục `_internal` ở cấp gốc. Dữ liệu mẫu
nằm trong `_internal/assets/datasets/`.

## Kiểm tra sau build

Trên máy build, chạy:

```bat
dist\KnapsackSolver\KnapsackSolver.exe --cli --dataset assets\datasets\sample_01.json
```

Sau đó mở `KnapsackSolver.exe` không có đối số để kiểm tra GUI. Nếu chạy từ
Command Prompt, console vẫn được giữ để xem log và lỗi.

Checklist thao tác trên desktop, thử ZIP trên máy sạch và xác nhận CI nằm
trong [QA Windows](QA_WINDOWS.md).

## GitHub Actions

Workflow `.github/workflows/build-windows.yml` chạy trên `windows-latest`, đồng
bộ môi trường bằng `uv.lock` với extra `full`, chạy test, gọi `build.bat` và upload ZIP làm
artifact. Chủ repository có thể tải artifact trong tab **Actions**, chọn run
thành công và phần **Artifacts**, sau đó đính kèm ZIP thủ công vào GitHub
Release.

Workflow không tự tạo release và không tự push thay đổi.

## Kết quả xác minh hiện tại

- `build.bat`: **PASS** trên Windows 11 x64 với Python 3.12.16 do uv quản lý.
- PyInstaller: **PASS**, PyInstaller 6.22.3.
- CLI frozen executable trên `sample_01`: **PASS**, status `optimal`, value
  `39.0`, weight `20.0`.
- Frozen GUI startup ở chế độ offscreen: **PASS**, process giữ hoạt động trong
  5 giây và không thoát tức thời.
- Máy Windows sạch chưa có Python: **NOT VERIFIED**.
