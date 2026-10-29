# Thiết lập Earth Engine — bước cần bạn thực hiện

1. Mở https://console.cloud.google.com/earth-engine và đăng nhập Google.
2. Theo luồng đăng ký: tạo Cloud project, bật Earth Engine API và đăng ký sử dụng.
3. Với đồ án, chọn mục đích phi thương mại/nghiên cứu nếu đúng với hoạt động của bạn;
   tự khai thông tin trường và dự án theo thực tế, hoàn tất xác minh nếu được yêu cầu.
4. Ghi lại **Project ID** (không phải project number hoặc tên hiển thị).
5. Trên máy chạy tải dữ liệu, cài requirements rồi chạy `earthengine authenticate`.
   Tự hoàn tất đăng nhập/quyền truy cập; không gửi token/mật khẩu vào chat.
6. Kiểm tra:

   `python -c "import ee; ee.Initialize(project='nhien-504619'); print(ee.Number(1).getInfo())"`

7. Nếu hiện 1, dùng các lệnh export_gee.py trong README. Xem tác vụ tại
   https://code.earthengine.google.com/tasks và tải kết quả ở Drive/GeoSentry_Vietnam.

Hướng dẫn chính thức đã đối chiếu ngày 29/10/2026:
https://developers.google.com/earth-engine/guides/access
https://developers.google.com/earth-engine/guides/python_install

Chưa thiết lập nên chưa thể chạy xác thực/xuất thật trong lần chuẩn bị gói này.
Bạn chưa cần thuê GPU để làm các bước đăng ký, tải và kiểm tra dữ liệu.
