# Mưa dự báo GFS ghép đúng cửa sổ ngày Việt Nam

Đã tải và kiểm tra ngày 04/11/2026. **Đã bổ sung mưa dự báo đúng khoảng thời gian cho phần lớn ứng viên; chưa xác minh nhãn và thời điểm sản phẩm thực sự sẵn có trong quá khứ.** Không tạo nhãn mới, không train thêm mô hình trong bước này.

## Kết quả thực tế

| Nội dung | Kết quả |
|---|---:|
| Ngày lấy đủ trường dự báo | 23 |
| Trường tích lũy GFS đã tải | 138 |
| Ứng viên có dự báo khớp đúng khoảng 24 giờ và độ phủ ≥95% | 7.471/7.486 |
| Ứng viên đủ độ phủ mưa lịch sử + GFS + địa hình/đất | 7.211 |
| Ngày cũ chưa có các mốc giờ cần thiết trong kho đã kiểm tra | 15 |
| Ứng viên tương ứng còn thiếu dự báo | 15 |

23 ngày đã lấy nằm từ 02/08/2017 đến 18/10/2020; chúng bao phủ phần lớn ô/ngày trong tập ứng viên hiện có. 15 ngày còn thiếu thuộc 2007–2016, mỗi ngày một ứng viên trong tập đang xét. Không suy ra các nguồn khác đều không có dữ liệu; quyết định ở đây chỉ dựa trên độ phân giải thời gian được tài liệu hóa và truy vấn kho hiện tại.

## Nguồn và cách ghép

Nguồn [NOAA/GFS0P25 trên Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/NOAA_GFS0P25) có đầu ra từng giờ cho giai đoạn liên quan từ tháng 7/2017. Đã kiểm tra trực tiếp các forecast lead, thời gian khởi tạo, thời gian hiệu lực và đủ trường mưa cần dùng cho từng ngày.

Lấy run **06:00 UTC ngày trước**; mốc đề xuất phát hành là **17:00 UTC ngày trước**, tương ứng 00:00 Việt Nam. Khoảng mục tiêu kéo dài 24 giờ từ lead 11 đến lead 35 của cùng run.

Trường `total_precipitation_surface` không phải lúc nào cũng là mưa riêng một giờ. Nó tích lũy trong khối 1–6 giờ, đặt lại sau mỗi khối 6 giờ. Theo mô tả nhà cung cấp, với Ck là giá trị ở lead k:

`Mưa mục tiêu = C12 − C11 + C18 + C24 + C30 + C35`

Các khoảng hiệu lực sau khi triệt tiêu phần trùng là 11→12, 12→18, 18→24, 24→30, 30→35: tổng cộng đúng 24 giờ, mỗi giờ được tính đúng một lần. Không cộng chồng tất cả các trường tích lũy; không chia tỷ lệ tổng ngày UTC; không dùng mưa thực đo tương lai làm mưa dự báo.

Các trường nguồn được xuất về cùng lưới GFS 0,25° và cắt theo ranh nghiên cứu hiện có. Đây là xuất trường dự báo qua Earth Engine, không phải bản GRIB nguyên byte của NOAA. Server đã xác nhận thứ tự 138 band; GeoTIFF tải về không có tên band nên đã thêm mô tả band theo thứ tự được xác minh, giữ SHA256 payload trước bước gắn tên và SHA256 tệp sau bước đó. Không đổi giá trị pixel khi gắn tên.

Không phát hiện pixel có hiệu C12−C11 âm trong các vùng hợp lệ đã tải. Quy trình vẫn giữ cơ chế loại pixel khỏi giá trị ghép nếu thiếu một trường hoặc có thành phần âm, không cắt âm về 0. Giá trị sentinels tại pixel đã mask không được đưa vào phép tính; mask được giữ qua toàn bộ bước cộng.

## Bảng mới và giới hạn

Tệp mới `data/processed/next24h_local_day_gfs_context/candidate_context_with_gfs.csv` giữ nguyên định danh, cửa sổ giờ, mưa lịch sử và lớp nền của bảng ứng viên. Bổ sung giá trị `forecast_24h_mm`, độ phủ, run, khoảng hiệu lực và trạng thái ghép. Dữ liệu ngày cũ còn thiếu được giữ trống, không thay bằng 0.

Các pixel dự báo có độ phân giải gốc khoảng 0,25°; lấy trung bình diện tích trên ô 1 km không làm dự báo có thông tin thực ở 1 km. Ranh nghiên cứu kế thừa từ bộ hiện có, chưa phải chứng nhận bao phủ hoàn chỉnh mọi đảo/vùng biên.

**Giờ khởi tạo run không phải giờ có thể tải sản phẩm.** Run được chọn sớm hơn mốc mục tiêu 11 giờ, nhưng khoảng đệm này không tự chứng minh cả 23 run đều sẵn có khi đó. Vì vậy giữ `forecast_available_at` trống và `input_historical_availability_verified=False`. Các đầu vào IMERG hồi cứu và lớp nền cũng chưa được chứng nhận là đầy đủ phiên bản sẵn có trong quá khứ.

Mọi dòng vẫn `outcome=UNKNOWN`, nhãn/split trống và `training_ready=False`. 7.211 dòng đủ độ phủ không đồng nghĩa 7.211 mẫu huấn luyện đủ căn cứ. Chưa dùng việc có mưa dự báo để nâng nhãn ngày hoặc gán nhãn âm.

## Tệp

- `data/forecast_archive/local_day_gfs/gfs_accumulation_terms.tif`: đủ 138 trường nguồn đã xuất và gắn tên.
- `manifest.json`: 23 run, hệ số từng trường, thời gian hiệu lực, nguồn asset, checksum và 15 ngày giữ lại.
- `provider_documentation.html` và receipt: bản chụp tài liệu nhà cung cấp đã dùng.
- `data/processed/next24h_local_day_gfs_context/gfs_local_day_totals.tif`: 23 tổng mục tiêu tính từ trường nguồn.
- `candidate_context_with_gfs.csv`: bảng ứng viên sau ghép.
- `forecast_component_qa.csv`, `held_forecast_days.csv`: kiểm tra thành phần và lý do giữ ngày thiếu.
- `native_forecast_checks.csv`: đối chiếu riêng bằng lấy mẫu pixel và phép tính vô hướng.
- `summary.json` và `LOCAL_DAY_GFS_QA.json`: số liệu và checksum.

## Tái chạy

```powershell
.venv\Scripts\python.exe fetch_local_day_gfs.py
.venv\Scripts\python.exe join_local_day_gfs.py
.venv\Scripts\python.exe verify_local_day_gfs.py
.venv\Scripts\python.exe -m unittest test_local_day_gfs test_next24h_windows test_grid_rain test_forecast_readiness -q
```

Lệnh tải dùng quyền Earth Engine đã thiết lập cho project `nhien-504619`; không cần tài khoản/khóa mới. Hai bước ghép/kiểm tra chạy trên tệp đã tải.

Kiểm tra đạt: 20 test; đủ 24 giờ đúng một lần cho từng ngày; đối chiếu lại 13.639 pixel dự báo và 45 ô/ngày bằng lấy mẫu độc lập. Mưa lịch sử, bảng cũ và 299 UNKNOWN giữ nguyên.

Phần mưa dự báo có thể sử dụng cho nghiên cứu từ 2017 trở đi đã được bổ sung. Việc cần tập trung tiếp là xác minh nhãn ô/ngày và cơ sở thời điểm sẵn có của đầu vào, trước khi chia tập và train dự báo 24 giờ.
