# Ghép địa hình và đất cho kiểm kê đa giác

Chạy lại: `python prepare_polygon_features.py` tại thư mục này. Cần các tệp địa hình và đất trong `data/rasters/`; ZIP chuyển máy không chứa bộ raster toàn quốc, phải chép riêng thư mục đó.

Kết quả: `data/processed/polygon_features/polygon_static_features.csv` và `summary.json`. Mỗi dòng tương ứng một đa giác ứng viên từ bước kiểm tra hình học, giữ mã nguồn, mã sự kiện, năm, thuộc tính GIS và cờ sửa hình học. Đây chưa phải tập mẫu dự báo 24 giờ và chưa có nhãn nhị phân.

Lần chạy hoàn tất: **19.402 dòng**, trong đó **19.401** đạt độ phủ ít nhất 95% cho cả năm biến. Dòng `central_vietnam:Ketsana:7110` thiếu toàn bộ khối lượng thể tích đất; các biến khác đạt ngưỡng. Có **36 nhóm không gian**, nhóm lớn nhất chứa **13.793 đa giác**. Vì dữ liệu tập trung và kết nối không gian mạnh, không thể giả định chia tỷ lệ train/test ngẫu nhiên sẽ độc lập. Toàn bộ 40 bài kiểm tra đạt; SHA256 nguồn, mã và kết quả đã đối chiếu. Xem thêm `POLYGON_FEATURES_QA.json`.

## Cách ghép

- Địa hình: Copernicus DEM, lưới xuất 30 m; tổng hợp độ cao và độ dốc.
- Đất: SoilGrids, lưới xuất 250 m, lớp sâu 0–5 cm; tổng hợp phần trăm sét, cát và khối lượng thể tích. Đây là các tính chất đất, không phải lớp phân loại loại đất.
- Tính trung bình có trọng số theo diện tích giao thật giữa đa giác và từng ô raster, trong EPSG:32648. Min/max lấy từ các ô hợp lệ giao với đa giác. Độ phân giải gốc vẫn giới hạn lượng thông tin, kể cả đa giác nhỏ hơn một ô.
- `*_valid_area_fraction`: diện tích có giá trị hợp lệ chia tổng diện tích đa giác. Phần ngoài raster và nodata đều tính là thiếu. Trung bình chỉ tính trên phần hợp lệ; không nội suy hoặc điền giá trị thay thế.
- `static_coverage_at_least_95pct`: cả năm biến đều phủ ít nhất 95% diện tích. Cờ này chỉ đánh giá độ phủ, không xác nhận nhãn hay thời điểm dữ liệu.

## Nhóm không gian

Lưới nghiên cứu 10 km trong EPSG:32648. Đa giác chạm nhiều ô theo diện tích dương sẽ nối các ô đó; mọi đa giác dùng chung ô được gom cùng `spatial_group`, kể cả khác sự kiện. `spatial_cells` lưu các ô đã giao. Không gán train/validation/test ở bước này.

Khi chia tập phải giữ nguyên nhóm, đồng thời kiểm tra khoảng đệm giữa các nhóm và tách sự kiện/bão. Hai nhóm ở cạnh nhau vẫn có thể rất gần; nhóm không gian tự nó không bảo đảm độc lập. Nhiều đa giác từ một bão vẫn không phải nhiều sự kiện độc lập.

## Giới hạn trước khi train

Hình học kiểm kê được vẽ sau sự kiện nên chưa phải đơn vị dự báo cố định toàn quốc; không dùng chúng trực tiếp làm toàn bộ đơn vị vận hành. Địa hình/đất hiện tại cũng chưa được chứng minh là bản có sẵn trước các sự kiện lịch sử. Cần chọn đơn vị dự báo cố định, kiểm tra tính đại diện của nguồn, làm rõ ý nghĩa mã GIS, xác minh cửa sổ xảy ra và bổ sung bằng chứng không xảy ra. Mưa quan trắc, dự báo mưa và thời điểm sẵn có sẽ cần ghép theo thời điểm phát hành dự báo hợp lệ.

`binary_label` để trống, `split` để trống, `training_ready=False`. Các tệp nguồn và bộ dữ liệu cũ được giữ nguyên. Thống kê thực tế và SHA256 nằm trong `summary.json` đi kèm.
