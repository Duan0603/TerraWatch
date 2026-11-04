# Tiến độ tới lượt train đầu tiên

Cập nhật 04/11/2026. Mục tiêu giữ nguyên: dự báo sạt lở trong 24 giờ tới trên lãnh thổ Việt Nam.

| Chặng | Trạng thái | Điều kiện hoàn tất |
|---|---|---|
| 1. Xác minh nhãn | **ĐANG LÀM** | Có ca dương xác minh phù hợp ngày/vị trí, ca âm có căn cứ giám sát, đủ sự kiện độc lập để chia tập |
| 2. Ghép đầu vào và chia tập | Đã có dữ liệu nền và mã nghiên cứu; chưa qua cổng dự báo | Mưa/địa hình/đất ghép đúng giờ phát hành, kiểm tra dữ liệu thực sự sẵn có lúc dự báo, tách sự kiện/vùng/thời gian tránh rò rỉ |
| 3. Đóng gói và chạy thử GPU | Chưa hoàn tất | Bộ dữ liệu và cấu hình cố định, chạy thử đọc batch/forward/backward/checkpoint trên máy thuê |
| 4. Train và đánh giá | Chưa bắt đầu lượt train dự báo được xác minh | Huấn luyện, chọn ngưỡng trên validation, đánh giá test độc lập và lưu mô hình/báo cáo |

**Hiện vẫn ở chặng 1/4**, không có phần trăm hoàn thành đáng tin cậy. Dữ liệu nền đã thu thập không đồng nghĩa đã đủ dữ liệu huấn luyện.

Mới nhất: tải được 48 đa giác tác động Nha Trang 2018; 20/207 điểm kho sạt lở nằm trong vùng tác động, gồm 9 điểm có bằng chứng ảnh thay đổi khả dĩ trong khoảng 15 ngày. Chưa xác minh ngày riêng từng điểm, chưa thêm nhãn NEXT24H hoặc âm tính. Xem [báo cáo đối chiếu](PGIS_NHA_TRANG_AUDIT_VI.md).

Bước tiếp theo cụ thể: ưu tiên rà 9 điểm giao nhau bằng ảnh trước/sau gần sự kiện và nguồn thời gian; tiếp tục bổ sung các sự kiện độc lập cùng ca âm có giám sát. Chỉ chuyển sang chặng 2 khi có bộ nhãn đủ căn cứ và thiết kế chia tập khả thi; chưa hẹn ngày train khi cổng này chưa đạt.
