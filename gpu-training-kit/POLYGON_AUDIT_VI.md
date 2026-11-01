# Chuẩn hóa đa giác kiểm kê miền Trung — 02/11/2026

Đã hoàn thành bước rà soát 19.916 đa giác mới. Kết quả phục vụ chuẩn bị dữ liệu không gian; chưa tạo nhãn âm hoặc ghép vào bộ train dự báo 24 giờ.

| Kết quả | Số lượng |
|---|---:|
| Đa giác đầu vào giữ nguyên bản gốc | 19.916 |
| Hình học nguồn hợp lệ | 19.033 |
| Bản dẫn xuất sửa được theo quy tắc bảo toàn diện tích | 382 |
| Hình học hợp lệ sau chuẩn hóa | 19.415 |
| Ứng viên hình học để xử lý tiếp | 19.402 |
| Bản ghi giữ để kiểm tra | 514 |

514 bản ghi giữ gồm 501 trường hợp hình học chưa được chấp nhận, 10 trường hợp không nằm hoàn toàn trong ranh giới nghiên cứu đang dùng và 3 bản ghi có hình học giống nhau trong cùng đợt. Không xóa bản ghi gốc. Ranh giới nghiên cứu có thể giản lược, nên cờ ranh giới không phải kết luận về lãnh thổ.

## Đã làm

- Đọc đúng CRS của từng nguồn: Ketsana/Molave dùng UTM 48N; Podul dùng UTM 49N. So sánh diện tích/khoảng cách trên UTM 48N và xuất GeoJSON WGS84, đúng chiều vòng theo GeoJSON.
- Giữ mã đợt, số dòng nguồn, thuộc tính gốc, diện tích, cờ kiểm tra và checksum đầu vào để truy lại từng bản ghi.
- Phát hiện 3 bản ghi trùng hình học cùng đợt và 26 cặp chồng lấp cao hoặc chứa gần hết hình nhỏ hơn. Không gộp tự động các đợt khác nhau vì có thể xảy ra sạt lở lặp lại cùng khu vực. Hai thống kê này có thể liên quan tới cùng bản ghi, không cộng thành số sự kiện.
- Đối chiếu điểm kiểm kê cũ với đa giác: chưa có quan hệ điểm nằm trong đa giác trong phép kiểm tra hiện tại. Điều đó chưa chứng minh toàn bộ đa giác là sự kiện mới; điểm báo cáo cũ còn có sai số vị trí và kiểm kê có thể không đầy đủ.

## Sửa hình học có điều kiện

Chỉ áp dụng `make_valid` trên bản dẫn xuất khi nguồn là một Polygon không có lỗ, lỗi `Ring Self-intersection`, kết quả chỉ gồm Polygon/MultiPolygon hợp lệ và thay đổi diện tích tương đối không quá `1e-9`. Giữ riêng trạng thái, nguyên nhân lỗi và diện tích trước/sau. Không sửa shapefile gốc.

Hình nhiều phần, có lỗ, có thành phần đường bị co sập, thay đổi diện tích hoặc cấu trúc vòng chưa rõ được giữ để xem xét. Diện tích tổng không đổi chưa đủ để chấp nhận sửa: các phần có thể tăng/giảm bù nhau. Đã có kiểm tra hồi quy cho tình huống này. `repair_previews_wgs84.geojson` chỉ là bản xem trước; bản xem trước không tự trở thành ứng viên được chấp nhận.

## Kết luận về các trường 0/1

Không được dùng trực tiếp `gridcode` hoặc `Landslide` làm nhãn 0/1. XML xử lý của Molave ghi việc tính `Landslide=1`, ghép nhiều lớp với trường này chỉ lấy từ một lớp, rồi có bước tính lại. Lịch sử đó chưa giải thích chắc chắn các giá trị 0 hiện có và không chứng minh đây là những vùng đã quan sát không sạt lở.

Có thêm mâu thuẫn nguồn: mô tả Zenodo nêu Molave có 11.575 đối tượng, trong khi shapefile thực tế và bài báo nêu 10.257. Đã giữ nguyên 10.257 đối tượng thực tế; không tự tạo thêm hoặc bỏ dữ liệu để khớp mô tả.

`binary_label` vẫn để trống, `training_ready=False`. “Ứng viên hình học” chỉ nói hình học vượt các kiểm tra hiện tại; chưa xác nhận nhãn, thời điểm xảy ra, tính độc lập của sự kiện hoặc tính đầy đủ của quan sát.

## Tệp bàn giao

Trong `data/processed/polygon_audit/`:

- `normalized_polygons_wgs84.geojson`: toàn bộ 19.916 bản ghi; hình học chưa được chấp nhận để `null`, giữ đường truy lại bản gốc qua đợt và dòng nguồn.
- `geometry_candidates_wgs84.geojson`: 19.402 ứng viên hình học, có thể mở bằng QGIS.
- `all_polygon_records.csv`: đầy đủ thuộc tính và lý do giữ/sửa.
- `repair_previews_wgs84.geojson`: bản xem trước những sửa đổi cần đối chiếu với nguồn.
- `geometry_duplicate_review.csv`, `high_overlap_review.csv`: các bản ghi/cặp cần xem xét trùng lấp.
- `existing_points_contained.csv`: phép đối chiếu điểm trong đa giác; hiện chỉ có dòng tiêu đề vì không có kết quả.
- `source_processing_history.json`, `summary.json`: lịch sử xử lý đã trích xuất và SHA256 đầu vào.

Chạy lại bằng `python audit_vietnam_polygons.py`; kiểm tra bằng `python -m unittest discover -p "test_polygon_audit.py" -v`.

Bước tiếp theo là xác định đơn vị đánh giá không gian và lấy đặc trưng địa hình/đất cho bộ hình học đã chuẩn hóa. Việc chọn mẫu nền cho susceptibility cần ghi rõ phương pháp và độ bất định; chưa chuyển thành mẫu không sạt lở đã xác minh theo ngày.

Nguồn: [Zenodo 11095611](https://doi.org/10.5281/zenodo.11095611), [bài PLOS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0308494), cùng các `.prj` và `.shp.xml` gốc đã giữ trong thư mục tải về.
