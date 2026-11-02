---
title: 'Đối chiếu ảnh vệ tinh trước và sau hai vụ sạt lở'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'one-shot'
---

# Đối chiếu ảnh vệ tinh trước và sau hai vụ sạt lở

## Intent

**Problem:** Ghim tham chiếu Làng Nủ và Đoàn 337 chưa đủ để kiểm tra vùng trượt thực tế. Cần ảnh trước/sau được định vị, ghi rõ mây và khoảng cách ngày trước khi xét nhãn dự báo 24 giờ.

**Approach:** Thu thập 57 lớp SCL, tạo tám ảnh RGB Sentinel-2 10 m, đọc trực quan toàn bộ và ghi nhận dấu vết biến đổi ở hai vị trí. Tạo ảnh toàn cảnh/chi tiết và ba khung tìm kiếm, không tạo footprint hay nhãn đã xác minh. Mây ở Đoàn 337 buộc mở rộng tìm ảnh sau tới 120 ngày; cặp ảnh dùng để đối chiếu có khoảng ngày 70 và 115 ngày, không xác minh giờ sự kiện. Mọi nguồn, nhận xét và ảnh gắn SHA256; tám phép kiểm tra SCL độc lập đạt, 90 kiểm thử đạt, giải nén gói sang thư mục mới rồi chạy finalizer đạt. Đã xử lý ba phát hiện rà soát: kiểm tra hash tọa độ đầu vào, kiểm tra URL/lưới/CRS khi dùng RGB cache và kiểm tra hash trực tiếp từng RGB khi dùng nhận xét. Không có mục hoãn lại. Kho cũ và hàng đợi quan sát giữ nguyên.

## Suggested Review Order

1. [Kết quả và ảnh so sánh](../../gpu-training-kit/EVENT_IMAGERY_REVIEW_VI.md) — thấy vùng thay đổi và giới hạn ngày/mây.
2. [Nhận xét trực quan gắn với ảnh](../../gpu-training-kit/event_imagery_visual_review.json) — ảnh bị loại, cặp chính và khung tìm kiếm.
3. [Thu thập và chọn ảnh](../../gpu-training-kit/prepare_event_imagery_review.py) — bracket ngày địa phương, crop tọa độ, SCL và cache.
4. [Tạo bảng/khung và kiểm tra độc lập](../../gpu-training-kit/finalize_event_imagery_review.py) — không gán nhãn, kiểm tra nguồn và điểm tâm SCL.
5. [Kiểm thử](../../gpu-training-kit/test_event_imagery_review.py) — lưới RGB/SCL, ngày địa phương và cache không khớp lưới.
6. [Gói độc lập](../../gpu-training-kit/package_event_imagery_review.py) — giới hạn tệp, kiểm tra chữ ký URL, SHA và CRC.
