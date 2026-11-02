# Rà soát bằng chứng sự kiện và ô chưa xác định

Đã sàng lọc ảnh cho **299 ô** thuộc **15 vùng**, tải **103 ảnh SCL** và tính **1.794 quan hệ ảnh–ô**. Đây là lượt đầu với tối đa ba granule gần nhất mỗi phía trong khoảng tìm 45 ngày, không phải kiểm tra hết mọi ảnh có thể dùng.

**15 ô** có ảnh ở cả hai phía được thuật toán SCL gán lớp bề mặt nhìn thấy trên ít nhất 95% ô. Đã tải **30 ảnh RGB** và xem trực quan toàn bộ 15 cặp ở Bát Xát, Đà Bắc, Mường Lát và Phù Yên. Tất cả vẫn giữ **HOLD/UNKNOWN**: có mây mỏng/mù, thay đổi bề mặt chưa phân biệt được nguyên nhân, hoặc chưa có quy trình/giới hạn phát hiện để kết luận không xảy ra. Không tạo nhãn âm mới.

## Kết quả có thể kiểm tra

- `data/processed/observation_review/scene_cell_quality.csv`: mã ảnh, thời điểm chụp, phía trước/sau và tỷ lệ từng nhóm SCL trên ô.
- `data/processed/observation_review/review_image_pairs.csv`: đủ 299 ô và cặp ảnh được chọn trong các ứng viên đã kiểm tra. 284 ô chưa đạt ngưỡng 95% ở cả hai phía trong lượt này; chưa kết luận không thể tìm ảnh tốt hơn.
- `data/processed/observation_review/previews/`: 30 GeoTIFF RGB có tọa độ, tám ảnh ghép để xem và bảng chỉ mục hàng. Ảnh ghép chỉ phóng to pixel, không tăng chi tiết.
- `observation_visual_screening.json`: 15 ghi chú xem ảnh bằng trợ lý, SHA256 ảnh nguồn; không phải xác minh chuyên gia/hiện trường độc lập. Bảng cặp ảnh sinh tự động không tự đánh dấu đã thẩm định; xem ghi chú riêng này.
- `data/raw/observation_review_sentinel2/`: catalog STAC gốc, SCL và metadata tải kèm dấu vân tay.
- `OBSERVATION_REVIEW_QA.json`: kiểm chứng toàn bộ dấu vân tay, thời gian chọn ảnh, bảng rà soát gốc không đổi và đối chiếu 20 dòng bằng lấy mẫu tâm ô độc lập.

`previews/contact_sheet_index.json` ghi mã ô tương ứng mỗi trang/hàng ảnh ghép. Mỗi hàng bên trái là ảnh trước, bên phải là ảnh sau. Các khoảng giữa ảnh rộng khoảng 15–60 ngày; không tự suy ra thời điểm thay đổi trong đúng một ngày. Ô Đà Bắc `486000_2311000` tương đối rõ nhưng có một mảng trống khả nghi khác nhau gần hành lang tuyến; chưa phân biệt được sạt lở với thay đổi sử dụng đất/công trình, nên không tự gán cả nhãn dương lẫn nhãn âm.

## Nguồn và giới hạn

Nguồn công khai: [Sentinel-2 L2A trên Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a). Phép thử GEE tại ô Bát Xát năm 2017 không có ảnh SR trong khoảng 30 ngày hai phía; PC có ảnh hồi cứu tương ứng. [Danh mục GEE](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED) cũng lưu ý độ phủ L2 năm 2017–2018 chưa toàn cầu.

SCL được lấy mẫu nearest-neighbour lên lưới 20 m của cả ô 1 km². Các lớp 4/5/6 được tính là bề mặt nhìn thấy; lớp 6 là nước, được ghi riêng. Bóng mây, mây, vùng tối, chưa phân loại, lỗi và thiếu không được tính vào tỷ lệ này. Đó là phân loại tự động, **không phải chứng nhận ảnh không mây hoặc không sạt lở**. Trường hợp Bát Xát có tỷ lệ SCL 100% nhưng RGB sau vẫn thấy các dải sáng mỏng, minh họa việc cần đọc ảnh thay vì tự biến ngưỡng mask thành nhãn.

Giới hạn thời gian chọn ảnh bao quanh cả cách hiểu ngày UTC và ngày địa phương Việt Nam: ảnh trước phải sớm hơn 17:00 UTC hôm trước ngày đầu, ảnh sau không sớm hơn 00:00 UTC hôm sau ngày cuối. Đây là khung chọn ảnh bảo thủ, không phải cửa sổ xảy ra hoặc giờ dự báo đã xác minh. Ảnh được xử lý lại nhiều năm sau sự kiện chỉ dùng đối chiếu bằng chứng hồi cứu, không dùng làm đầu vào có sẵn trước sự kiện.

## Hai hồ sơ ngày cần xử lý tiếp

Đã xếp ưu tiên **17 báo cáo ứng viên**, trong đó hai hồ sơ có ngày được bài nguồn đã đọc hỗ trợ. Bảng `data/processed/label_review_cases/report_review_priorities.csv` giữ nguồn, sai số vị trí và đề xuất nguyên ngày địa phương:

| Hồ sơ | Ngày nguồn hỗ trợ | Đề xuất cửa sổ UTC nếu hiểu là ngày Việt Nam |
|---|---|---|
| Châu Nga `reports:805` | 14/09/2016 | 13/09 17:00 đến 14/09 17:00 UTC |
| Phước Đồng `reports:4528` | 20/12/2016 | 19/12 17:00 đến 20/12 17:00 UTC |

Đây là **đề xuất**, chưa ghi đè giờ hoặc nhãn. Không tự suy “sáng sớm” thành 04:00–08:00 hoặc một khoảng cộng/trừ một giờ có vẻ chính xác. Vẫn cần vị trí đủ để gán đơn vị và đầu vào/dự báo khớp cửa sổ, có bằng chứng thời điểm sẵn có. Các ước lượng giờ có sẵn trong thư mục khác tiếp tục nằm ngoài nhãn train.

## Chạy lại và gói bổ sung

```text
pip install -r REVIEW_REQUIREMENTS.txt
python prepare_observation_review.py
python prepare_label_review_cases.py
python verify_observation_review.py
```

Mã dùng dữ liệu công khai, không cần Google hoặc Earthdata. Token đọc tài nguyên công khai chỉ giữ trong bộ nhớ; không lưu trong metadata hoặc gói chia sẻ. Bảng rà soát gốc vẫn giữ nguyên, mọi kết quả hiện tại UNKNOWN và `training_ready=False`. Gói bổ sung chỉ gồm mã, dữ liệu phục vụ rà soát này và các nguồn được chọn rõ ràng; không phải gói train đã có nhãn.

66 bài kiểm tra mã đạt trong lần triển khai. Bước tiếp theo là tìm ảnh rõ hơn cho các ô chưa đạt, thẩm định dấu vết với giới hạn phát hiện và thời gian quan trắc rõ ràng, đồng thời hoàn thiện vị trí/cửa sổ hai hồ sơ trên. Không tăng số nhãn bằng cách mặc định các ô không có báo cáo là không xảy ra.
