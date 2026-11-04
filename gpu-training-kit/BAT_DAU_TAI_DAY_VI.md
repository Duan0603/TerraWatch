# Trạng thái dữ liệu và cách dùng bản hiện tại

Cập nhật 04/11/2026. Đây là trang trạng thái chính, thay cho việc đọc lần lượt các báo cáo theo lịch sử tìm kiếm.

Cập nhật nhãn 05/11/2026: đã [chốt giao thức và tách 449 ô/ngày có bằng chứng dương từ nguồn](LABEL_DECISIONS_VI.md), trong đó 425 đủ độ phủ đầu vào. 7.022 ô/ngày khác vẫn UNKNOWN. Chưa có nhãn âm đủ căn cứ; bảng này không tự trở thành bộ train NEXT24H. Gói dữ liệu 04/11 giữ nguyên, bản cập nhật nhãn bàn giao riêng.

Đã [tách riêng 543 nhãn 0 và 218 nhãn 1 của tác giả](AUTHOR_SOURCE_LABELS_VI.md) trong bốn nhóm một ngày. Những nhãn này có thật trong bộ nguồn, nhưng thiếu hình học `su_ID` để ghép sang ô 1 km và chưa đủ metadata thời gian. Đã soạn [yêu cầu dữ liệu cụ thể](AUTHOR_DATA_REQUEST_DRAFT.md), đã gửi tới Jana Lim ngày 05/11/2026 bằng ducduancute@gmail.com ([biên nhận](AUTHOR_DATA_REQUEST_SENT.json)); đang chờ phản hồi, không cần tiếp tục tìm dàn trải hoặc train lại chỉ với 28 mẫu train của phép chia theo ngày này.

**Đã có mô hình GRU thử nghiệm chạy được. Chưa có bộ nhãn đủ căn cứ để xác nhận mô hình dự báo sạt lở 24 giờ toàn Việt Nam.** GPU không phải phần đang thiếu.

## Dữ liệu đã thu thập và xử lý

| Phần | Trạng thái hiện tại |
|---|---|
| Mưa quốc gia | 346 tháng, 01/01/1998 đến trước 28/10/2026; raster gốc có 7 giờ thiếu. Đã tạo bản vá nghiên cứu riêng dùng đủ 14 granule Late cho cả 7 giờ |
| Địa hình và đất | Đã trích xuất toàn lưới nghiên cứu 336.388 ô 1 km; 294.367 ô đạt độ phủ ≥95% cho cả năm biến. Giữ NoData còn lại theo nguồn |
| Đầu vào căn giờ 24 giờ | 7.486 cửa sổ ứng viên; 7.471 có GFS khớp đúng khoảng; 7.211 đủ độ phủ toàn bộ biến nghiên cứu |
| Mô hình thử | GRU đã train CPU 21 epoch; thử bỏ một đặc trưng thêm 22 epoch. Chất lượng cảnh báo chưa đạt, không dùng vận hành |
| Nhãn NEXT24H đã xác minh | 0 mẫu đủ toàn bộ điều kiện của bộ dữ liệu dự báo; không tự biến UNKNOWN thành 0 |

Mưa sau vá là **biến thể hồi cứu có nguồn Late được ghi rõ**, không phải lịch sử đồng nhất Final và không phải chứng cứ dữ liệu đã sẵn có trước dự báo. Không thay đổi raster gốc trên máy.

## Ba phần thực sự chưa giải quyết được

1. **Nhãn theo ô/ngày:** ngày và vị trí đủ căn cứ; cả sự kiện xảy ra và khoảng không xảy ra được quan sát đủ. Danh sách không có báo cáo không thay thế nhãn không sạt lở. Ngày xảy ra rõ có thể đủ cho mục tiêu theo ngày; không đòi hỏi chính xác từng phút hay UAV cho mọi mẫu.
2. **Khả năng sẵn có của đầu vào lịch sử:** bản dữ liệu, lần dự báo và thời điểm có thể nhận được sản phẩm trước giờ phát hành. Giờ quan trắc/khởi tạo không tự xác nhận điều này.
3. **Giới hạn nguồn:** 15 cửa sổ cũ 2007–2016 chưa có mưa dự báo đúng các mốc giờ đang dùng; một phần lớp đất/địa hình có NoData thật. Có thể giữ các cửa sổ/ô đó ngoài tập nghiên cứu đầu tiên, không cần trì hoãn mọi thí nghiệm để lấp bằng giá trị giả.

Sau khi nhãn và đầu vào được chấp nhận theo giao thức nghiên cứu, mới chốt chia tập theo thời gian/sự kiện/vùng rồi train NEXT24H. Chưa công bố độ chính xác dự báo từ số lượng tệp đã tải.

