# Bổ sung bằng chứng nhãn — 03/11/2026

Đã tìm thêm nguồn khoa học cho **Làng Nủ, Đoàn 337 và hồ sơ Phú Cường có sẵn trong kho**. Đã tải được **một hình UAV có ranh giới do nhóm khảo sát công bố**, chuẩn bị ba cửa sổ dự báo ngày địa phương và giữ nguyên bộ train. Chưa tạo nhãn đã xác minh.

## Kết quả có thể kiểm tra

- [Hình UAV khảo sát Phú Cường, Hình 5](data/raw/label_validation_sources/khanh2022_fig5.png) từ Do và cộng sự (2022), DOI [10.1186/s40677-022-00206-5](https://link.springer.com/article/10.1186/s40677-022-00206-5). Hình phân biệt vùng trượt và vùng tích tụ, có thước tỷ lệ; tệp PNG thu được không có hệ tọa độ/GCP để ghép ngay vào lưới. Đây là bằng chứng bổ sung cho `reports:7020`, không phải một sự kiện mới.
- [Bảng nguồn và cửa sổ dự báo đề xuất](data/processed/label_validation_status/case_evidence_and_target_proposals.csv).
- [Đối chiếu Làng Nủ với số liệu công bố](data/processed/label_validation_status/lang_nu_external_comparison.json).
- `label_validation_evidence.json`: ghi rõ phần đã đọc qua công cụ tra cứu, phần tải được và giới hạn từng nguồn. `data/raw/label_validation_sources/manifest.json` giữ kết quả truy cập và SHA256.

Nghiên cứu [Automated Dating of Recent Landslides](https://www.mdpi.com/2072-4292/17/19/3270), Bảng 1 dòng A16, ghi diện tích Làng Nủ 70,12 ha và tọa độ tâm. Bản phác hiện có 69,445 ha, chênh khoảng **−0,96%**; hai tâm cách khoảng **46,9 m**. Tuy nhiên, tọa độ tâm công bố nằm ngoài phần polygon đang phác, điều có thể xảy ra với hình không lồi. Chưa lấy được polygon gốc để tính IoU. Sự gần nhau về diện tích/tâm và việc hai nghiên cứu cùng dùng ảnh vệ tinh **không xác minh được ranh giới**.

Nguồn [khảo sát 2022](https://link.springer.com/article/10.1186/s40677-022-00206-5) nêu Phú Cường xảy ra khoảng 01:00 ngày 12/10/2017; [chương sách 2025](https://link.springer.com/chapter/10.1007/978-3-031-89836-5_20) ghi rõ UTC+7 và trình bày ảnh UAV. Hai tài liệu có tác giả/dữ liệu chung, không được đếm thành hai phép đo độc lập. Nhận xét thác bên cạnh không sụp đổ chưa chứng minh toàn bộ ô 1 km không có sạt lở, nên chưa dùng làm mẫu âm.

## Cửa sổ 24 giờ đề xuất

Mục tiêu vẫn là dự báo trong 24 giờ tiếp theo. Có thể chọn lần dự báo **00:00 giờ Việt Nam**, với khoảng hiệu lực từ 00:00 đến 00:00 ngày kế tiếp. Đây là lựa chọn giao thức nghiên cứu, chưa áp dụng vào dữ liệu train; không phải khoảng thời gian xảy ra chính xác của sự kiện.

| Hồ sơ/ngày địa phương | Bắt đầu UTC | Kết thúc UTC, không bao gồm |
|---|---|---|
| Làng Nủ, 10/09/2024 | 09/09/2024 17:00 | 10/09/2024 17:00 |
| Đoàn 337, 18/10/2020 | 17/10/2020 17:00 | 18/10/2020 17:00 |
| Phú Cường, 12/10/2017 | 11/10/2017 17:00 | 12/10/2017 17:00 |

Các giờ khác nhau nhưng cùng ngày có thể cùng nằm trong một mục tiêu ngày này. Mâu thuẫn 01:05/01:25 của Đoàn 337 vẫn được giữ, không lấy trung bình hay tự đặt sai số. Phải trích lại mưa/forecast theo đúng lần dự báo đề xuất và kiểm tra dữ liệu thực sự có sẵn trước lúc đó; không dùng các bảng đặc trưng neo 00:00 UTC cũ như thể đã khớp.

## Phần chưa lấy được

Chưa có raster UAV gốc được gắn tọa độ, polygon khảo sát gốc, GCP hoặc mẫu âm đủ bằng chứng. Các tuyên bố dữ liệu của nghiên cứu chỉ ra cần yêu cầu tác giả cho một số dữ liệu gốc. Chưa gửi thư hay đăng nhập. Một nghiên cứu tín hiệu địa chấn là đầu mối để làm rõ giờ Làng Nủ, nhưng chưa lấy được bản gốc và waveform để kiểm tra nên chưa dùng thay giờ xảy ra.

Copernicus EMSR754 là hoạt động lập bản đồ ngập lụt; trang kích hoạt tải được chỉ là giao diện JavaScript. Chưa kiểm tra AOI hay lấy polygon sạt lở từ đó, không coi bản đồ ngập là bằng chứng không sạt lở.

Chrome không kết nối được với công cụ điều khiển; một số điểm tải tự động trả lỗi hoặc robots không hợp lệ. Vì vậy phần đọc được qua công cụ tra cứu được đánh dấu riêng, không giả làm bản toàn văn đã tải. Các hình/tài liệu chưa truy cập được không được tính là dữ liệu đã thu thập.

**Tiến độ:** đã bổ sung bằng chứng cho chặng 1/4. Còn cần kiểm tra hình học/vị trí, mẫu không sạt lở có quan sát và đầu vào có sẵn trước dự báo. Ba hồ sơ chưa đủ để huấn luyện và đánh giá mô hình dự báo toàn Việt Nam đáng tin cậy.
