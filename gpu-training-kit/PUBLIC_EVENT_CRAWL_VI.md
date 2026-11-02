# Thu thập tin sạt lở công khai — 03/11/2026

Đã kiểm tra **59 URL**, lấy được HTML của 36 trang và phần nội dung của **26 bài**. Sau khi đọc đối chiếu, đã lập **11 hồ sơ ứng viên từ 8 bài chính**. Đây là đợt thu thập có giới hạn, chưa bao phủ toàn bộ Việt Nam.

## Mở kết quả

- `data/processed/public_event_crawl/case_candidates.csv`: địa danh, ngày ứng viên, giờ được nguồn tường thuật, ngày đăng riêng biệt, URL và điểm cần xác minh.
- `data/processed/public_event_crawl/case_source_relations.csv`: liên kết hồ sơ với bài nguồn và mã SHA256.
- `data/processed/public_event_crawl/article_candidates.csv`: toàn bộ 59 URL, gồm cả URL không truy cập được.
- `data/raw/public_event_crawl/`: HTML, nội dung bài, đoạn dẫn và robots.txt lưu trên máy này. Dữ liệu nằm ở đây, không phải thư mục raster và chưa xuất lên Drive.

| Nhóm hồ sơ | Ngày địa phương ứng viên | Số hồ sơ |
|---|---|---:|
| Làng Nủ | 10/09/2024 | 1 |
| Các đường tại Phúc Khánh | Đêm 12–13/09/2025 | 1 tổng hợp nhiều điểm |
| Thôn 1 Trà Leng | 28/10/2020 | 1 |
| Tăk Đoàn, Trà Leng | 06–07/11/2020 | 1 tổng hợp, cần xét cơ chế bờ sông |
| Xóm Khanh, Phú Cường | 12/10/2017 | 1, có thể trùng reports:7020 |
| Lũng Súng, Lũng Nọi, Lũng Lỳ, Khuổi Ngọa | 09/09/2024 | 4 cùng một báo cáo Cao Bằng |
| Đèo Bảo Lộc | 30/07/2023 | 1 |
| Khu đóng quân Đoàn 337, Hướng Hóa | 18/10/2020 | 1, cần đối chiếu kho hiện có |

11 hồ sơ không đồng nghĩa 11 sự kiện mới độc lập hay 11 đợt mưa độc lập. Một số nguồn đăng lại tin của báo khác; các tin cứu hộ và kỷ niệm cũng có thể kể lại cùng vụ. Các địa danh lịch sử được giữ theo nguồn. Bài Cao Bằng có mâu thuẫn tên huyện trong nội dung, đã gắn cờ để kiểm tra.

## Những gì chưa đủ để train dự báo 24 giờ

**Chưa tạo nhãn train nào.** Ngày và giờ tường thuật chưa được xác minh ngoài nguồn; chưa có tọa độ điểm khởi phát, sai số vị trí, phép ghép ô 1 km hay cửa sổ dự báo đã duyệt. Có bài nêu mưa trong vùng nhưng chưa chứng minh cơ chế tại từng điểm. Tin không nói có sạt lở không được dùng làm mẫu âm.

Bước tiếp theo là đối chiếu 11 hồ sơ với kho hiện có, tìm tài liệu/ảnh định vị điểm khởi phát và xác minh khoảng thời gian, rồi mới xét gán nhãn dương. Mẫu âm vẫn cần bằng chứng quan sát đủ chất lượng. Chưa thay đổi raster mưa, dữ liệu train hay mô hình.

## Cách chạy

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python crawl_public_events.py
.venv\Scripts\python prepare_public_event_cases.py
.venv\Scripts\python -m unittest test_public_crawl test_public_event_cases
```

Lệnh đầu đọc danh sách miền/URL trong `public_crawl_sources.json`, kiểm tra robots.txt, giới hạn 64 URL, tối đa 12 URL mỗi miền và một bước theo liên kết. Lệnh hai kiểm tra SHA256 của toàn bộ nguồn đã dùng, kiểm tra các đoạn bằng chứng rồi xuất hồ sơ. Chạy lại có thể cập nhật kiểm kê và bằng chứng nguồn; nên sao lưu thư mục kết quả nếu muốn giữ nguyên một lần thu thập.

Không dùng tài khoản Google, cookie hay mật khẩu. Trang chặn robots hoặc robots không hợp lệ được bỏ qua; miền trả 401/403/429 được dừng. Đã bỏ qua nội dung video không có phần bài viết, trang danh sách, cảnh báo chưa xảy ra và giờ/tọa độ của sự cố khác xen trong bài.

`geosentry-public-event-review.zip` ở thư mục dự án chứa mã, bảng dữ kiện và mã kiểm tra để chuyển máy; không chứa toàn văn báo, HTML, tài khoản hoặc raster. Bản nguồn đầy đủ vẫn ở máy này để kiểm tra.
