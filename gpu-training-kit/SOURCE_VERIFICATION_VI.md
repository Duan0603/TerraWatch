# Đối chiếu bài báo gốc — 02/11/2026

Đã thử truy cập 116 URL nguồn: tải được HTML của 31 URL, 85 URL chưa truy cập được trong lượt tải này. HTTP 200 chỉ xác nhận lấy được trang, không xác nhận đúng bài, nội dung sự kiện hoặc nhãn. Một số đường dẫn VietNamNet cũ được phục hồi qua đường dẫn bài hiện tại; không dùng tài khoản, cookie hay vượt đăng nhập.

Đã đọc và ghi nhận 7 bản ghi từ 6 bài của nhà xuất bản, lưu SHA256 của từng trang làm căn cứ tái lập. Đây là đối chiếu bài báo bằng trợ lý, chưa phải xác minh hiện trường độc lập.

| Bản ghi | Kết quả đọc nguồn |
|---|---|
| `reports:805` | Châu Nga, Nghệ An: nguồn ghi xảy ra sớm ngày 14/09/2016; ngày xuất bản 15/09 không phải ngày xảy ra. Chưa có giờ chính xác. |
| `reports:4528` | Phước Đồng, Nha Trang: nguồn mô tả sáng 20/12/2016, khoảng 4 giờ. Giữ mức xấp xỉ, không coi 04:00 là giờ đo chính xác. |
| `reports:6040` | Hàng Vịnh, Cà Mau: sửa ngày liên quan từ 28/06 sang 27/06/2017; nguồn mô tả thứ Ba trước khi đăng thứ Tư. Vẫn giữ để kiểm tra cơ chế sạt bờ sông. |
| `reports:9584` | Hiệp Tùng, Cà Mau: cùng lỗi lệch một ngày và cùng nguồn với bản ghi trên; không tính là xác nhận độc lập. |
| `reports:1422` | Mỹ Hội Đông, An Giang: nguồn hỗ trợ sáng 22/04/2017, chưa hỗ trợ đúng 10:00 và chưa chứng minh nguyên nhân mưa trực tiếp. |
| `reports:5911` | Thanh Lương, Thừa Thiên Huế: nguồn đăng thứ Hai 10/10/2016 và mô tả thứ Sáu trước đó, hỗ trợ 07/10. Có yếu tố bờ sông/khai thác cát, cần kiểm tra phạm vi bài toán. |
| `reports:11017` | TP.HCM: nguồn hỗ trợ đêm 01/07/2015, chưa chứng minh đúng 23:00; sạt bờ sông được giữ riêng. |

Ngày danh mục gốc, giờ danh mục và tọa độ gốc không bị sửa trong GeoJSON. Các cột ngày đã đối chiếu, ghi chú, URL mới và cờ kiểm tra nằm trong CSV dẫn xuất. Múi giờ sự kiện vẫn là suy luận theo địa điểm và văn cảnh địa phương; múi giờ xuất bản không tự động chứng minh múi giờ đồng hồ sự kiện.

Đã bổ sung loại sạt lở và bối cảnh địa hình vào kiểm tra. Có 19 báo cáo mang loại sạt bờ sông hoặc bối cảnh phía trên sông: tạm giữ để xem xét cơ chế và phạm vi; không kết luận mọi trường hợp đều không do mưa. Điều này chuyển thêm 7 ứng viên trước đây sang nhóm cần kiểm tra.

## Đầu ra hiện tại

- `source_evidence_reviews.json`: 7 ghi nhận và SHA256 trang nguồn.
- `data/raw/label_source_pages/manifest.json`: các lần truy cập, đường dẫn chuyển hướng và trạng thái.
- `data/raw/label_source_pages/record_source_access.csv`: ánh xạ bản ghi với trang nguồn; không phải bảng nhãn đã xác minh.
- `data/processed/label_audit/source_reviewed_records.csv`: 7 bản ghi đã đối chiếu, kèm ngày gốc và ngày dẫn xuất.
- `data/processed/research_features/candidate_features.csv`: bảng đặc trưng đã chạy lại sau rà soát.

Còn 10.577 ứng viên hồi cứu, trong đó 10.454 dòng đủ đặc trưng và 123 dòng thiếu. Có 2.386 bản ghi giữ để kiểm tra. Không có nhãn âm mới được tạo. Chưa đủ bằng chứng cho bộ train supervised dự báo 24 giờ.

## Chạy lại

```powershell
python fetch_label_sources.py
python audit_labels.py
python prepare_research_features.py
python prepare_non_event_review.py
python -m unittest discover -p "test_*.py" -v
```

Bản ghi đối chiếu chỉ được áp dụng khi bản chụp nguồn khớp SHA256 đã lưu; thiếu hoặc khác bản chụp sẽ giữ bản ghi để kiểm tra. Cache tải thành công được tái sử dụng. Các trang chưa truy cập được có thể thử lại sau; không gọi chúng là đã mất vĩnh viễn. Bảng kiểm tra mẫu không sạt lở đã có người điền được bảo vệ khỏi ghi đè.

Nguồn đã đối chiếu: [Nghệ An](https://vietnamnet.vn/en/two-dead-five-missing-in-landslide-in-nghe-an-E163787.html), [Nha Trang](https://e.vnexpress.net/news/news/4-killed-as-landslide-buries-houses-in-central-vietnam-3516126.html), [Cà Mau](https://vietnamnet.vn/en/landslide-continues-to-ravage-southernmost-province-E181085.html), [An Giang](https://vietnamnet.vn/en/houses-collapse-after-landslide-in-an-giang-E177118.html), [Thừa Thiên Huế](https://vietnamnet.vn/en/landslides-threaten-thua-thien-hue-households-E164959.html), [TP.HCM](https://vietnamnet.vn/en/hcm-city-properties-slide-into-river-after-landslide-E134892.html).
