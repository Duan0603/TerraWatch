# Kiểm tra vùng phủ ảnh Lower Mekong — 04/11/2026

Đã kiểm tra phần vùng phủ ảnh của bộ [Figshare 14199227](https://doi.org/10.6084/m9.figshare.14199227), phiên bản 1, CC BY 4.0, đối chiếu với [Amatya và cộng sự](https://doi.org/10.1002/gdj3.145). ZIP tải lại có SHA256 giống bản đã có trong kho: **không tuyên bố có thêm điểm sạt lở mới**.

Kết quả bổ sung là bản đồ vùng phủ, liên hệ với lưới 1 km, khoảng ngày ảnh trước/sau và danh sách điểm nằm ngoài vùng phủ cùng huyện. Chưa tạo nhãn huấn luyện.

## Kết quả

| Nội dung | Kết quả |
|---|---:|
| Điểm toàn bộ nguồn | 20.399 |
| Điểm có thuộc tính `Country=Vietnam` | 10.873 |
| Nhóm huyện Việt Nam | 15 |
| Hình học vùng phủ thuộc các nhóm này | 33 |
| Quan hệ huyện–ô lưới quốc gia | 14.048 |
| Ô quốc gia khác nhau có giao vùng phủ | 13.816 |
| Điểm ngoài vùng phủ cùng tên huyện | 499 |
| Điểm ngoài cách vùng phủ hơn 100 m | 473 |

Khoảng cách trung vị của 499 điểm là khoảng 2,52 km, lớn nhất 28,02 km, đo trong UTM 48N. Đây là khoảng cách đến vùng phủ đã phát hành, **không phải ước lượng sai số tọa độ điểm**. Chưa kết luận điểm sai; có thể cần kiểm tra tính đầy đủ hoặc liên kết của lớp vùng phủ. Không kéo rộng vùng phủ để bao điểm rồi coi phần thêm là đã được quan sát.

Đã kiểm tra độc lập toàn bộ 10.873 điểm bằng thuật toán ray casting trên các vòng đa giác gốc, không dùng phép union/containment của mã tạo bảng. Danh sách 499 ID ngoài vùng phủ khớp hoàn toàn. SHA256 nguồn và đầu ra đều khớp; mọi quan hệ ô đều để trống nhãn.

## Ưu tiên xác minh tiếp

Nha Trang có 207 điểm và cặp ảnh ngày **02/11/2018–21/11/2018**, cách nhau 19 ngày, ngắn nhất trong 15 nhóm. Có hai điểm nằm ngoài vùng phủ cùng huyện. Table 1 của nghiên cứu liên hệ kiểm kê này với sự kiện ngày 18/11/2018; điều này chưa xác minh độc lập ngày xảy ra của từng điểm.

Đã tải và đọc thêm [Báo Chính phủ](https://baochinhphu.vn/khanh-hoa-17-nguoi-chet-va-mat-tich-vi-mua-lu-102248016.htm) và [VnExpress](https://vnexpress.net/sat-lo-nhieu-noi-o-nha-trang-12-nguoi-chet-3840899.html). Nội dung hỗ trợ có sạt lở tại Nha Trang ngày 18/11/2018; bài Chính phủ đăng 19/11 nhưng tường thuật ngày trước đó. Hai bài cùng dẫn thông tin chính quyền, không tính thành hai phép đo độc lập. Bài còn trộn sạt mái dốc, sập tường và ngập lụt; không đưa toàn bộ thiệt hại vào lớp sạt lở do mưa.

[Bằng chứng ngày khu vực](nha_trang_regional_evidence.json) lưu hash hai bản chụp và đề xuất ngày địa phương tương ứng **17:00 UTC 17/11 đến trước 17:00 UTC 18/11/2018**. Đây là cửa sổ giao thức 24 giờ, chưa phải giờ xảy ra chính xác hoặc nhãn của 207 điểm; chưa áp dụng vào trainer.

Các cặp còn lại cách nhau ít nhất 206 ngày; dài nhất là Sìn Hồ, 1.095 ngày. Khoảng thời gian giữa hai ảnh **không phải** cửa sổ xảy ra đã xác minh, không phải nhãn dự báo 24 giờ và không phải đầu vào sẵn có lúc phát dự báo.

`Footprint.shp` chỉ có trường huyện và vệ tinh. Ngày ảnh được chép từ Table 2 ở cấp kiểm kê huyện; nguồn chưa gắn ID cảnh/ngày riêng cho từng hình học vùng phủ. Đã render và đọc trực quan Table 2 tại trang PDF 21, đồng thời kiểm tra từng ngày với bản trích xuất được ghim hash.

Các ô không chứa điểm khởi phát cùng huyện vẫn là **UNKNOWN**: chưa có mặt nạ mây, kiểm tra bỏ sót, kiểm tra vùng chảy tràn từ ô khác hoặc xác nhận phủ đủ ngày. Không đổi chúng thành mẫu âm.

## Nguồn mới cần dữ liệu gốc

[Hieu và cộng sự, 2026](https://doi.org/10.1007/s10346-026-02835-5) công bố kiểm kê 1.885 vết sạt tại Chiềng Sơ và vùng lân cận Sơn La, gắn với trận mưa 26/07/2025. Bài mô tả ảnh Planet, UAV, khảo sát thực địa và số liệu mưa giờ từ chín trạm. Đây là đầu mối có giá trị nhưng phần Data availability ghi dữ liệu cấp khi liên hệ tác giả. Đã tải HTML bài báo và lưu biên nhận/hash; **chưa lấy được bảng điểm/đa giác hoặc chuỗi mưa trạm gốc, chưa gửi liên hệ**. Khoảng 14–22 giờ trong bài là khoảng mưa tập trung, không tự coi là thời điểm của mọi vết sạt.

## Tệp và chạy lại

- [Bảng theo huyện](data/processed/lmr_footprint_audit/district_coverage.csv).
- [Vùng phủ WGS84](data/processed/lmr_footprint_audit/vietnam_imagery_extents.geojson), mở bằng QGIS.
- [Quan hệ với lưới 1 km](data/processed/lmr_footprint_audit/grid_extent_relations.csv).
- [499 điểm cần kiểm tra vùng phủ](data/processed/lmr_footprint_audit/points_outside_extents.csv).
- [QA độc lập](LMR_FOOTPRINT_QA.json).

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python audit_lmr_footprints.py
```

Lệnh dùng ZIP, PDF, bản trích xuất và metadata đã lưu trong `data/raw/`, cùng lưới quốc gia hiện có. Không tải ảnh Planet có giấy phép, không thay đổi raster mưa hoặc bảng nhãn gốc. Bước dữ liệu tiếp theo ưu tiên Nha Trang: đối chiếu ngày sự kiện và chất lượng quan sát trong phạm vi cụ thể trước khi xây dựng nhãn 24 giờ.
