---
title: 'Định vị tham chiếu Phú Cường và rà soát bằng chứng âm'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'one-shot'
---

# Định vị tham chiếu Phú Cường và rà soát bằng chứng âm

## Intent

**Problem:** Ảnh UAV Phú Cường đã có ranh giới khảo sát nhưng thiếu tham chiếu tọa độ; điểm danh mục có mức sai số 5 km chưa đủ để gán ô. Cần tìm nguồn vị trí và tránh biến các bằng chứng thiếu phủ quan sát thành mẫu âm.

**Approach:** Tải luận án Đào Minh Đức năm 2023 từ GUST, đọc trực quan hàng 12 trang PDF 170/in 155, chuyển tọa độ DMS và giữ cờ datum/loại điểm chưa xác minh. Điểm nguồn cách điểm danh mục khoảng 3,31 km, nằm trong mức sai số danh mục đã báo cáo. Thu 30 SCL và bốn crop RGB; đọc trực quan toàn bộ, pin nhận xét và tạo ảnh trước/sau. Chuyển DMS độc lập bằng Decimal, kiểm tra bốn điểm số SCL bằng tâm pixel, ghi hai quan hệ điểm–ô giả định WGS84 thay vì nhãn. Rà bốn loại bằng chứng âm đều chưa đủ điều kiện; không khẳng định tìm kiếm hết nguồn công khai. Chưa gắn tọa độ ảnh UAV hoặc tạo nhãn train. 98 kiểm thử và QA nguồn/đầu ra đạt; hàng đợi cũ giữ nguyên. Rà soát đã dẫn tới hai sửa đổi: tách sai số danh mục báo cáo khỏi sai số thực nghiệm và ghi thời điểm truy vấn STAC thực tế; không có mục hoãn lại.

## Suggested Review Order

1. [Kết quả và ảnh](../../gpu-training-kit/PHU_CUONG_REFERENCE_VI.md) — phân biệt điểm nguồn với georeferencing ảnh UAV.
2. [Thu nguồn và ảnh](../../gpu-training-kit/prepare_phu_cuong_reference.py) — ngữ cảnh trang PDF, DMS, STAC, crop và hai điểm tham chiếu.
3. [Nhận xét trực quan](../../gpu-training-kit/phu_cuong_reference_review.json) — bốn ảnh và ảnh bị mây loại khỏi cặp chính.
4. [Kiểm tra và bằng chứng âm](../../gpu-training-kit/finalize_phu_cuong_reference.py) — Decimal, tâm SCL, quan hệ ô và không gán nhãn âm.
5. [QA](../../gpu-training-kit/PHU_CUONG_REFERENCE_QA.json) — toàn bộ hash, cờ không suy sai số thực nghiệm và kho cũ giữ nguyên.
