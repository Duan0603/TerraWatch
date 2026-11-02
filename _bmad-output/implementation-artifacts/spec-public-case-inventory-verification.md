---
title: 'Đối chiếu kho và định vị 11 hồ sơ sạt lở'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'one-shot'
---

# Đối chiếu kho và định vị 11 hồ sơ sạt lở

## Intent

**Problem:** 11 hồ sơ báo chí cần kiểm tra trùng kho hiện có và bổ sung bằng chứng vị trí/thời gian trước khi xét nhãn dự báo 24 giờ.

**Approach:** Lưu thêm 10 trang công khai và hai KMZ từ ICL, giữ nguyên đợt thu thập trước và dữ liệu train. Đối chiếu 12.963 điểm: một liên kết mạnh với reports:7020; 1.138 liên hệ huyện/ngày ở Hướng Hóa chưa phải cùng một vụ; hai vụ có ghim tham chiếu nhưng chưa có polygon/độ bất định được xác minh. Bốn hồ sơ có giờ mâu thuẫn. Không gộp, không tạo nhãn. Kiểm tra SHA256 của cả hai đợt thu thập, câu bằng chứng và gói ZIP; 87 kiểm thử đạt. Rà soát độc lập được xử lý bằng hai bản vá: bảo toàn thông tin truy cập khi dùng cache và bắt buộc mọi nguồn tiêu thụ nằm trong tập đã kiểm tra hash; không có mục hoãn lại.

## Suggested Review Order

1. [Kết quả và giới hạn](../../gpu-training-kit/PUBLIC_CASE_VERIFICATION_VI.md) — bảng 11 hồ sơ, tọa độ tham chiếu và bước còn thiếu.
2. [Nhận xét từng hồ sơ](../../gpu-training-kit/public_case_verification_reviews.json) — bằng chứng thời gian, nguồn dẫn lại và trạng thái đối chiếu.
3. [Đối chiếu và đọc KMZ](../../gpu-training-kit/verify_public_event_cases.py) — đọc Point thay vì camera; không suy ra hình học khởi phát hay nhãn.
4. [Nguồn bổ sung](../../gpu-training-kit/collect_case_followup_sources.py) — robots, tốc độ, cache và kiểm kê SHA256.
5. [Kiểm thử](../../gpu-training-kit/test_public_case_verification.py) — camera/ngày ảnh, DMS, khoảng ngày, form chứa bài và nguồn cũ ngoài kiểm kê.
6. [Gói chuyển máy](../../gpu-training-kit/package_public_event_review.py) — chỉ xuất danh sách dữ kiện/mã cho phép, bỏ toàn văn và thông tin tài khoản.
