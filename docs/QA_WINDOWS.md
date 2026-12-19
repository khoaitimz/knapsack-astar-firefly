# Checklist nghiệm thu Windows

Ghi phiên bản Windows, kiến trúc, tên và SHA-256 của ZIP, ngày kiểm tra và ảnh
hoặc thông báo của từng lỗi. Đánh dấu từng ca **PASS**, **FAIL** hoặc **NOT VERIFIED**.
Các hàng dưới đây mô tả kết quả mong đợi để đối chiếu khi chạy.

## Kiểm thử GUI trên desktop

Dùng Windows x64 với desktop tương tác. Giải nén ZIP vào thư mục có quyền ghi.
Mở `KnapsackSolver.exe` trong thư mục giải nén và giữ `_internal` bên cạnh.
Có thể dùng `run.bat` để lặp lại các ca trên mã nguồn đã chạy `setup.bat`.

| Ca kiểm thử | Thao tác và kết quả mong đợi |
|---|---|
| Khởi động | Mở ứng dụng. Cửa sổ hiện bảng vật phẩm, ô sức chứa, lựa chọn thuật toán và vùng kết quả. **Chạy** bật, **Hủy** tắt. |
| Nạp dữ liệu | Dùng **Tải JSON** và **Tải CSV** để nạp lần lượt `sample_01.json` và `sample_01.csv` từ `_internal/assets/datasets/`. Mỗi lần nạp có 4 vật phẩm và sức chứa 20. Hủy hộp chọn tệp và kiểm tra bảng giữ dữ liệu trước đó. |
| Dữ liệu sai | Sửa trọng lượng một vật phẩm thành 0 rồi bấm **Chạy**. Phải có cảnh báo và tác vụ chưa bắt đầu. Nhập sức chứa 0 và rời ô nhập. Phải có cảnh báo và giá trị hợp lệ trước đó được khôi phục. Nạp lại mẫu. |
| A* | Chọn **A* Search** và chạy mẫu. Kết quả phải là `optimal`, tổng giá trị 39, trọng lượng 20. Bảng nghiệm có `item_a` và `item_d`. |
| Firefly | Chọn **Firefly Algorithm** và chạy cùng mẫu. Kiểm tra các vật phẩm trong bảng khớp vector lựa chọn, tổng trọng lượng không quá 20 và tổng giá trị khớp các vật phẩm đó. Chất lượng nghiệm có thể khác A*. |
| Compare và biểu đồ | Chọn **So sánh cả hai** rồi chạy. Kiểm tra hai kết quả, thời gian từng solver, chênh lệch so với A* và đường giá trị tốt nhất của Firefly theo vòng lặp. Đường tham chiếu A* của mẫu nằm ở 39. |
| Hủy và chạy lại | Lặp lại với A*, Firefly và Compare. Dùng bài đủ lâu để thao tác. Khi chạy, **Hủy** bật và **Chạy** tắt. Bấm **Hủy**, kiểm tra cửa sổ vẫn phản hồi, nút Hủy tắt và nút Chạy chỉ bật lại khi thấy **Đã hủy.** Sau đó chạy lại mẫu. Thử Compare ở cả giai đoạn A* và Firefly nếu đủ thời gian quan sát. |
| Đóng ứng dụng | Đóng bằng nút X khi rảnh, rồi lặp lại khi solver đang chạy. Kiểm tra cửa sổ và tiến trình `KnapsackSolver.exe` thoát mà không có traceback hoặc tiến trình tồn dư trong Task Manager. |

Để kiểm thử hủy, có thể sinh 120–200 vật phẩm, dùng Firefly với quần thể 50
và 1.000 vòng. Với A*, có thể tăng số vật phẩm và giới hạn nút hoặc dùng bài
có mật độ giá trị/trọng lượng gần nhau. Nếu solver đã hoàn thành trước khi bấm
Hủy, ghi nhận lượt hoàn tất và thử lại với bài khó hơn.

## Kiểm thử trên máy sạch

1. Dùng máy hoặc máy ảo Windows x64 có desktop, chưa cài Python, uv, Qt, NumPy
   hoặc môi trường phát triển của dự án. Tạo snapshot VM để thử lỗi thiếu tệp.
   Chép ZIP và đối chiếu SHA-256 với bản bàn giao bằng
   `Get-FileHash .\KnapsackSolver-windows-x64.zip -Algorithm SHA256`.
2. Dùng **Extract All** giải nén vào thư mục mới, có thể chứa dấu cách.
   Kiểm tra `KnapsackSolver.exe` và `_internal` nằm cùng cấp, rồi mở EXE.
   Có thể ngắt mạng sau khi đã chép ZIP để kiểm tra khởi động ngoại tuyến.
3. Thực hiện các ca nạp JSON, CSV, A*, Firefly và đóng ứng dụng trong bảng trên.
   Mở thêm Command Prompt ở thư mục giải nén để kiểm tra dữ liệu mẫu được tìm
   từ gói.

   ```bat
   KnapsackSolver.exe --cli --dataset assets\datasets\sample_01.json
   KnapsackSolver.exe --cli --dataset assets\datasets\sample_01.csv
   ```

   Cả hai lệnh phải trả giá trị 39, trọng lượng 20, `optimal` và mã thoát 0.
4. Để kiểm tra phản ứng khi thiếu thành phần, tạo **bản sao** của thư mục giải
   nén và đổi tên `_internal\python312.dll` trong bản sao. Chạy EXE của bản sao
   từ Command Prompt. Ghi lại thông báo bộ nạp và mã thoát. Lượt chạy phải thất
   bại trước khi hiển thị kết quả. Khôi phục tên DLL và kiểm tra lại khởi động.
   Nếu gói nguyên vẹn báo thiếu DLL, ghi tên DLL và phiên bản Windows trước
   khi cài thêm bất kỳ thứ gì trên máy kiểm thử.
5. Kiểm tra Task Manager sau khi đóng ứng dụng, rồi lưu kết quả cùng SHA-256.

## Xác nhận GitHub Actions

Sau khi các tệp đã có trên GitHub, chọn **Actions → Build Windows application →
Run workflow** hoặc dùng tag phiên bản. Kiểm tra các bước cài uv, đồng bộ
`uv.lock` bằng Python 3.12, chạy pytest, gọi `build.bat`, thử CLI đóng gói
và tải ZIP. Tải artifact **KnapsackSolver-windows-x64** từ lượt thành công
rồi dùng quy trình máy sạch ở trên để nghiệm thu chính ZIP đó.
