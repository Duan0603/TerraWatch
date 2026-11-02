---
title: 'Phác ranh giới ứng viên cho Làng Nủ và Đoàn 337'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'one-shot'
---

# Phác ranh giới ứng viên cho Làng Nủ và Đoàn 337

## Intent

**Problem:** Hai bộ ảnh trước/sau đã chỉ ra biến đổi nhưng mới có khung tìm kiếm, chưa có polygon để xem xét hình học.

**Approach:** Vẽ thủ công theo mép pixel của ảnh đã khóa SHA256, chỉnh theo các lưới pixel phóng lớn rồi đối chiếu trên ba thời điểm. Kết quả là hai polygon biến đổi bề mặt ứng viên, khoảng 69,4 và 4,8 ha, với hai vùng cây loại ra tại Làng Nủ và bốn mép chưa chắc. Đối chiếu bốn điểm DEM trong mỗi polygon, các kịch bản co/nới ranh giới giả định và sáu liên hệ ô 1 km chưa gán nhãn. Hình học gồm phạm vi bộ phận của vùng biến đổi, không phải ranh giới khởi phát được xác minh. Kiểm tra SHA256, công thức diện tích shoelace độc lập, đổi hệ tọa độ vòng về, tổng diện tích giao và 94 kiểm thử đạt. Rà soát độc lập không thấy chặn về hình học/kết luận khoa học; đã vá kiểm tra thư mục đầu ra để chặn `..` và đường dẫn thoát. Không có mục hoãn lại. Không sửa kho ảnh, nhãn, raster hoặc hàng đợi quan sát cũ.

## Suggested Review Order

1. [Ảnh, diện tích và giới hạn](../../gpu-training-kit/EVENT_DELINEATION_VI.md) — phân biệt bản phác với nhãn đã duyệt.
2. [Đỉnh Làng Nủ](../../gpu-training-kit/lang_nu_delineation.json) và [đỉnh Đoàn 337](../../gpu-training-kit/doan337_delineation.json) — nguồn ảnh, vùng loại ra, mép chưa chắc và phạm vi bộ phận.
3. [Tạo polygon và đối chiếu](../../gpu-training-kit/delineate_event_candidates.py) — mép pixel, hình học, DEM, chất lượng SCL và quan hệ lưới.
4. [Kiểm thử](../../gpu-training-kit/test_lang_nu_delineation.py) — diện tích lỗ, hình học lỗi, đỉnh ngoài crop và thư mục đầu ra.
5. [QA](../../gpu-training-kit/EVENT_DELINEATION_QA.json) — diện tích độc lập, vòng đổi tọa độ và dữ liệu cũ giữ nguyên.
