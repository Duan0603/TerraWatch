# Kiểm tra mốc thời gian và ý nghĩa chuỗi mưa

Ngày 04/11/2026. Đã đọc và xem trực quan các trang 3–5 của [bài công bố đầy đủ](https://ris.utwente.nl/ws/portalfiles/portal/464944077/1-s2.0-S1569843224003911-main.pdf), đối chiếu notebook 14 ngày và toàn bộ 2.759 dòng CSV trong ZIP nguồn cố định. Không train thêm, không thay nhãn hoặc sửa thời điểm nguồn.

**Kết luận: bộ này dùng được cho benchmark hồi cứu đã chạy; chưa thể chuyển trực tiếp thành bộ dự báo 24 giờ bằng cách đổi tên hoặc dịch các cột.** Không có bằng chứng đủ để khẳng định F30 chứa mưa tương lai; cũng chưa đủ bằng chứng xác nhận từng giá trị đã sẵn có trước giờ phát hành dự báo.

## Đã xác minh được gì?

- Nguồn mưa là CHIRPS theo ngày, khác nguồn IMERG theo giờ của bộ dữ liệu Việt Nam đang thu thập.
- `_max` là giá trị lớn nhất của các pixel mưa giao với slope unit. `_sum` là tổng theo không gian có trọng số phần pixel giao nhau; không phải tổng mưa nhiều ngày và không tự coi là lượng mưa trung bình của ô lưới 1 km. Tổng tích lũy theo thời gian được tác giả xây dựng riêng.
- Notebook chọn cột vị trí 50,52,…,76 cho max và 51,53,…,77 cho sum: đúng **F17→F30**, tức 14 bước cuối trong chuỗi chỉ số 30 bước. Chưa có mã trích xuất lịch ngày để xác minh ngày lịch tương ứng F1/F30.
- Tác giả mô tả cửa sổ mưa trước ngày quy chiếu. Với sự kiện nhiều ngày, tác giả chọn **ngày cuối đợt** làm ngày quy chiếu; `eventDate` trong CSV khớp ngày cuối ở đủ 9 nhóm.
- Nhãn 0 là slope unit không giao điểm sạt lở được lập bản đồ, sau bước lựa chọn theo mưa mạnh; không phải xác nhận không sạt lở trong một ngày được quan trắc liên tục.

## Quy mô ảnh hưởng trong bảng đang train

| Nhóm | Khoảng ngày nguồn | Số mẫu CSV |
|---|---|---:|
| 1 | 02–03/08/2017 | 236 |
| 2 | 23–28/08/2017 | 58 |
| 3 | 10–11/10/2017 | 885 |
| 4 | 23–24/06/2018 | 469 |
| 5 | 03/08/2018 | 28 |
| 6 | 27/08–01/09/2018 | 350 |
| 7 | 18/11/2018 | 40 |
| 8 | 12/10/2020 | 149 |
| 9 | 18/10/2020 | 544 |

**1.998 mẫu thuộc nhóm nhiều ngày.** 761 mẫu còn lại thuộc nhóm một ngày theo công bố, gồm 218 nhãn 1 và 543 nhãn 0 nguồn; ngày ở cấp inventory chưa xác minh riêng từng slope unit. Không nâng 761 mẫu này thành nhãn ngày đã xác minh.

Toàn bộ tập train 2017 của benchmark hiện nằm trong ba nhóm nhiều ngày. Chỉ bỏ các nhóm nhiều ngày sẽ làm mất toàn bộ tập train hiện tại; không thể giữ nguyên cách chia rồi gọi bộ còn lại là sẵn sàng dự báo.

Ví dụ rủi ro, **chưa phải chứng minh rò rỉ thực tế**: nếu F30 là ngày D−1 và nhóm 2 dùng D=28/08 làm mốc, cửa sổ có thể chứa 23–27/08. Một lần trượt xảy ra từ 23/08 sẽ có bốn ngày sau ngày xảy ra nằm trong chuỗi. Không được gán mẫu này thành sự kiện chắc chắn của 28/08. Bảng máy đọc lưu riêng các kịch bản này, không ghi timestamp giả vào dữ liệu.

## Những thứ chưa được nguồn cung cấp

1. Thời điểm bắt đầu/kết thúc tích lũy và múi giờ của từng cột F1–F30.
2. Phiên bản CHIRPS đã dùng, thời điểm công bố và dữ liệu thực sự có sẵn ở mỗi lần phát hành dự báo lịch sử. Thời điểm quan trắc và thời điểm sản phẩm sẵn có là hai thông tin khác nhau. [Danh mục Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY) hiện ghi sản phẩm v2 Final; thông tin đó không tự chứng minh CSV đã dùng đúng phiên bản/as-issued nào.
3. Hình học hoặc tọa độ slope unit để tái trích xuất mưa/ghép chính xác với lưới 1 km của dự án. `su_ID` không thay thế được tọa độ và không cùng hệ định danh `unit_id` của dự án.
4. Bằng chứng ngày riêng từng mẫu và âm tính có giám sát để đánh giá NEXT24H.

Phát hiện kiểm kê phụ: bài ghi tổng 2.759 mẫu nhưng hai số lớp 1.572 và 1.172 chỉ cộng thành 2.744. CSV thực tế có 1.587 nhãn 0 và 1.172 nhãn 1, tổng 2.759. Giữ CSV nguyên trạng, không tự sửa 15 dòng theo số trong bài.

## Quyết định triển khai

Giữ hai mô hình đã train là benchmark hồi cứu. Không tiếp tục tối ưu chúng rồi gắn nhãn dự báo 24 giờ. Chưa tạo bộ train NEXT24H từ bảng nguồn này.

Để làm đúng mục tiêu dự án, cần dựng bảng cửa sổ mới từ nguồn có tọa độ, ngày đủ căn cứ và thời điểm dữ liệu sẵn có. Theo lịch ngày Việt Nam đã đề xuất: phát hành 00:00 ngày D (17:00 UTC ngày trước), lịch sử 168 giờ kết thúc đúng lúc phát hành, nhãn thuộc 24 giờ tiếp theo; mọi dữ liệu quan trắc/dự báo đầu vào phải có `available_at` không muộn hơn lúc phát hành. Đây là quy tắc dựng dữ liệu, chưa phải khẳng định sản phẩm hiện có đáp ứng quy tắc.

Không dùng mưa thực đo của 24 giờ mục tiêu làm dự báo mưa đầu vào. Địa hình/đất có thể tái dùng sau khi ghép đúng tọa độ và đơn vị; không ghép theo mã slope unit chưa có hình học. Phần thiếu cần giải quyết là dữ liệu/thời gian, tăng GPU không giải quyết được.

## Tệp và tái lập

- `data/raw/gru_temporal_audit/lim_2024_published.pdf`: PDF công khai đã tải, kèm biên nhận URL/SHA256.
- `data/processed/gru_temporal_audit/inventory_temporal_audit.csv`: đủ 9 nhóm và khoảng ngày nguồn.
- `row_temporal_eligibility.csv`: đủ 2.759 dòng với cờ thời gian chưa xác minh, không phải CSV huấn luyện.
- `notebook_rain_selection.json`: đoạn mã notebook làm bằng chứng chọn F17–F30.
- `summary.json`: số liệu, quyết định và hash nguồn/đầu ra.
- `temporal_source_review.json`: các dữ kiện đã đối chiếu từ bài, giữ bằng chứng và phần chưa rõ riêng biệt.

Chạy từ thư mục thử nghiệm: `python audit_temporal.py` (cần bộ kit chứa PDF nguồn đã tải). Không thay đổi các checkpoint, ngưỡng, mưa gốc hoặc bảng 299 UNKNOWN.
