# Lưới nghiên cứu cố định và đối chiếu bằng chứng

Chạy `python prepare_assessment_grid.py` để tạo lại. Đây là lưới nghiên cứu phiên bản đầu tiên, không phải quyết định rằng kích thước 1 km là tối ưu cho mọi khu vực hay mô hình.

## Kết quả

- **336.388 ô vuông 1 km**, trong đó **10.137 ô biên** chỉ giao một phần ranh giới nghiên cứu. Giữ nguyên ô vuông, không cắt hình học theo vết sạt lở.
- **19.402 đa giác** tạo **22.570 quan hệ giao ô**. Một đa giác có thể giao nhiều ô; quan hệ không phải số sự kiện độc lập.
- **10.577 điểm ứng viên** được nối với ô chứa tọa độ. Sai số vị trí từ nguồn vẫn giữ nguyên; đây chưa phải xác nhận sự kiện nằm trong đúng ô 1 km.
- Nối lại **299 bản ghi cần rà soát không xảy ra** với lưới, chỉ bằng tham chiếu tới bảng gốc. Không ghi đè nội dung người dùng rà soát.
- Có **5.415 ô** được nối với ít nhất một nguồn bằng chứng trên. Các ô còn lại vẫn có kết quả **UNKNOWN**.
- Không có quan hệ nằm ngoài lưới trong lần chạy này. Không tạo nhãn 0/1 hoặc gán tập train/test. **44 bài kiểm tra đạt**.

## Các tệp

Trong `data/processed/assessment_grid/`:

| Tệp | Nội dung |
|---|---|
| `national_grid.csv` | Mã ô, gốc x/y, cạnh 1.000 m và cờ ô biên; CRS EPSG:32648. |
| `polygon_cell_relations.csv` | Diện tích giao, tỷ lệ diện tích đa giác, mã nguồn, năm liên quan và nhóm không gian cũ. |
| `point_coordinate_cell_relations.csv` | Quan hệ tọa độ–ô; giữ cửa sổ ngày, múi giờ và sai số vị trí nguồn. |
| `existing_review_cell_links.csv` | Liên kết chỉ đọc tới hàng trong bảng rà soát gốc. |
| `evidence_cells_wgs84.geojson` | Các ô có liên kết bằng chứng để mở trong QGIS. |
| `unresolved_relations.csv` | Quan hệ cần xử lý nếu nguồn không khớp lưới. |
| `summary.json` | Chính sách, số lượng và SHA256 nguồn/kết quả. |

Mã ô dùng gốc lưới (0,0) trong EPSG:32648. Ô có khoảng tọa độ nửa kín `[x,x+1000) × [y,y+1000)` khi gán điểm; đa giác chỉ nối ô có diện tích giao dương. Phiên bản lưới lưu trong mọi bảng quan hệ, bao gồm dấu vân tay ranh giới. GeoJSON chỉ là bản xem; tọa độ phẳng trong CSV xác định ô gốc.

## Điều kiện để có nhãn dự báo 24 giờ

Đa giác hiện chỉ có năm liên quan, không được tự chuyển thành ngày bão hoặc giờ xảy ra. Vết ảnh sau sự kiện có thể gồm vùng trượt/chảy, chưa khẳng định điểm khởi phát sạt lở. Điểm báo cáo sai số nhiều km không được tự thành nhãn cho một ô 1 km. Không có báo cáo cũng không chứng minh không sạt lở.

Để duyệt nhãn cần bằng chứng về vị trí trong đơn vị, cơ chế sạt lở do mưa, cửa sổ xảy ra và múi giờ; nhãn không xảy ra cần quan trắc đủ toàn ô và toàn cửa sổ với giới hạn phát hiện rõ ràng. Cập nhật bằng chứng không xảy ra ở `data/processed/non_event_review/review_queue.csv`, không sửa bản tham chiếu sinh tự động. Mọi ô chưa đủ bằng chứng giữ UNKNOWN.

Trước train còn cần tổng hợp biến cho chính ô cố định, ghép mưa quan trắc/dự báo theo thời điểm phát hành, xác minh dữ liệu đã sẵn có khi dự báo và thiết kế chia tập theo sự kiện cùng khoảng đệm không gian. Nhóm 10 km từ bước đa giác chưa phải phương án chia tập đầy đủ cho lưới này.

Lưới bám ranh giới nghiên cứu nguồn mở hiện có, không xác nhận đầy đủ phạm vi đảo/vùng lãnh thổ hoặc thay thế bản đồ pháp lý. Phải đối chiếu bộ ranh giới được dự án chấp nhận trước vận hành toàn quốc. ZIP không chứa bộ raster toàn quốc; cần chép riêng để chạy lại các bước trích xuất.
