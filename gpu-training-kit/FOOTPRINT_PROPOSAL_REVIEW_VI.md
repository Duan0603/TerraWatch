# Đối chiếu đề xuất dùng lưới Footprint — 05/11/2026

Đã tái tính trực tiếp bằng `python audit_footprint_proposal.py`. Kết quả nằm tại `data/processed/footprint_proposal_audit/`. Không thay đổi nhãn hay bộ train hiện có.

## Kết quả số lượng

| Phạm vi | Ô có điểm khởi phát nguồn | Ô không có điểm cùng huyện, footprint ≥95% và lớp nền ≥95% |
|---|---:|---:|
| 15 huyện | 2.518 | 9.593 |
| Bốn nhóm một ngày | 454 | 1.365 |
| Đã có đầu vào đủ phủ trong bảng context hiện tại, bốn ngày | 425 | 65 |

454 là đếm trực tiếp ô giao footprint có điểm; bộ dương qua giao thức hiện tại có 449 ô/ngày. Hai phạm vi lọc khác nhau, không thay thế số này bằng số kia. Nha Trang lần lượt 56/55; Hướng Hóa 308/304; cả hai cách đều còn tổng 425 ô có context đủ phủ. Trong CSV nguồn, Hướng Hóa có tên `Huong Hua`.

1.365 và 9.593 là số trước lọc khoảng cách. Chưa áp dụng điều kiện cách điểm ≥1 km; chưa xác nhận đủ mưa/GFS theo từng ô bổ sung. Có raster trên ổ đĩa cho phép thử trích xuất mà không cần tải lại, nhưng vẫn phải kiểm tra NoData sau trích xuất. Không được coi ô không có điểm cùng huyện là không có điểm từ mọi nguồn/huyện hoặc không có vùng trượt chảy đi qua.

## Điều chỉnh kết luận trước đây

Không cần `su_ID` của tác giả để tự xây bộ dữ liệu lưới 1 km riêng từ kiểm kê điểm và Footprint. Thiếu hình học `su_ID` chỉ cản việc chuyển chính các nhãn theo đơn vị sườn dốc của tác giả hoặc tái lập chính xác phương pháp đó. Email vẫn hữu ích, nhưng phản hồi tác giả không phải điều kiện bắt buộc cho mọi thử nghiệm mới.

Footprint là ranh ảnh sử dụng lập kiểm kê. Bài nguồn, phần 3, xác định rõ mục đích này; phần 2.4 và 4 mô tả điểm khởi phát suy từ độ cao, hiệu chỉnh thủ công và hạn chế bỏ sót diện tích/vệt trượt. Bảng `grid_extent_relations.csv` để trống `visible_surface_fraction` và nhãn. Vì vậy diện tích giao ảnh 95% không đồng nghĩa quan sát không mây 95%, hay xác minh không sạt lở theo ngày. Không cần đòi quan trắc hiện trường mọi ô; có thể dùng nhãn proxy từ kiểm kê với giả định và sai số được công bố.

Tài liệu gốc đã lưu: `data/raw/lower_mekong_paper_text.txt`, phần 2.3–4; DOI https://doi.org/10.1002/gdj3.145. Ngày ảnh từng huyện trong `lmr_image_date_review.json` và `counts.csv`. Khoảng ảnh ngắn nhất vẫn 19 ngày; một số huyện dài nhiều tháng/năm, nên không tự chứng minh mỗi điểm xảy ra đúng ngày đợt mưa được gán.

## Hai phương án phù hợp với dữ liệu

**A: thử nghiệm hồi cứu theo bốn ngày nguồn.** Có thể dựng nhãn thử `mapped_presence=1` và `background_proxy=0`, giữ riêng `verified_next24h_label` trống; không ghi đè UNKNOWN hiện tại. Công bố giả định kiểm kê, dùng định nghĩa mục tiêu là điểm khởi phát, lọc vùng/độ phủ và khoảng cách theo giao thức cố định. Đây là kết quả phân biệt điểm đã lập kiểm kê với nền được lấy mẫu, chưa là chứng minh hiệu quả cảnh báo 24 giờ. Nếu lấy mẫu nền, cần ghi xác suất lấy mẫu và không diễn giải xác suất mô hình như tần suất thực tế.

Chia theo thời gian giữ 08/2018 ở train, 11/2018 ở validation, 10/2020 ở test; giữ 12 và 18/10/2020 cùng nhóm do lịch sử 168h chồng lấn. Đưa 2020 vào train để thử chuyển vùng được phép nhưng là phép đánh giá ngoài vùng/hồi cứu về quá khứ, không phải kiểm định dự báo tương lai. Ba nhóm thời gian ít, phải báo giới hạn này.

**B: thêm kiểm kê nhiều ngày làm dữ liệu yếu.** Có thể dùng huấn luyện với mục tiêu theo khoảng sự kiện hoặc mô hình xử lý ngày xảy ra chưa biết, tách protocol_tier và kết quả riêng. Không biến nhãn theo khoảng thành nhãn một ngày bằng ngày mưa cực đại hoặc ngày cuối đợt. Tìm ngày cực đại dùng phần mưa tương lai, dễ gây rò rỉ nếu diễn giải là dự báo phát hành trước ngày đó. Mở rộng thành 23 ngày cũng không tự tạo 23 sự kiện độc lập. Bộ validation/test bốn ngày vẫn là nhãn nguồn có giả định, chưa thành chuẩn ngày đã xác minh chỉ nhờ tách tập.

Hướng ngắn nhất để có thêm thí nghiệm là A với nhãn proxy rõ ràng, trước hết kiểm tra mô hình nền đơn giản và cách chia nhóm. Hướng B cần đổi cách biểu diễn nhãn nhiều ngày; gắn cờ đơn thuần không giải quyết sai ngày. Mục tiêu xác nhận NEXT24H vẫn cần bằng chứng ngày và khả năng sẵn có đầu vào tại thời điểm phát hành.
