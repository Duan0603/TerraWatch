# Nhãn 0 đã có trong dữ liệu tác giả: dùng được ở đâu?

Ngày 05/11/2026. Đã tách dữ liệu có sẵn, không tải bộ dữ liệu mới và không train thêm.

**Có 543 nhãn 0 do tác giả cung cấp**, cùng 218 nhãn 1 trong bốn nhóm inventory quy chiếu một ngày. Chúng sử dụng đơn vị **sườn dốc của tác giả**, không phải lưới 1 km của dự án. Đây là hai loại đơn vị khác nhau.

| Ngày quy chiếu nguồn | Nhãn 1 nguồn | Nhãn 0 nguồn | Tổng |
|---|---:|---:|---:|
| 03/08/2018 | 20 | 8 | 28 |
| 18/11/2018 | 25 | 15 | 40 |
| 12/10/2020 | 24 | 125 | 149 |
| 18/10/2020 | 149 | 395 | 544 |
| Tổng | 218 | 543 | 761 |

Nhãn 0 biểu thị không có điểm sạt lở được lập bản đồ giao với sườn dốc đã chọn, theo phương pháp và bộ lọc mưa của tác giả. Không phải nhãn do ta tự tạo từ UNKNOWN. Tuy nhiên, nó chưa tự xác nhận không có sạt lở trong một ô 1 km/ngày được giám sát đủ.

## Thiếu chính xác phần nào?

Ma trận công bố không chứa tọa độ hoặc hình học sườn dốc, chỉ có `su_ID` và các biến đã tổng hợp. Do đó:

- Có thể dùng cả hai lớp để tái lập/thử nghiệm hồi cứu trên đơn vị nguồn, như benchmark đã chạy.
- Chưa thể chuyển 543 nhãn 0 này sang các ô 1 km đang có mưa/GFS. Ghép theo ngày, thứ tự hàng hoặc độ giống nhau của địa hình sẽ tạo liên kết không có căn cứ.
- Cần polygon/crosswalk `su_ID`, mã hoặc metadata xác định ngày lịch của F1–F30, cùng phạm vi/thời gian và tiêu chí lập bản đồ hỗ trợ nhãn 0.

Không cần đòi hỏi mọi nhãn đều có quan trắc thực địa liên tục. Điều cần là mô tả phương pháp, phạm vi và độ đầy đủ đủ để đánh giá nhãn theo mục tiêu nghiên cứu. Các giới hạn phải được giữ rõ, không đổi benchmark hồi cứu thành tuyên bố đã xác minh dự báo 24 giờ.

## Quyết định về lượt train tiếp theo

Không train thêm một GRU chỉ để tạo cảm giác tiến độ: nếu chia theo thời gian Aug2018 / Nov2018 / Oct2020 và giữ hai ngày tháng 10 cùng tập, bộ này chỉ có 28 / 40 / 693 dòng. Tập train chỉ gồm một ngày nguồn và 28 dòng, không đủ cơ sở để kỳ vọng một phép đánh giá deep learning tổng quát. Không phá ràng buộc bằng cách trộn ngẫu nhiên các sườn dốc giữa các tập.

Gói thử nghiệm 2.759 dòng và các checkpoint trước vẫn giữ nguyên. Bộ NEXT24H theo ô/ngày chưa được thêm nhãn 0 hoặc nhãn đã xác minh.

## Đã chuẩn bị

- `data/processed/author_single_day_source_labels/author_source_labels.csv`: đủ 761 dòng, giữ 89 cột gốc và thêm metadata về nguồn/giới hạn.
- `author_source_negatives.csv`: 543 dòng nhãn 0 nguồn.
- `cohort_day_comparison_not_crosswalk.csv`: chỉ so sánh tổng theo ngày với nhóm 449 ô/ngày; không phải ánh xạ sườn dốc–ô lưới.
- `summary.json`: số liệu và SHA256.
- [Bản nháp yêu cầu tác giả](AUTHOR_DATA_REQUEST_DRAFT.md): xin đúng hình học, mốc thời gian và căn cứ nhãn còn thiếu, không xin ảnh Planet bị hạn chế quyền. Chưa gửi.

Chạy lại: `.venv\Scripts\python.exe prepare_author_source_labels.py`. Nguồn ZIP được pin commit/SHA256 như benchmark cũ; không thay đổi dữ liệu tác giả hoặc bảng 299 UNKNOWN.
