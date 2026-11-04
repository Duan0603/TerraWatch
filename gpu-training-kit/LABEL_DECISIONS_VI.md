# Chốt quy tắc nhãn cho giai đoạn 2017–2020

Ngày 05/11/2026. Chỉ dùng nguồn đã tải; không tìm thêm website, không sửa dữ liệu gốc và chưa chia train/validation/test.

**Đã tách 449 ô/ngày có bằng chứng dương theo quy chiếu của nguồn khỏi 7.022 ô/ngày UNKNOWN.** Trong nhóm 449, có 425 ô/ngày đủ độ phủ toàn bộ đầu vào nghiên cứu. Đây là phân loại bằng chứng, chưa xác minh các nhãn vật lý NEXT24H.

## Quy tắc đã áp dụng

| Trường hợp | Quyết định |
|---|---|
| Điểm mapped đã qua kiểm kê, không có cờ giữ lại, nguồn quy chiếu đúng một ngày và liên kết vào ô/ngày đang xét | `source_evidence_label=1`, trạng thái `SOURCE_ATTRIBUTED_POSITIVE` |
| Kiểm kê kéo dài nhiều ngày | Giữ UNKNOWN từng ngày; không lấy ngày cuối hoặc toàn bộ các ngày làm nhãn 1 |
| Báo chí hoặc bản ghi bổ sung chưa xác minh điểm/ngày riêng | Không tự nâng vào nhóm dương theo quy tắc mapped |
| Không có điểm, không có báo cáo, ảnh nhìn yên ổn hoặc trường GIS bằng 0 | UNKNOWN, không phải nhãn 0 |
| Có bằng chứng giám sát đủ vùng/thời gian và giới hạn phát hiện cho ô/ngày | Có thể xét nhãn 0 sau thẩm định; hiện chưa có mẫu đạt |

`source_evidence_label=1` chỉ có nghĩa: nguồn công bố quy chiếu điểm mapped liên kết với ô này vào ngày đó. Sai số vị trí, ngày riêng từng điểm và múi giờ vẫn được giữ là chưa xác minh. Cột `verified_next24h_label` luôn trống và `training_ready=False`; không chép nhãn bằng chứng sang nhãn huấn luyện đã xác minh.

Một nhãn dương theo ngày không nhất thiết cần giờ chính xác tới phút hoặc UAV. Điều cần là đủ căn cứ về ngày địa phương, cơ chế và việc gán sự kiện vào đơn vị không gian, với độ bất định phù hợp.

## Nhóm có bằng chứng dương từ nguồn

| Ngày nguồn | Điểm nguồn | Ô/ngày | Đủ độ phủ đầu vào |
|---|---:|---:|---:|
| 03/08/2018 | 301 | 42 | 41 |
| 18/11/2018 | 202 | 55 | 38 |
| 12/10/2020 | 116 | 48 | 48 |
| 18/10/2020 | 971 | 304 | 298 |
| Tổng | 1.590 | 449 | 425 |

Các số là bằng chứng và ô/ngày, không phải số trận mưa hoặc sự kiện độc lập. Điểm chung một ô/ngày chỉ tạo một dòng bằng chứng dương; tất cả liên kết nguồn vẫn được giữ.

Hai ngày 12 và 18/10/2020 phải giữ cùng nhóm phụ thuộc tạm thời: lịch sử mưa 168 giờ của chúng chồng lấp 24 giờ. Không chia ngẫu nhiên các điểm vào train/test. Đây là ràng buộc bảo thủ về phụ thuộc, chưa xác nhận tên cơn bão hay toàn bộ các lần trượt độc lập. Chưa chốt split.

Nhóm UNKNOWN hiện tại được chọn quanh bằng chứng sự kiện, không phải mẫu nền đại diện toàn lãnh thổ/ngày. Không biến nhóm này thành lớp âm hoặc giả định có thể áp dụng positive-unlabeled learning mà không kiểm tra giả thiết lấy mẫu.

## Phần còn thiếu đã xác định rõ

- Nhãn 0 được quan trắc đủ và xác minh ngày/ô cho các nhãn dương. Không có nhãn 0 đạt để tạo bộ phân loại nhị phân NEXT24H chuẩn từ tập hiện tại.
- Bằng chứng phiên bản/thời điểm đầu vào thực sự sẵn có trước mốc dự báo. Đủ độ phủ không thay thế điều kiện này.
- Nhóm sự kiện và split đã thẩm định sau khi nhãn được chấp nhận theo giao thức nghiên cứu.

Vì vậy chưa xuất `train.csv`. Có thể dùng nguồn tác giả cho benchmark hồi cứu đã chạy; chưa được trình bày benchmark đó như kết quả dự báo trước 24 giờ. Nếu yêu cầu mô hình đúng mục tiêu NEXT24H, phần nhãn còn thiếu cần dữ liệu giám sát hoặc thẩm định từ đơn vị sở hữu dữ liệu, theo [bản yêu cầu đã soạn](DATA_REQUEST_24H_VI.md). Không cần tiếp tục mua GPU hay mở rộng danh sách website để vượt qua điều kiện này.

## Tệp để kiểm tra và bàn giao

Trong `data/processed/label_decisions_2017_2020/`:

- `all_label_decisions.csv`: đủ 7.471 ô/ngày 2017–2020 có GFS khớp giờ.
- `source_positive_cohort.csv`: 449 ô/ngày có bằng chứng dương theo nguồn, độ phủ và phần cần xác minh.
- `source_positive_evidence_links.csv`: đủ 1.590 điểm, tọa độ, nguồn trích dẫn, ngày nguồn, múi giờ và ngày ảnh trước/sau.
- `source_positive_day_summary.csv`: bảng tổng hợp bốn ngày.
- `summary.json`: quyết định và checksum.

`label_protocol_2017_2020.json` là giao thức cố định; chạy lại bằng `.venv\Scripts\python.exe prepare_label_decisions.py`. Kiểm tra quy tắc: `.venv\Scripts\python.exe -m unittest test_label_decisions -q`.

Gói dữ liệu 5,45 GB ngày 04/11 được giữ nguyên như snapshot. Bản cập nhật nhãn ngày 05/11 được bàn giao riêng, không cần tải lại các raster lớn.
