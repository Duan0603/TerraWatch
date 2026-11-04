# Rà 9 điểm ưu tiên: kết quả và giới hạn

Ngày rà 04/11/2026. Đã xem đủ 5 bảng ảnh, ghép ranh giới tác động P-GIS lên ảnh Sentinel-2 trước/sau. Đây là rà ảnh của trợ lý, chưa phải thẩm định chuyên gia hoặc thực địa.

**9 điểm nằm trong 5 đa giác tác động, thuộc 3 ô lưới 1 km.** Không thể xem đây là 9 sự kiện độc lập để chia train/test. Ngay cả 5 đa giác cũng chưa được xác minh là 5 lần trượt độc lập.

| Đa giác nguồn | Chỉ số điểm kho 207 điểm | Nhận xét từ ảnh 10 m |
|---|---|---|
| 16 | 81, 175 | Thấy thay đổi bề mặt dọc một phần vùng tác động, rõ hơn gần 81; nhánh hẹp gần 175 kém rõ |
| 19 | 67, 72 | Thấy các dải đất lộ mới trùng một phần hành lang tác động |
| 20 | 80, 159, 176 | Vùng nâu mới trùng một phần; chưa tách được ba điểm thành ba lần trượt |
| 21 | 71 | Dải hẹp, ít pixel, biến đổi yếu; chưa xác minh ranh giới/cơ chế |
| 22 | 65 | Dải nâu hẹp hiện một phần; chưa xác minh khởi phát và toàn bộ diện tích |

Kết quả: **2 nhóm có thay đổi nhìn thấy dọc vùng tác động; 3 nhóm chỉ thấy một phần hoặc quá hẹp ở 10 m.** Đây là đánh giá theo nhóm; không tự động nâng mọi điểm trong nhóm thành điểm đã xác minh.

## Vì sao chưa đưa vào train dự báo 24 giờ?

Tất cả cặp ảnh hiện dùng là **14→29/11/2018**. Chúng hỗ trợ kiểm tra thay đổi bề mặt và liên hệ không gian với bản đồ nguồn; chúng không tự xác minh ngày xảy ra. Khoảng ảnh này có cả đợt mưa/sạt lở 18/11 và đợt 24–25/11 đã được ghi nhận trong báo cáo thời gian trước.

Nguồn P-GIS quy chiếu sự kiện 18/11 và ảnh sau 21/11. Điều này tăng giá trị bằng chứng cấp sự kiện, nhưng ảnh Planet gốc vẫn chưa lấy được để kiểm tra trực tiếp từng vùng. Không dùng thay đổi quan sát đến 29/11 để khẳng định tất cả đã xảy ra trước 21/11. Ranh giới tác động có thể bao gồm bùn lấp, khác vùng khởi phát.

Với mục tiêu nhãn theo ngày cho dự báo 24 giờ, không nhất thiết phải biết chính xác từng phút. Điều cần là đủ căn cứ gán đúng ngày và ô lưới theo định nghĩa nhãn, nhiều sự kiện độc lập, cùng ca âm có giám sát. Bộ ưu tiên hiện chưa đáp ứng các điều kiện đó. Thêm **0 nhãn NEXT24H đã xác minh, 0 nhãn âm**; giữ nguyên kho gốc.

## Tệp đã chuẩn bị

- `data/processed/pgis_priority_review/polygon_{16,19,20,21,22}_review.png`: mỗi bảng gồm ảnh trước, ảnh sau và ảnh sau kèm ranh giới nguồn/điểm kho. Phóng bằng nearest-neighbor, không tăng độ phân giải thực.
- `reviewed_priority_points.csv`: đủ 9 điểm, nhóm tác động, nhận xét và các cờ chưa sẵn sàng train.
- `summary.json`: nguồn ảnh, SHA256, nhóm và kết quả.
- `pgis_priority_visual_review.json`: nhận xét đã gắn với hash từng bảng ảnh để phát hiện ảnh bị thay đổi.

Chạy lại từ thư mục kit: `.venv\Scripts\python.exe prepare_pgis_priority_review.py`.

Bước tiếp theo có giá trị là tìm ảnh gần 18–21/11 hoặc tài liệu định vị/ngày riêng cho các vùng này; đồng thời tìm sự kiện độc lập và ca âm có quan trắc. Chỉ rà lại cùng cặp ảnh 14→29/11 không giải quyết được độ chính xác theo ngày.
