# Ranh giới ứng viên Làng Nủ và Đoàn 337 — 03/11/2026

Đã phác polygon từ ảnh Sentinel-2 10 m cho **cả hai khu vực**, đối chiếu ảnh trước, hai ảnh sau và cao độ DEM. Đây là **vùng biến đổi bề mặt ứng viên**, chưa phải ranh giới sạt lở được chuyên gia hoặc khảo sát thực địa xác minh.

| Khu vực | Diện tích bản phác | Những gì đã khoanh |
|---|---:|---|
| Làng Nủ | Khoảng **69,4 ha** | Phần nhìn thấy của vùng trượt, đường di chuyển và tích tụ; loại hai mảng cây còn sót. Chưa khoanh toàn bộ phạm vi phía hạ lưu. |
| Đoàn 337 | Khoảng **4,8 ha** | Dải đất trống mới gần ghim tham chiếu, dừng trước vùng nhà/đường khó phân biệt. Không gán mọi thay đổi trong khu vực cho vụ tháng 10/2020. |

Hai diện tích này **không phải diện tích khởi phát**, diện tích thiệt hại chính thức hay phép đo đã hiệu chỉnh sai số.

## Xem kết quả

- Làng Nủ: [ảnh ranh giới trên ba thời điểm](data/processed/lang_nu_delineation/candidate_comparison.png), [GeoJSON WGS84 cho QGIS](data/processed/lang_nu_delineation/candidate_wgs84.geojson).
- Đoàn 337: [ảnh ranh giới trên ba thời điểm](data/processed/doan337_delineation/candidate_comparison.png), [GeoJSON WGS84 cho QGIS](data/processed/doan337_delineation/candidate_wgs84.geojson).

Đường xanh là bản phác; các vòng bên trong Làng Nủ là vùng cây được loại ra. Đường cam là mép cần kiểm tra thêm. Từng thư mục kết quả còn có `uncertain_edges.geojson`, `candidate_image_quality.csv`, `terrain_samples.csv`, `boundary_sensitivity.csv`, `grid_relations.csv` và `summary.json` chứa SHA256 nguồn/đầu ra.

## Đối chiếu đã làm

- Ảnh trước của Làng Nủ là 26/07/2024; hai ảnh sau là 04/10 và 03/11/2024. Dải biến đổi lớn xuất hiện ở cả hai ảnh sau. Mây/bóng cạnh đầu tây nam và đoạn chuyển sang lòng dẫn cũ phía đông bắc vẫn làm ranh giới khó xác định.
- Ảnh trước Đoàn 337 là 02/10/2020; hai ảnh sau là 25/01 và 14/02/2021. Dải đất trống tồn tại ở hai ảnh sau, nhưng khoảng cách ảnh tới 115 ngày không loại trừ thi công, khắc phục hay sự cố khác.
- Bốn điểm DEM minh họa trong mỗi polygon có cao độ giảm khoảng **647 → 178 m** ở Làng Nủ và **748 → 680 m** ở Đoàn 337. Điều này hỗ trợ cách đọc hướng địa hình; không xác nhận vị trí đứt trượt, nguyên nhân hay chuyển động thực tế. DEM không thay thế đo đạc tại hiện trường.
- Polygon Làng Nủ giao với 5 ô nghiên cứu 1 km; polygon Đoàn 337 giao 1 ô. Đã kiểm tra các mã ô thuộc đúng phiên bản lưới hiện có và tổng diện tích giao khớp diện tích polygon. **Sáu liên hệ này chưa phải nhãn dương.**

## Độ nhạy và phần chưa xác minh

Nếu co/nới polygon theo khoảng cách 10 m, diện tích Làng Nủ thay đổi khoảng **−12%/+12%**, Đoàn 337 khoảng **−24%/+25%**. Với 20 m, mức thay đổi còn lớn hơn. Đây chỉ là kịch bản độ nhạy khi vẽ; **không phải** khoảng tin cậy, sai số GPS hay độ chính xác của bản đồ.

Chưa xác minh riêng ranh giới khởi phát, toàn bộ vùng tác động, sai số vị trí hoặc giờ xảy ra. Polygon không được ghép vào bộ train, không tạo nhãn âm, không sửa nhãn hoặc raster cũ. Các mâu thuẫn giờ trong báo cáo nguồn vẫn giữ nguyên.

Để duyệt làm nhãn cần đối chiếu bản phác với ảnh/bản đồ khảo sát gốc hoặc ảnh có độ phân giải cao hơn, chỉnh các mép chưa chắc và xác minh khoảng thời gian. Sau đó mới xét đơn vị không gian và nhãn dự báo 24 giờ; bộ train vẫn cần mẫu không sạt lở được kiểm chứng và quy tắc đầu vào sẵn có tại thời điểm dự báo.

## Chạy lại và chuyển máy

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python delineate_event_candidates.py --config lang_nu_delineation.json
.venv\Scripts\python delineate_event_candidates.py --config doan337_delineation.json
```

Lệnh cần ảnh/SCL đã tải, DEM và lưới gốc trong dự án. Các đỉnh polygon được lưu theo mép pixel của ảnh tham chiếu đã khóa SHA256; không tự sửa hình học lỗi. Rà soát trực quan là của trợ lý, không phải chứng nhận chuyên môn.

Gói `geosentry-event-outline-review.zip` ở thư mục dự án chứa bản vẽ, ảnh chồng ranh giới, bảng, mã và kiểm kê hash để **xem xét** trên máy khác. Gói này không chứa lại toàn bộ ảnh nguồn/DEM/lưới để chạy lại quy trình; cần dùng kho dự án gốc hoặc các gói dữ liệu trước đó khi tái tạo.
