# Bảng cửa sổ ứng viên 24 giờ theo ngày Việt Nam

Đã dựng ngày 04/11/2026 từ raster IMERG và lưới 1 km hiện có. **Đây là bảng đầu vào nghiên cứu đã căn chỉnh mốc giờ; nhãn vẫn UNKNOWN và chưa có dòng đủ điều kiện train NEXT24H.** Không dùng bảng GRU 2.759 mẫu làm nguồn thời gian hoặc ghép theo `su_ID`.

Cập nhật tiếp: đã [bổ sung GFS đúng cửa sổ cho 23 ngày](LOCAL_DAY_GFS_VI.md) vào một bảng mới, ghép được 7.471 ứng viên. Phần thiếu GFS mô tả dưới đây là trạng thái kho tổng ngày UTC ban đầu; bảng mới vẫn giữ riêng và không ghi đè bảng này.

## Kết quả đã tạo

| Nội dung | Kết quả |
|---|---:|
| Cửa sổ nghiên cứu cũ được bảo toàn liên kết | 2.956 |
| Cửa sổ ô lưới/ngày ứng viên mới | 7.486 |
| Ô lưới 1 km có dữ liệu trong bảng | 2.954 |
| Ngày lịch có ứng viên | 38 |
| Khoảng thời gian | 01/07/2007–18/10/2020 |
| Cửa sổ đủ độ phủ mưa 168 giờ ≥95% mỗi giờ | 7.486 |
| Cửa sổ đủ cả mưa và địa hình/đất ≥95% | 7.218 |
| Nhãn mới được tạo | 0 |

Các khoảng ngày nguồn nhiều ngày được mở rộng thành những ngày **cần xem xét**. Không nhân một bản ghi sạt lở thành một nhãn dương cho mỗi ngày. Giữ bảng liên kết từ từng cửa sổ mới về cửa sổ nghiên cứu và hồ sơ nguồn cũ. Đây là tập ứng viên gắn với bằng chứng đang có, chưa phải toàn bộ ô lưới/ngày được giám sát trên lãnh thổ Việt Nam.

## Mốc giờ chính xác của bảng mới

Mốc đề xuất: phát hành lúc **00:00 Việt Nam ngày D**, tức **17:00 UTC ngày D−1**. Lịch sử gồm 168 khoảng một giờ, từ `[issue−168h, issue)`; mục tiêu là `[issue, issue+24h)`. `rain_h001` là giờ cũ nhất, `rain_h168` là giờ ngay trước mốc phát hành. Mỗi khoảng có timestamp bắt đầu/kết thúc, raster, số band và mô tả band tương ứng.

Ví dụ ngày mục tiêu 18/11/2018:

- Mốc đề xuất: 17/11/2018 17:00 UTC = 18/11/2018 00:00 Việt Nam.
- Lịch sử: 10/11/2018 17:00 UTC đến trước 17/11/2018 17:00 UTC.
- Mục tiêu: 17/11/2018 17:00 UTC đến trước 18/11/2018 17:00 UTC.

Đây là lịch phát hành do ta định nghĩa cho thí nghiệm, chưa xác nhận một dự báo lịch sử thực sự được phát hành lúc đó. Ngày liên hệ từ hồ sơ nguồn cũng chưa được xác minh riêng thành ngày xảy ra tại từng ô. Không dùng lịch này để tự gán nhãn cho một ngày chưa có căn cứ.

Bảng cũ dùng mốc 00:00 UTC (07:00 Việt Nam). Mốc UTC là một quy ước nghiên cứu hợp lệ, nhưng khác lịch 00:00 Việt Nam đang dựng. Đã trích xuất lại mưa, không chỉ sửa tên mốc giờ hoặc dịch hàng. Tất cả 475.916 giá trị trong phần lịch sử chồng lấp giữa bảng cũ/mới khớp nhau.

## Vì sao chưa ghép được mưa dự báo?

Trong 38 ngày ứng viên:

