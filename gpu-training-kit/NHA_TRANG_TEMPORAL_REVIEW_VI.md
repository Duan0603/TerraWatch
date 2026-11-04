# Thu hẹp khoảng biến đổi ảnh Nha Trang — 04/11/2026

Đã tải thêm hai ảnh Sentinel-2 ngày 09/11 và 14/11/2018, xem lại cả **88 ứng viên đất lộ mới**. Có **54 ứng viên thuộc 16 ô 1 km** có thể dùng cặp 14–29/11 để mô tả khoảng chuyển tiếp ảnh khoảng **15 ngày**, thay cho cặp rộng 30–50 ngày trước đây. Đây vẫn là bằng chứng ảnh cho một đặc trưng bề mặt; chưa xác minh giờ/ngày sạt lở.

## Kết quả đọc lại

| Kết quả | Số ứng viên |
|---|---:|
| Vệt ứng viên chưa nhận ra rõ ở ảnh 14/11, thấy ở ảnh 29/11; khoảng chuyển tiếp có thể khoảng 15 ngày | 54 |
| Giữ cặp rộng hơn, chưa thu xuống khoảng 15 ngày | 19 |
| Ảnh trước gần hơn bị mây, sương mờ, vùng tối hoặc nhiễu màu hạn chế diễn giải | 12 |
| Không có cặp hai phía cùng đạt ngưỡng SCL tại điểm; giữ để kiểm tra | 3 |
| Tổng | 88 |

Không thay đổi các nhận xét gốc của lượt rà 207 điểm. Bảng mới ghi thêm đánh giá thời gian; không sửa dữ liệu nguồn hoặc tạo nhãn nhị phân.

- [Ảnh đối chiếu trang 1](data/processed/nha_trang_temporal_review/contact_sheets/nearer_01.png): bên trái là ảnh trước ở lượt cũ, giữa là ảnh trước gần hơn, phải là ảnh sau gần hơn.
- [Trang 7, gồm ứng viên 201 và 202](data/processed/nha_trang_temporal_review/contact_sheets/nearer_07.png).
- [Bảng đủ 88 ứng viên đã đọc lại](data/processed/nha_trang_temporal_review/reviewed_temporal_candidates.csv).
- [QA và dấu vết nguồn](data/processed/nha_trang_temporal_review/temporal_review_qa.json).

Vòng tròn vàng chỉ điểm danh mục. Ảnh dùng pixel gốc 10 m, phóng lớn để xem; chưa đo ranh giới hoặc độ chính xác vị trí.

## Cách chọn và kiểm tra

Từ 18 cảnh đã tải SCL, tại mỗi ứng viên chọn cảnh trước gần nhất và cảnh sau gần nhất có ít nhất 95% lớp đất theo SCL trong bán kính 100 m. Nếu không có một phía đạt ngưỡng thì hiển thị ảnh cũ để đối chiếu, đồng thời giữ cờ không đạt. Bán kính 100 m là quy ước kiểm tra chất lượng, không phải sai số nguồn đã được đo.

Có 63 ứng viên chọn được ảnh trước 14/11 theo SCL; 60 có cả hai phía đạt SCL với khoảng cách dưới 16 ngày. Sau khi đọc trực quan, sáu trong số 60 vẫn giữ vì chất lượng ảnh trước, còn 54 khoảng chuyển tiếp có thể dùng để nghiên cứu. Các cặp được chọn bằng SCL không tự trở thành bằng chứng thời gian đã xác minh.

Đã kiểm tra độc lập 173 lựa chọn phía có cảnh đạt ngưỡng bằng cách sắp thứ tự thời gian trực tiếp trên bảng chất lượng, không dùng phép nhóm DataFrame của mã tạo bảng. Ba phía còn lại không có cảnh đạt ngưỡng nên giữ ảnh dự phòng. Đã kiểm tra thời gian và SHA256 tất cả ảnh, bảng, mã nguồn, nhận xét liên quan. Nhận xét tám trang ảnh được ghim trong `nha_trang_temporal_review.json`.

Không nhận ra một vệt ở ảnh 14/11 chưa chứng minh ô 1 km không có sạt lở, chưa loại trừ đặc trưng nhỏ hoặc bị che khuất. Thấy vệt ở ảnh 29/11 cũng chưa chứng minh nó hình thành ngày 18/11 hay có đúng cơ chế sạt lở do mưa. Hai thời điểm chụp không phải giờ phát sinh đã đo. Chưa dùng ảnh sau làm biến đầu vào dự báo.

## Sản phẩm khẩn cấp bổ sung

Đã tải từ [đợt kích hoạt Sentinel Asia ngày 18/11/2018](https://sentinel-asia.org/EO/2018/article20181118VN.html): hai JPEG tổng hợp màu radar ALOS-2/PALSAR-2 của JAXA và một RAR đa giác ngập lụt của AIT. Bản tải và SHA256 nằm trong `data/raw/nha_trang_temporal_review/sentinel_asia_downloads.json`.

RAR chứa 979 hình học có `gridcode=1`, được trang nguồn mô tả là **ngập lụt**. Không coi chúng là sạt lở, không coi vùng ngoài đa giác là mẫu không sạt lở. Kiểm tra bằng Shapely cho 243 hình học hợp lệ và 736 hình học cần xem xét; chưa sửa hoặc sử dụng các hình học này trong nhãn. Tám thành phần giải nén khớp từng byte với nội dung RAR.

Hai JPEG radar đã được xem trực quan, nhưng chưa có tham chiếu không gian hoặc ngày đo được kiểm chứng để gán ô/ngày cho bài toán này. Ngày công bố sản phẩm 21/11 không tự là giờ quan trắc. Các sản phẩm này chưa bổ sung được mẫu âm 24 giờ. Đây là kết quả kiểm tra những sản phẩm cụ thể vừa tải, không phải kết luận mọi nguồn công khai đều thiếu mẫu âm.

## Chạy lại

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python refine_nha_trang_temporal.py
.venv\Scripts\python audit_nha_trang_temporal.py
```

Cần kết quả rà 207 điểm, bảng chất lượng 18 cảnh, nguồn ảnh, nhận xét trực quan và bản chụp nguồn khớp hash. Bước audit còn cần RAR AIT cùng các thành phần đã giải nén và `tar` để kiểm tra từng byte. Nếu cặp ảnh thay đổi, cần đọc lại trang bị thay đổi trước khi cập nhật nhận xét. Không thay đổi trạng thái sẵn sàng huấn luyện: hiện chưa có nhãn mới theo 24 giờ hay mẫu âm đã xác minh từ lượt này.
