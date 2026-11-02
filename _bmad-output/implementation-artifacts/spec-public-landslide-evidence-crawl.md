---
title: 'Thu thập bằng chứng sạt lở từ website công khai'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'one-shot'
---

# Thu thập bằng chứng sạt lở từ website công khai

## Intent

**Problem:** Cần bổ sung bằng chứng về ngày và địa điểm sạt lở phục vụ mục tiêu dự báo 24 giờ. Báo chí có thể hỗ trợ nhưng chứa tin cảnh báo, tin lặp, sự cố xen kẽ và thời gian đăng không phải thời gian xảy ra.

**Approach:** Thu thập có giới hạn trên các website công khai, tuân thủ robots và phản hồi truy cập, không dùng tài khoản. Lưu nguồn và SHA256 trên máy; đọc đối chiếu 11 hồ sơ từ 8 bài, giữ nguyên trạng thái chưa xác minh, không tạo nhãn dương/âm hay tọa độ suy đoán. Kết quả đợt đầu: 59 URL, 26 bài có nội dung. Toàn bộ 81 kiểm thử đạt; kiểm tra chuỗi nguồn và ZIP CRC/SHA256 đạt. Đã vá các phát hiện về chuyển hướng/robots, www và kiểm tra nguồn hồ sơ phải thuộc lần thu thập hiện hành; không có mục hoãn lại.

## Suggested Review Order

1. [Kết quả và giới hạn](../../gpu-training-kit/PUBLIC_EVENT_CRAWL_VI.md) — mở bảng và biết phần còn thiếu.
2. [Các hồ sơ đã đọc](../../gpu-training-kit/public_event_reviews.json) — phân biệt giờ xảy ra, cứu hộ và ngày đăng.
3. [Kiểm tra nguồn và xuất dữ kiện](../../gpu-training-kit/prepare_public_event_cases.py) — khóa nguồn theo SHA256, không tạo nhãn.
4. [Thu thập công khai](../../gpu-training-kit/crawl_public_events.py) — miền cho phép, robots, chuyển hướng, tốc độ và trích nội dung.
5. [Kiểm thử](../../gpu-training-kit/test_public_event_cases.py) — tin chìm tàu xen kẽ, bốn điểm chung nguồn, sự kiện lịch sử và nguồn cũ bị loại.
6. [Gói chuyển máy](../../gpu-training-kit/package_public_event_review.py) — danh sách tệp cho phép, không chứa toàn văn báo hay tài khoản.
