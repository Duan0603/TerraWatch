# Địa hình và đất theo ô dự báo cố định

Bước này tổng hợp dữ liệu trực tiếp trên **toàn bộ ô vuông 1 km** của lưới nghiên cứu. Không dùng trung bình trên vết sạt lở thay cho trung bình của ô, và không lấy giá trị tại tâm làm đại diện cho cả ô.

Lần chạy hoàn tất trên **336.388 ô toàn lưới nghiên cứu**: **294.367 ô** đạt độ phủ ít nhất 95% cho cả năm biến; **42.021 ô** chưa đạt. Bản có liên kết bằng chứng gồm **5.415 ô**, trong đó **5.277** đạt ngưỡng, **138** chưa đạt. Thiếu/độ phủ dưới ngưỡng ở bản toàn lưới: độ cao và độ dốc cùng 8.678 ô, sét và cát cùng 39.521 ô, khối lượng thể tích 40.206 ô. Các nhóm thiếu có thể trùng nhau; không cộng các số này thành tổng ô thiếu. Tỷ lệ tính trên cả ô vuông nên ô ven biên/ven biển có thể có độ phủ thấp.

## Chạy lại

Tại thư mục `gpu-training-kit`, sau khi chép riêng `data/rasters/`:

```text
python prepare_grid_features.py
python prepare_grid_features.py --scope national
python verify_grid_features.py
```

Lệnh đầu xử lý các ô có liên kết bằng chứng, lưu ở `data/processed/grid_static_features_evidence/`. Lệnh thứ hai xử lý toàn bộ lưới, lưu ở `data/processed/grid_static_features_national/`. Mỗi thư mục có `fixed_unit_static_features.csv` và `summary.json` chứa chính sách, thống kê cùng SHA256 nguồn/kết quả. Không cần GPU cho bước này.

## Các biến

| Biến | Nguồn / độ phân giải lưới xuất |
|---|---|
| `elevation_m` | Độ cao Copernicus DEM, 30 m |
| `slope_deg` | Độ dốc từ địa hình, 30 m |
| `clay_pct` | Phần trăm sét, SoilGrids 0–5 cm, 250 m |
| `sand_pct` | Phần trăm cát, SoilGrids 0–5 cm, 250 m |
| `bulk_density_g_cm3` | Khối lượng thể tích, SoilGrids 0–5 cm, 250 m |

Mỗi biến có `_mean`, `_min`, `_max`, `_valid_area_fraction`. Trung bình dùng trọng số diện tích giao ô raster và ô dự báo; mẫu số độ phủ luôn là 1 km². Nodata và phần ngoài raster vẫn là thiếu, kể cả ô biên quốc gia. Min/max lấy trên phần raster hợp lệ; các ô thiếu toàn bộ để trống thống kê, không điền 0. `static_coverage_at_least_95pct` chỉ là kiểm tra độ phủ của cả năm biến.

Các cột `polygon_relation_count`, `point_coordinate_relation_count`, `review_relation_count` chỉ phục vụ đối chiếu nguồn, **không được dùng làm đầu vào mô hình**. Chúng phản ánh việc kiểm kê sau sự kiện, không phải biến dự báo có sẵn trước sự kiện; cũng không phải số bão hoặc số sự kiện độc lập.

## Phạm vi và điều kiện trước train

Bản `evidence` gồm các ô được chọn từ bằng chứng hồi cứu, không phải mẫu đại diện không thiên lệch cho Việt Nam. Bản `national` gồm toàn bộ ô theo ranh giới nghiên cứu hiện có; không khẳng định bộ ranh giới đã đủ mọi đảo/vùng lãnh thổ. Độ phân giải lưới 1 km vẫn là lựa chọn nghiên cứu ban đầu.

Các ô giữ `outcome=UNKNOWN`, `binary_label` và `split` trống, `training_ready=False`. Mưa và nhãn 24 giờ chưa được thêm ở bước này. Dữ liệu địa hình/đất hiện đại chưa được xác minh là phiên bản có sẵn trước từng sự kiện lịch sử. Bước tiếp theo là ghép mưa theo ô và cửa sổ nghiên cứu có nguồn rõ ràng, đồng thời tiếp tục xác minh nhãn vị trí/thời gian và bằng chứng không xảy ra. Không tự chọn giờ xảy ra từ năm hoặc ngày xuất bản.

Kiểm tra chất lượng gồm toàn bộ mã ô, độ phủ, giá trị thiếu, SHA256; so sánh tập con với bản toàn quốc; và đối chiếu ngẫu nhiên 20 ô với phép giao hình học đa giác–pixel độc lập. Xem `GRID_FEATURES_QA.json` sau khi chạy xác minh.
