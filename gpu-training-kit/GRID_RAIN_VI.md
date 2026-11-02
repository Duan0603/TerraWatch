# Mưa theo ô cố định và cửa sổ ngày từ nguồn

Đã ghép **2.956 tổ hợp ô–cửa sổ ngày**, thuộc **2.954 ô**: 10.577 quan hệ điểm ứng viên và 299 bản ghi chờ rà soát được giữ thành **10.876 liên kết nguồn**. Gộp cùng ô/ngày không có nghĩa đã xác minh các bản ghi là một sự kiện độc lập.

- Cả **2.956 dòng** có 168 giờ mưa, mỗi giờ đạt độ phủ ít nhất 95% diện tích ô.
- **2.945 dòng** có GFS ngày đầu đạt ngưỡng độ phủ. **11 dòng** thiếu ngày trong bộ GFS hiện có, thuộc các năm 2007–2014; xem `missing_first_day_gfs.csv`. Không điền mưa quan trắc thay dự báo.
- **2.813 dòng** đồng thời đạt ngưỡng phủ địa hình, đất, mưa 168 giờ và GFS ngày đầu. Đây chỉ là độ phủ biến nghiên cứu, chưa phải số mẫu đủ điều kiện train.
- **19.402 đa giác chỉ có năm** được giữ ở bảng riêng, chưa được gán ngày/giờ để ghép mưa.

## Tệp và cách chạy

```text
python prepare_grid_rain.py
python verify_grid_rain.py
```

Cần bộ `data/rasters/` chép riêng cùng các bảng đã chuẩn bị và `data/forecast_archive/`. Không cần GPU. Kết quả trong `data/processed/grid_rain_research/`:

| Tệp | Nội dung |
|---|---|
| `unit_window_research_features.csv` | Biến ô cố định, mưa từng giờ, độ phủ từng giờ và GFS chỉ ngày đầu. |
| `window_source_relations.csv` | Liên kết tất cả mã bản ghi nguồn; tra bảng gốc để giữ sai số vị trí, múi giờ và bằng chứng ngày. |
| `gfs_daily_research.csv` | Các dự báo ngày trong cửa sổ, kèm lần chạy và khoảng hiệu lực. |
| `missing_first_day_gfs.csv` | Ngày đầu chưa có dự báo hoặc chưa đạt độ phủ trong nguồn hiện có. |
| `polygon_year_only_held.csv` | Đa giác chưa có cửa sổ ngày xác minh. |
| `summary.json` | Chính sách, phiên bản lưới, thống kê và SHA256. |

## Mốc giờ và không gian

`calendar_anchor_utc` là **00:00 UTC của ngày đầu liên quan trong nguồn**, chỉ là quy ước lịch để nghiên cứu. Không suy ra giờ xảy ra, không chuyển ngày địa phương thành UTC và không coi đó là giờ phát hành dự báo đã xác minh. `rain_h001` là giờ bắt đầu tại mốc trừ 168 giờ; `rain_h168` là giờ bắt đầu tại mốc trừ một giờ. Không có giờ mưa tại hoặc sau mốc trong chuỗi này. Với cửa sổ nhiều ngày, mốc vẫn chỉ là ngày đầu.

Mưa IMERG và GFS được tổng hợp theo diện tích giao với **cả ô 1 km²**, giữ giá trị thiếu và độ phủ. Lưới gốc IMERG khoảng 0,1°, GFS 0,25°; việc ghép vào ô 1 km không tạo thêm độ chi tiết khí tượng. Các ô gần nhau thường có cùng hoặc rất gần giá trị mưa.

Cạnh pixel địa lý được chia 32 đoạn trước khi chiếu sang EPSG:32648 để tính diện tích giao. Đối chiếu lại bằng 64 đoạn trên toàn bộ 2.954 ô cho hai lưới cho sai lệch tổng trọng số lớn nhất khoảng **0,000006 diện tích ô**. Đây là kiểm tra hội tụ tính toán, không phải sai số đo mưa. `GRID_RAIN_QA.json` ghi kết quả kiểm tra thực tế, gồm SHA256 và đối chiếu cột giờ đầu với băng nguồn trên 20 dòng.

## Chưa phải dữ liệu train dự báo 24 giờ

Bảng chính chỉ dùng GFS cho ngày đầu, từ lần chạy 12Z hôm trước. Bảng ngày riêng có các lần chạy tiếp theo; **không dùng các dự báo phát hành sau mốc đầu làm đầu vào tại mốc đầu**. Chưa có bằng chứng thời điểm các tệp lịch sử thực sự sẵn có. IMERG là phiên bản hồi cứu; kết quả không phải kiểm định mô hình bằng đúng dữ liệu đã có lúc phát hành cảnh báo.

Rà soát tiếp đã xác định một ví dụ cụ thể: với `reports:4528`, mốc 00:00 UTC có thể nằm sau thời điểm sự kiện khoảng 4 giờ sáng Việt Nam trong nguồn. Do đó mưa trước mốc lịch chưa chắc là mưa trước sự kiện. Xem [FORECAST_READINESS_VI.md](FORECAST_READINESS_VI.md) và bảng giữ lại; không dùng trực tiếp chuỗi này để train dự báo trước sự kiện.

Điểm tọa độ vẫn có sai số vị trí theo nguồn, ô chờ rà soát vẫn chưa chứng minh không xảy ra. Các cửa sổ ngày và đa giác kiểm kê chưa xác nhận nhãn do mưa trong đúng 24 giờ. Giữ `outcome=UNKNOWN`, nhãn và split trống, `training_ready=False`. Không lấy ba cột số quan hệ nguồn làm biến dự báo. Chưa tạo tập train/validation/test hoặc chạy mô hình thật.

54 bài kiểm tra mã đã đạt trong lần triển khai này; kiểm chứng dữ liệu chạy riêng bằng lệnh trên. Trước train cần giải quyết nhãn vị trí/thời gian, quan trắc không xảy ra, thời điểm sẵn có của đầu vào và phương án chia tập theo sự kiện/khoảng đệm. Chỉ tải thêm dữ liệu mưa không tự giải quyết được các điều kiện này.
