# Rà ảnh tại 207 điểm Nha Trang — 04/11/2026

Đã xem ảnh trước/sau tại toàn bộ **207 điểm** của kiểm kê Nha Trang, [Figshare 14199227](https://doi.org/10.6084/m9.figshare.14199227), CC BY 4.0. Có **88 điểm có dấu hiệu đất lộ mới gần điểm nguồn**, thuộc **27 ô lưới 1 km**. Đây là ứng viên biến đổi bề mặt do trợ lý đọc ảnh, chưa phải xác nhận cơ chế sạt lở, điểm khởi phát, ranh giới hoặc ngày xảy ra của từng điểm.

## Kết quả đọc ảnh

| Nhận xét trực quan | Số điểm |
|---|---:|
| Có dải/vệt đất lộ mới hoặc mở rộng gần điểm nguồn | 88 |
| Mây, sương mờ hoặc vùng tối hạn chế đọc ảnh | 88 |
| Đất trống/đường/công trình/vết cũ khiến diễn giải chưa rõ | 18 |
| Chưa phân biệt được biến đổi đủ rõ ở độ phân giải 10 m | 13 |
| Tổng | 207 |

119 điểm giữ chưa rõ **không trở thành mẫu không sạt lở**. Một số dải biến đổi có thể liên quan dòng chảy, xói mòn, công trình hoặc các tác động khác. Chưa gán tên một hiện trường trong tin báo cho một điểm GIS chỉ dựa vào sự gần nhau hoặc tên địa phương.

- [Ảnh phóng lớn: điểm 5, 20, 29, 65](data/processed/nha_trang_point_review/focus_01.png).
- [Ảnh phóng lớn: điểm 81, 84, 116, 136](data/processed/nha_trang_point_review/focus_02.png).
- [Ảnh phóng lớn: điểm 162, 175, 194, 201](data/processed/nha_trang_point_review/focus_03.png).
- [Ví dụ vùng tối, đặc trưng đã có trước và biến đổi mới](data/processed/nha_trang_point_review/focus_04.png).
- [Bảng đọc đủ 207 điểm](data/processed/nha_trang_point_review/visually_reviewed_points.csv).
- [GeoJSON điểm đã đọc để mở bằng QGIS](data/processed/nha_trang_point_review/screened_points.geojson).

Vòng tròn vàng chỉ điểm nguồn, không phải đường bao khối trượt. Ảnh phóng lớn dùng pixel gốc 10 m; tăng kích thước hiển thị không tăng độ phân giải.

## Ảnh và chất lượng

Đã truy vấn 36 cảnh Sentinel-2 L2A tại Planetary Computer từ 01/10/2018 đến trước 03/01/2019 UTC. Giữ 18 cảnh phủ đủ hộp bao điểm, tải 18 lớp SCL và tính **3.726 quan hệ điểm–cảnh** trong vùng tròn bán kính 100 m quanh mỗi điểm. Bán kính này là vùng đọc chất lượng, không phải sai số vị trí thực nghiệm của nguồn.

Chọn bốn ảnh RGB phủ khu vực, hai ảnh mỗi phía, ưu tiên số vùng điểm có ít nhất 95% lớp đất nhìn thấy theo SCL, rồi độ gần thời gian. Tại từng điểm, chọn cặp tốt nhất trong bốn ảnh đó. Đây không phải khẳng định cặp tối ưu trong mọi cảnh có thể có. Loại toàn bộ ngày địa phương 18/11 khỏi hai phía trước/sau.

| Phía | Ngày chụp UTC |
|---|---|
| Trước | 15/10/2018, 30/10/2018 |
| Sau | 29/11/2018, 04/12/2018 |

140 điểm có cả hai vùng tròn đạt 95% lớp đất theo SCL. Trong đó **55 điểm vẫn bị giữ sau đọc trực quan**; SCL cao chưa bảo đảm ảnh đủ rõ hoặc có dấu hiệu biến đổi. Trong 88 ứng viên trực quan có 85 điểm đạt ngưỡng SCL ở cả hai phía; ba điểm còn lại có biến đổi nhìn thấy nhưng cần lưu ý chất lượng vùng lân cận.

Các cặp Sentinel đã chọn cách nhau khoảng **30–50 ngày**. Ngày sự kiện khu vực 18/11/2018 được hỗ trợ bởi [hai bản chụp bài báo đã đối chiếu](nha_trang_regional_evidence.json), nhưng chưa chứng minh mọi vệt mới trong khoảng ảnh đều xảy ra ngày này. 207 điểm cùng một kiểm kê khu vực không tương đương 207 đợt mưa độc lập.

Tất cả điểm thuộc 56 ô quốc gia. 43/88 ứng viên nằm cách mép ô dưới 100 m. Đây là tiêu chí ưu tiên kiểm tra độ nhạy khi gán ô; không coi 100 m là sai số nguồn đã đo, không dịch hoặc nhân bản điểm sang ô bên cạnh để tạo nhãn.

## Kiểm tra tái lập

Nhận xét được ghim theo ID nguồn, cặp cảnh, SHA256 ảnh đối chiếu và bản tổng kết đầu vào trong `nha_trang_visual_review.json`. Bốn ảnh phóng lớn được tạo lại và hash khớp. Kiểm tra độc lập **828 vùng điểm–cảnh** của bốn ảnh đã chọn bằng lấy mẫu trực tiếp raster SCL gốc đều khớp.

Phần SCL mới biến đổi trực tiếp tọa độ tâm pixel sang raster gốc để tránh khác biệt tại ranh lớp do phép biến đổi xấp xỉ của warp. QA không gọi hàm lấy vùng tròn hoặc hàm crop của bước tạo bảng. Không thay đổi các hàm ảnh dùng chung hoặc dữ liệu raster/nhãn cũ.

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python prepare_nha_trang_point_review.py
.venv\Scripts\python finalize_nha_trang_point_review.py
```

Cần các nguồn/lưới đã lưu trong kho và bản truy vấn `data/raw/nha_trang_point_review/sentinel_catalog.json`. Thiếu hash hoặc thay đổi cặp ảnh làm bước chốt báo lỗi; cần đọc lại ảnh bị thay đổi trước khi cập nhật nhận xét. Các URL ký tạm thời để đọc ảnh không được lưu hoặc ghi log.

Kết quả và [QA](data/processed/nha_trang_point_review/visual_review_qa.json) nằm trong `data/processed/nha_trang_point_review/`. Chưa tạo nhãn nhị phân hay chạy train. Bước còn thiếu để dùng 27 ô là kiểm chứng liên hệ thời gian/loại biến đổi, bằng chứng không sạt lở phù hợp và đầu vào sẵn có tại thời điểm phát dự báo.
