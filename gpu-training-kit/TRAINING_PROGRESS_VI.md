# Tiến độ tới lượt train đầu tiên

Cập nhật 04/11/2026. Mục tiêu giữ nguyên: dự báo sạt lở trong 24 giờ tới trên lãnh thổ Việt Nam.

Cập nhật 05/11: đã [chốt giao thức nhãn 2017–2020](LABEL_DECISIONS_VI.md) trên dữ liệu có sẵn. 449 ô/ngày có bằng chứng mapped một ngày từ nguồn (425 đủ độ phủ đầu vào), 7.022 ô/ngày UNKNOWN; chưa có nhãn âm được quan sát đủ. Giữ nguồn dương chưa xác minh riêng với nhãn NEXT24H, chưa xuất train.csv hoặc chia tập.

| Chặng | Trạng thái | Điều kiện hoàn tất |
|---|---|---|
| 1. Xác minh nhãn | **ĐANG LÀM** | Có ca dương xác minh phù hợp ngày/vị trí, ca âm có căn cứ giám sát, đủ sự kiện độc lập để chia tập |
| 2. Ghép đầu vào và chia tập | Đã có dữ liệu nền và mã nghiên cứu; chưa qua cổng dự báo | Mưa/địa hình/đất ghép đúng giờ phát hành, kiểm tra dữ liệu thực sự sẵn có lúc dự báo, tách sự kiện/vùng/thời gian tránh rò rỉ |
| 3. Đóng gói và chạy thử GPU | Chưa hoàn tất | Bộ dữ liệu và cấu hình cố định, chạy thử đọc batch/forward/backward/checkpoint trên máy thuê |
| 4. Train và đánh giá | Chưa bắt đầu lượt train dự báo được xác minh | Huấn luyện, chọn ngưỡng trên validation, đánh giá test độc lập và lưu mô hình/báo cáo |

**Hiện vẫn ở chặng 1/4**, không có phần trăm hoàn thành đáng tin cậy. Dữ liệu nền đã thu thập không đồng nghĩa đã đủ dữ liệu huấn luyện.

**Đã có lượt train thử riêng:** tìm được bảng dữ liệu/mã GRU công bố cho Việt Nam, clone và kiểm tra đủ 2.759 mẫu; triển khai benchmark riêng, train CPU 21 epoch, lưu/nạp checkpoint thành công. Có lệnh chạy CUDA và gói chuyển máy thuê tại [thư mục thử nghiệm](experiments/vietnam_gru_benchmark/README_VI.md). Đây là benchmark hồi cứu, không phải đã hoàn thành chặng train NEXT24H được xác minh. Ngưỡng validation của lượt đầu báo dương toàn bộ test, nên chưa dùng cảnh báo.

Đã [chẩn đoán và chạy phép thử bỏ đặc trưng đứt gãy](experiments/vietnam_gru_benchmark/DIAGNOSIS_VI.md): ngưỡng tối đa F1 gần với báo dương mọi mẫu, có độ lệch đặc trưng lớn ở nhóm validation 7. Bản bỏ đặc trưng train 22 epoch, chỉ đánh giá validation; vẫn báo dương 99,21%, chưa khắc phục được vấn đề. Giữ nguyên checkpoint/ngưỡng/test bản đầu. Cần kiểm tra ý nghĩa và thời điểm các đầu vào trước khi train tiếp; chưa cần tăng tài nguyên GPU.

Đã [đối chiếu toàn văn và mã nguồn về chuỗi mưa](experiments/vietnam_gru_benchmark/TEMPORAL_AUDIT_VI.md): notebook dùng F17→F30, nhưng không có ánh xạ ngày lịch/as-issued; 1.998 mẫu thuộc nhóm nhiều ngày, 761 mẫu thuộc nhóm một ngày cấp inventory và chưa được xác minh thành nhãn NEXT24H. Không thể đổi trực tiếp benchmark thành mô hình dự báo. Bước tiếp theo phải dựng các cửa sổ mới theo tọa độ, thời gian và mức sẵn có, thay vì tiếp tục chỉnh ngưỡng trên bảng này.

Đã [dựng lại cửa sổ theo mốc 00:00 Việt Nam](NEXT24H_LOCAL_DAY_VI.md): 7.486 ô/ngày ứng viên từ 2.956 cửa sổ cũ, đủ 168 giờ mưa cho mọi dòng; 7.218 dòng đủ cả mưa và địa hình/đất. GFS hiện có: 27 ngày khác cửa sổ mục tiêu, 11 ngày chưa có bản tương ứng. Giữ dự báo/nhãn/mức sẵn có trống và `training_ready=False`; không tự tạo nhãn từ các ngày được mở rộng. Đã kiểm tra 15 test, 475.916 giá trị chồng lấp và 180 lần lấy mẫu raster gốc.

Đã [lấy thêm các trường GFS để ghép đúng cửa sổ](LOCAL_DAY_GFS_VI.md): 138 trường cho 23 ngày (2017–2020), ghép được dự báo đúng khoảng cho 7.471 ứng viên; 7.211 dòng đủ độ phủ toàn bộ đầu vào nghiên cứu. 15 ngày/15 ứng viên cũ 2007–2016 chưa có các mốc giờ cần dùng trong kho đã kiểm tra, giữ thiếu. Kiểm tra 20 test, 13.639 pixel dự báo và 45 phép đối chiếu ô/ngày đạt. Nhãn và thời điểm sản phẩm thực sự sẵn có vẫn chưa xác minh; chưa có mẫu đủ điều kiện train NEXT24H.

Mới nhất: tải được 48 đa giác tác động Nha Trang 2018; 20/207 điểm kho sạt lở nằm trong vùng tác động, gồm 9 điểm có bằng chứng ảnh thay đổi khả dĩ trong khoảng 15 ngày. Chưa xác minh ngày riêng từng điểm, chưa thêm nhãn NEXT24H hoặc âm tính. Xem [báo cáo đối chiếu](PGIS_NHA_TRANG_AUDIT_VI.md).

Đã rà tiếp đủ 9 điểm giao nhau: thực tế thuộc 5 vùng tác động và 3 ô lưới; 2 vùng có thay đổi nhìn thấy dọc vùng tác động, 3 vùng chỉ thấy một phần/dải hẹp ở 10 m. Tất cả vẫn dùng cặp ảnh 14→29/11, chưa xác minh ngày riêng từng điểm. Xem [kết quả rà ưu tiên](PGIS_PRIORITY_REVIEW_VI.md).

Bước tiếp theo cụ thể: tìm ảnh gần 18–21/11 hoặc tài liệu định vị/ngày riêng từng vùng, tiếp tục bổ sung sự kiện độc lập và ca âm có giám sát. Chỉ chuyển sang chặng 2 khi có bộ nhãn đủ căn cứ và thiết kế chia tập khả thi; chưa hẹn ngày train khi cổng này chưa đạt.