- 27 ngày có tổng GFS theo ngày UTC trong kho, nhưng khoảng hiệu lực khác mục tiêu mới. Mỗi tổng đó chỉ chồng lấp 17/24 giờ với cửa sổ mới, đồng thời có 7 giờ ngoài mục tiêu.
- 11 ngày chưa có tổng ngày tương ứng trong kho đang xét.
- Không ngày nào có tổng dự báo khớp chính xác cửa sổ mới. Không chia tỷ lệ tổng 24 giờ hoặc lấy mưa thực đo tương lai để lấp phần thiếu.

`forecast_24h_mm` được giữ thiếu ở toàn bộ bảng. Phải lấy các khoảng dự báo nhỏ hơn, đủ ghép chính xác mục tiêu, hoặc chọn một lịch phát hành khác trước khi thiết kế nhãn và đánh giá. Thay lịch cũng cần kiểm tra lại nhãn ngày, không tự đổi cho khớp bản dự báo có sẵn.

## Các cổng chưa qua

1. Nhãn và gán ô lưới: mọi dòng UNKNOWN; tọa độ điểm nguồn và khoảng ngày chưa tự xác nhận một ô/ngày có hoặc không có sạt lở.
2. Mức sẵn có lịch sử: timestamp quan trắc IMERG đã rõ theo raster, nhưng `available_at` vẫn thiếu. Các raster là dữ liệu hồi cứu; địa hình/đất là lớp nền hiện có, chưa phải chứng nhận mọi đầu vào đúng phiên bản sẵn có tại thời điểm lịch sử.
3. Dự báo mưa: cần đúng khoảng hiệu lực và bằng chứng thời điểm bản dự báo sẵn có. Giờ khởi tạo mô hình không thay thế giờ có thể tải sản phẩm.
4. Đủ độ phủ: 268 cửa sổ còn thiếu độ phủ địa hình/đất theo ngưỡng 95%, giữ nguyên cờ thiếu.
5. Nhóm sự kiện, vùng và split còn trống; chưa chia nhiều ô của một trận mưa thành các tập độc lập.

Bởi vậy bảng có cột nhãn, `available_at`, dự báo, split nhưng giữ trống; `training_ready=False`. Không xuất `train.csv` có nhãn giả. Mưa vẫn là trung bình diện tích của các pixel nguồn khoảng 0,1° trên cả ô 1 km, không phải mưa quan trắc có độ phân giải thực 1 km. Không nội suy làm đầy nodata.

## Tệp và chạy lại

Thư mục `data/processed/next24h_local_day_candidates/`:

- `candidate_context.csv` (khoảng 24,1 MB): mốc thời gian, 168 giờ mưa, độ phủ, địa hình/đất và trạng thái nhãn.
- `hour_interval_sources.csv`: 6.384 khoảng giờ riêng theo 38 ngày, có dẫn nguồn band raster.
- `parent_window_relations.csv`: liên kết về đủ 2.956 cửa sổ cũ. Hồ sơ nguồn cụ thể tiếp tục theo `grid_rain_research/window_source_relations.csv`, được pin hash trong summary.
- `forecast_interval_audit.csv`: ngày thiếu và ngày GFS khác cửa sổ mục tiêu.
- `native_pixel_checks.csv`: 180 phép kiểm tra độc lập bằng lấy mẫu tâm pixel gốc.
- `summary.json`: số liệu và hash đầu vào/đầu ra.

```powershell
.venv\Scripts\python.exe prepare_next24h_windows.py
.venv\Scripts\python.exe verify_next24h_windows.py
.venv\Scripts\python.exe -m unittest test_grid_rain test_forecast_readiness test_next24h_windows -q
```

Kết quả kiểm tra: 15 test đạt; 6.384 khoảng giờ đúng mốc, 475.916 giá trị chồng lấp và 180 phép lấy mẫu raster gốc khớp; hash nguồn/bảng cũ và 299 UNKNOWN giữ nguyên. Không thay đổi mô hình hay kết quả test GRU.

Việc cần làm tiếp là bổ sung dự báo mưa đúng khoảng và mức sẵn có, song song xác minh nhãn tại các ô/ngày này. Có bộ khung thời gian đúng không đồng nghĩa đã có dữ liệu đủ để huấn luyện hoặc cảnh báo.
