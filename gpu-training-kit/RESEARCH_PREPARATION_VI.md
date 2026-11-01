# Dữ liệu đã ghép và điều kiện trước khi train

Ngày 02/11/2026, đã tiếp tục từ kết quả rà soát nhãn để tải dự báo thực và ghép đặc trưng. Chưa thể hoàn tất bộ supervised dự báo 24 giờ chỉ bằng các nguồn hiện có.

## Đã hoàn thành

| Kết quả | Số lượng |
|---|---:|
| Ngày có dự báo GFS đã tải và kiểm tra | 32 |
| Trường dự báo 6 giờ được dùng | 128 |
| Ứng viên được ghép mưa–địa hình–đất–GFS | 10.577 |
| Dòng đủ các đặc trưng nghiên cứu | 10.454 |
| Dòng còn thiếu đặc trưng | 123 |
| Ô 1 km² để kiểm tra khả năng làm mẫu không sạt lở | 299 |
| Huyện có ô kiểm tra | 15 |
| Nhãn âm đã được xác minh | 0 |

114 dòng thiếu đất và 11 dòng thiếu GFS; hai dòng thiếu cả hai nên tổng thiếu là 123. Không điền số 0 thay cho dữ liệu thiếu. Các ngày trước phạm vi kho GFS hiện dùng được giữ là thiếu dự báo. Số dòng đã cập nhật sau [đối chiếu bài báo gốc](SOURCE_VERIFICATION_VI.md).

## Mở các tệp này

- `data/processed/research_features/candidate_features.csv`: toàn bộ ứng viên và đặc trưng thực; lọc `features_complete=True` để phân tích đặc trưng. Cột `label` để trống và `training_ready=False`.
- `data/processed/research_features/summary.json`: thống kê, quy tắc thời gian và SHA256 nguồn đã dùng.
- `data/forecast_archive/gfs_association_days.tif`: raster dự báo GFS 32 băng ở lưới 0,25 độ; từng băng ứng với một ngày UTC.
- `data/forecast_archive/manifest.json`: mã ảnh, thời điểm khởi tạo, giờ dự báo, thời gian hiệu lực, đơn vị và SHA256.
- `data/processed/non_event_review/review_queue.csv`: bảng kiểm tra các ô, các trường bằng chứng để trống.
- `data/processed/non_event_review/review_cells.geojson`: mở bằng QGIS để xem từng ô.

Các tệp này đã được đưa vào `geosentry-gpu-kit-vietnam.zip`. ZIP vẫn không chứa bộ raster đầu vào quốc gia khoảng 5 GB; khi cần chạy lại ghép đặc trưng phải chuyển riêng `data/rasters/`.

## Quy tắc ghép

Mỗi điểm giữ nguyên mã nguồn, tọa độ và khoảng ngày sự kiện. Mưa là 168 giờ trước 00:00 UTC của ngày đầu khoảng liên quan. Đây là mốc quy ước để nghiên cứu; không phải giờ xảy ra sạt lở hoặc giờ phát cảnh báo đã xác minh. Không coi hàng nghìn điểm trong một đợt là hàng nghìn sự kiện độc lập.

GFS dùng bản chạy 12:00 UTC ngày trước. Cộng bốn tích lũy 6 giờ kết thúc tại lead 18, 24, 30 và 36 để phủ đúng ngày UTC tiếp theo. Không cộng các băng tích lũy chồng nhau. Nếu sự kiện có khoảng nhiều ngày, bảng giữ min/max của các tổng ngày trong khoảng đó; không ép thành một mục tiêu 24 giờ. `creation_time` xác định bản chạy, chưa chứng minh thời điểm dữ liệu thực sự có thể tải trong quá khứ.

Địa hình và đất lấy mẫu theo lưới gốc từng nguồn; không điền phần đất bị thiếu. DSM/SoilGrids là nền tĩnh phục vụ hồi cứu, chưa chứng minh đúng hiện trạng tại mỗi sự kiện lịch sử. Không coi độ phân giải 30 m của địa hình là độ phân giải dự báo của GFS hoặc IMERG.

CSV giữ loại kiểm kê và độ bất định vị trí. Có 17 báo cáo với sai số vị trí 1–5 km; giá trị địa hình tại một điểm chỉ phục vụ thăm dò, chưa đại diện chắc chắn cho khu vực sai số đó. Cột `static_sampling_policy` nêu rõ đây là lấy mẫu điểm.

299 ô chỉ là danh sách ưu tiên xem xét. Mỗi ô nằm hoàn toàn trong footprint ảnh và ranh giới nghiên cứu, cách các điểm sạt lở đã biết ít nhất 1 km. Khoảng cách này là quy tắc chọn ô, không chứng minh không sạt lở. Chưa kiểm tra mây, độ nhạy phát hiện, thời gian quan sát hoặc xác nhận độc lập. Tất cả vẫn mang trạng thái `UNKNOWN`.

## Những bằng chứng còn phải có

1. **Nhãn sự kiện:** thời gian, múi giờ, cửa sổ xảy ra, vị trí và trích dẫn kiểm chứng được. Nhãn nhiều ngày cần xác minh thêm hoặc dùng bài toán theo đợt.
2. **Mẫu không sạt lở:** bằng chứng quan sát đủ vùng và đủ thời gian, giới hạn phát hiện và mức độ đầy đủ của kiểm kê. Có thể bắt đầu kiểm tra 299 ô; không chỉ điền `False` vì không thấy báo cáo. Một footprint ảnh chưa đủ để xác minh không có sạt lở trong 24 giờ.
3. **Khả năng sử dụng dữ liệu lúc dự báo:** bằng chứng thời điểm phát hành/nhận của GFS và mưa đầu vào. Không dùng thời điểm bản chạy hay giờ quan trắc thay cho thời điểm dữ liệu có sẵn.

Thiếu ba nhóm bằng chứng này thì không thể kết luận độ chính xác dự báo 24 giờ dù train được mạng. Chưa tạo CSV phù hợp `train.py`, nhãn giả, chia train/test hay chỉ số dự báo. Gói hiện tại đủ để tiếp tục kiểm chứng và phân tích dữ liệu, chưa phải gói bấm chạy huấn luyện supervised hoàn chỉnh.

## Tái lập

```powershell
pip install -r requirements.txt
python fetch_label_sources.py
python audit_labels.py
python fetch_event_forecasts.py
python prepare_research_features.py
python prepare_non_event_review.py
python -m unittest discover -p "test_*.py" -v
```

Tải GFS cần tài khoản Earth Engine đã xác thực với project `nhien-504619`; hai bước ghép sau dùng dữ liệu cục bộ. Các script ghi lại các đầu ra dẫn xuất của chính chúng; không sửa kho nguồn hoặc raster quốc gia. Chưa gọi GPU, chưa phát sinh chi phí thuê GPU.

Riêng bảng kiểm tra đã có người điền bằng chứng sẽ được bảo vệ: script từ chối ghi đè, để giữ nguyên các ghi nhận.

Nguồn dự báo: [Google Earth Engine, NOAA/GFS0P25](https://developers.google.com/earth-engine/datasets/catalog/NOAA_GFS0P25). Nguồn footprint và nhãn: [Lower Mekong, Figshare](https://doi.org/10.6084/m9.figshare.14199227), đọc cùng `LABEL_AUDIT_REPORT_VI.md`.