## Vì sao tìm thêm nhiều nhưng chưa đủ nhãn?

Các nguồn tìm thêm gần đây chủ yếu là kiểm kê sau thiên tai, ảnh thay đổi hoặc tổng hợp tác động. Chúng giúp tìm vị trí/ngày cần xem xét, nhưng không cung cấp cùng lúc nhãn và độ đầy đủ giám sát theo từng ô/ngày. Một số dữ liệu gốc trong các công bố chỉ được cung cấp khi yêu cầu tác giả. Không thể hứa rằng tiếp tục quét website sẽ lấy đủ phần đó.

Đã rà thêm **toàn bộ bản xuất Việt Nam trên [UNDRR DesInventar](https://www.desinventar.net/DesInventar/download_base.jsp?countrycode=vnm)**: 1.470 hồ sơ đa thiên tai (1989–2019), trong đó 60 hồ sơ sạt lở (1991–2008). Cả 60 có tọa độ 0/0 và trống huyện/xã. Đã tải ZIP, kiểm tra CRC, giữ bảng tỉnh/ngày làm bối cảnh; không thay tọa độ bằng tâm tỉnh để tạo nhãn. Những bản ghi khác cũng không được coi là nhãn âm.

Phần quan trắc còn thiếu cần được cung cấp/xác nhận bởi đơn vị sở hữu dữ liệu hoặc nhóm khảo sát. [Bản yêu cầu dữ liệu đã soạn](DATA_REQUEST_24H_VI.md) liệt kê đúng các trường cần xin. Đã gửi yêu cầu riêng tới tác giả Jana Lim theo nội dung người dùng duyệt; chưa gửi yêu cầu tới đơn vị quan trắc khác.

## Bản vá mưa 7 giờ

`data/processed/rain_late_patch_v1/` chứa hai tháng thay thế và `manifest.json`. Giờ UTC được vá:

- 01/06/2026: 05:00–06:00.
- 19/10/2026: 05:00–06:00 và 17:00–22:00.

Mỗi giờ tính từ hai trường cường độ 30 phút: `0,5 × rate_1 + 0,5 × rate_2`, đơn vị mm. Danh tính Late, thời gian và hash cả 14 nguồn được kiểm tra. Bản xuất Earth Engine lệch nhẹ tâm lưới gốc; dùng ánh xạ pixel gần nhất một-một với độ lệch dưới 0,001°, ghi rõ độ lệch từng nguồn. Không lấy trung bình không gian hay nội suy để lấp mưa thiếu.

Đã kiểm tra hai tệp raster gốc không đổi, 1.361 band không bị vá giữ nguyên giá trị và 21 phép đọc pixel độc lập khớp. Ngoài miền địa lý có dữ liệu của raster gốc vẫn giữ NaN. Cả hai tháng vá vẫn là đầu vào hồi cứu, không tự trở thành đầu vào vận hành.

## Chuyển sang máy thuê

Gói `geosentry-research-current-20261104.zip` được tạo bằng danh sách tệp chọn rõ ràng: raster quốc gia, hai tháng vá riêng, các nguồn Late dùng vá, bảng cửa sổ hiện tại, GFS, lớp nền quốc gia, bản ghi nguồn và mã liên quan. Không kèm môi trường ảo, Git, mật khẩu, token hoặc tệp đăng nhập. Không gọi đây là gói đã đủ nhãn train NEXT24H.

Sau khi giải nén, dùng `effective_raster_catalog.json` để chọn raster nghiên cứu: hai tháng có bản vá trỏ tới thư mục biến thể; các tháng khác trỏ tới raster gốc. Tên và hash từng tệp được lưu trong `TRANSFER_CURRENT_MANIFEST.json`. Chưa sửa mặc định các script lịch sử đang pin hash raster gốc.

- Xem đầu vào hiện tại: `data/processed/next24h_local_day_gfs_context/candidate_context_with_gfs.csv`.
- Chạy benchmark đã có: xem `experiments/vietnam_gru_benchmark/README_VI.md`.
- Giữ các nhãn/khả năng sẵn có đang thiếu: không đổi chúng sang 0 hoặc thời điểm giả để vượt bộ kiểm tra.

Các báo cáo chi tiết chỉ dùng khi cần truy vết: [căn giờ](NEXT24H_LOCAL_DAY_VI.md), [GFS](LOCAL_DAY_GFS_VI.md), [nguồn IMERG](GAP_PRODUCT_IDENTITY_VI.md), [chẩn đoán mô hình](experiments/vietnam_gru_benchmark/DIAGNOSIS_VI.md).
