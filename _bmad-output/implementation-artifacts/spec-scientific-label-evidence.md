---
title: 'Bổ sung nguồn khảo sát và giao thức ngày địa phương cho nhãn'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'one-shot'
---

# Bổ sung nguồn khảo sát và giao thức ngày địa phương cho nhãn

## Intent

**Problem:** Ranh giới ứng viên chưa có đủ bằng chứng khảo sát độc lập để tạo nhãn dự báo. Cần tìm dữ liệu công khai, ghi đúng trạng thái truy cập và phân biệt giờ xảy ra với cửa sổ dự báo 24 giờ.

**Approach:** Kiểm tra nguồn khoa học và thu thập có giới hạn. Tải một hình UAV có ranh giới khảo sát cho hồ sơ Phú Cường hiện có; đăng ký riêng các phần đọc qua công cụ tra cứu và các tải không thành công. So sánh diện tích/tâm Làng Nủ với dòng A16 của nghiên cứu bên ngoài chỉ như đối chiếu tính nhất quán, không xác minh hình học. Tạo ba đề xuất cửa sổ 00:00–24:00 Việt Nam tương đương 17:00 UTC ngày trước đến 17:00 UTC ngày mục tiêu, chưa áp dụng vào train. Không sửa nhãn/raster, không gán mẫu âm và không gửi thư. Chrome browser host/native pipe không khả dụng; nhiều nguồn tải tự động bị giới hạn. Đã kiểm tra hash, giải mã hình, ba khoảng đúng 24 giờ, 98 kiểm thử và hàng đợi cũ không đổi. Rà soát độc lập đã dẫn tới bản vá đếm hình UAV theo tài sản tải thành công có hash và đếm hồ sơ theo cờ hỗ trợ thực tế; không có mục hoãn lại.

## Suggested Review Order

1. [Kết quả và thiếu hụt](../../gpu-training-kit/LABEL_VALIDATION_PROGRESS_VI.md) — một hình khảo sát, ba đề xuất ngày, chưa có nhãn.
2. [Đăng ký nguồn](../../gpu-training-kit/label_validation_evidence.json) — phân biệt web reading, bản tải và đầu mối chưa xác minh.
3. [Chuẩn bị bảng giao thức](../../gpu-training-kit/prepare_label_validation_status.py) — không tự coi cửa sổ mục tiêu là khoảng xảy ra hay nhãn.
4. [Thu thập nguồn](../../gpu-training-kit/collect_label_validation_sources.py) — robots/tốc độ, tài liệu mở, hình liên kết và kết quả thất bại.
5. [Kiểm thử](../../gpu-training-kit/test_label_validation_status.py) — múi giờ/ngày UTC trước đó, năm mới, hình thiếu hoặc ngoài kiểm kê.
6. [QA](../../gpu-training-kit/LABEL_VALIDATION_QA.json) — kiểm tra độc lập các mốc và dữ liệu cũ.
