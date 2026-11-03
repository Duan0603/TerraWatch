# Định vị bổ sung Phú Cường — 03/11/2026

Đã tìm được tọa độ thác Khanh trong luận án của Đào Minh Đức, Học viện Khoa học và Công nghệ, năm 2023. Đã kiểm tra trực quan trang nguồn và ảnh Sentinel-2 trước/sau: quanh điểm được công bố có vùng biến đổi bề mặt rõ. **Chưa gắn tọa độ được cho toàn bộ ảnh UAV, chưa tạo nhãn train.**

## Điểm nguồn và ảnh đối chiếu

Nguồn: [luận án lưu tại Học viện](https://gust.edu.vn/media/29/uftai-ve-tai-day29684.pdf), trang PDF **170**, số trang in **155**, hàng 12 của phụ lục. Bản gốc được giữ ở `data/raw/phu_cuong_georeference/gust_landslide_dissertation.pdf`, có biên nhận và SHA256.

| Trường | Thông tin |
|---|---|
| Tọa độ in trong bảng | 20°37′44,08″; 105°10′33,11″ |
| Đổi sang độ thập phân | 20,628911° Bắc; 105,175864° Đông |
| Địa điểm | Thác Khanh, Phú Cường, Tân Lạc, Hòa Bình |
| Thời điểm được luận án tường thuật | 01:10 ngày 12/10/2017 |
| So với `reports:7020` | Cách khoảng 3.308 m theo UTM48; danh mục cũ ghi mức sai số vị trí 5 km |

Khoảng cách này không chứng minh danh mục cũ sai ngoài mức độ chính xác đã khai báo. Tọa độ có nhiều chữ số không đồng nghĩa được đo chính xác tới mức đó. Phần phương pháp của luận án nêu WGS84 cho điểm khống chế ảnh, nhưng chưa gắn trực tiếp tuyên bố datum này với tọa độ điểm phụ lục. Việc đặt điểm lên bản đồ WGS84 hiện vẫn là giả định phân tích có ghi cờ; chưa xác minh điểm đó là khởi phát, tâm khối trượt hay vị trí khảo sát.

- [Xem trang tọa độ đã render](data/processed/phu_cuong_georeference/gust_khanh_coordinate_page.png).
- [Xem ảnh chi tiết trước/sau](data/processed/phu_cuong_georeference/site_change_detail.png).
- [Xem cả bốn ảnh](data/processed/phu_cuong_georeference/phu_cuong_comparison.png).
- [Hai điểm danh mục/luận án trên bản đồ](data/processed/phu_cuong_georeference/coordinate_comparison.geojson).

Ảnh rõ ngày 27/08/2017 cho thấy vùng có thực vật quanh vị trí này; ảnh 31/10/2017 có vết lộ sáng/vùng đất trống mới, còn thấy trong ảnh 20/12/2017. Ảnh 26/09 bị mây che điểm cần xem nên đã loại khỏi cặp chính. Sự phù hợp vị trí/hình thái hỗ trợ đầu mối trong tài liệu, chưa xác minh ranh giới hay giờ xảy ra. Đã đọc cả bốn ảnh và ghim nhận xét theo SHA256.

Đã tải 30 lớp SCL và tạo 4 GeoTIFF RGB 10 m. Bốn điểm số chất lượng ảnh được kiểm tra độc lập bằng lấy mẫu tâm pixel từ SCL nguồn. Bảng `candidate_point_unit_relations.csv` chỉ ghi quan hệ điểm–ô dưới giả định WGS84 và kèm phiên bản lưới, **không gán nhãn dương**. Dữ liệu gốc vẫn giữ nguyên để đối chiếu.

## Ảnh UAV còn thiếu gì?

Một tọa độ địa điểm cùng thước tỷ lệ trên hình UAV chưa đủ xác định phép gắn tọa độ đáng tin cậy. Cần các điểm khống chế tương ứng hoặc ảnh orthomosaic gốc có CRS, cùng thông tin sai số/độ chính xác. Chưa tạo phép biến đổi ảnh UAV hoặc dùng sai số dư giả định như độ chính xác thực địa.

Giờ 01:10 mới tìm được được giữ cùng báo cáo khoảng 01:00 trước đó. Chúng cùng thuộc ngày địa phương 12/10/2017 nên không đổi đề xuất cửa sổ dự báo 24 giờ theo ngày; chưa chọn một mốc làm giờ chính xác.

## Rà soát mẫu âm

[Bảng kiểm tra bằng chứng âm](data/processed/phu_cuong_georeference/negative_evidence_audit.csv) ghi bốn loại chưa đủ điều kiện:

1. Thác Khanh 2 được mô tả không sụp đổ: là bằng chứng ở một đặc trưng địa hình, chưa bao phủ đủ ô 1 km và 24 giờ; vùng gần đó có sự kiện dương.
2. Các cặp Sentinel đã đọc trước đây: 15 cặp vẫn giữ `HOLD_UNKNOWN`, không trở thành mẫu âm chỉ vì điểm số SCL cao.
3. Thuộc tính GIS bằng 0: chưa xác minh đó là lớp không sạt lở có quan trắc đúng ngày.
4. Không tìm thấy tin báo: không phải quan sát không xảy ra.

Đây là rà soát các nguồn/bằng chứng đã xem, không phải kết luận mọi nguồn công khai đều không có mẫu âm. Hiện **chưa thêm nhãn âm nào**.

Đã tải và đọc thêm tài liệu giới thiệu nghiên cứu của IMHEN, trang PDF 35. Hình trong đó chỉ là bản đồ kết quả tổng quan, không có tọa độ khống chế để gắn ảnh UAV. Nguồn luận án Yamanashi trả lỗi truy cập; bài báo Việt Nam được giới thiệu trong IMHEN chưa lấy được toàn văn. Không dùng các phần này như GCP hay dữ liệu quan trắc đã thu thập.

## Chạy lại

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python prepare_phu_cuong_reference.py
.venv\Scripts\python finalize_phu_cuong_reference.py
```

Lệnh đầu cần PDF/biên nhận nguồn đã tải và kho danh mục; có thể dùng `--refresh-catalog` để truy vấn STAC lại. Nếu lựa chọn ảnh thay đổi, cần đọc và ghim lại nhận xét trực quan trước khi chạy lệnh hai. Kết quả nằm trong `data/processed/phu_cuong_georeference/`.
