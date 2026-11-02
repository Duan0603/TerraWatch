# Ảnh trước/sau Làng Nủ và Đoàn 337 — 03/11/2026

Đã lấy và kiểm tra **57 lớp phân loại cảnh SCL**, tạo **8 ảnh RGB Sentinel-2 ở độ phân giải 10 m**, đọc trực quan cả 8 ảnh. Cả hai khu vực đều có dấu vết biến đổi bề mặt đáng kiểm tra thêm. Đã tạo **3 khung tìm kiếm**, chưa vẽ ranh giới sạt lở được xác minh và chưa tạo nhãn train.

## Xem ngay

- **Làng Nủ:** [ảnh chi tiết trước/sau](data/processed/event_imagery_review/news_lang_nu_20240910_detail.png), [bốn ảnh toàn cảnh](data/processed/event_imagery_review/news_lang_nu_20240910_comparison.png).
- **Đoàn 337:** [ảnh chi tiết trước/sau](data/processed/event_imagery_review/news_doan337_20201018_detail.png), [bốn ảnh toàn cảnh](data/processed/event_imagery_review/news_doan337_20201018_comparison.png).
- [Bảng kết luận](data/processed/event_imagery_review/visual_findings.csv), [khung khu vực cần kiểm tra trong QGIS](data/processed/event_imagery_review/review_search_areas.geojson).

Các khung màu tím là **vùng cần rà soát**, không phải polygon vùng trượt. Vòng vàng trên ảnh toàn cảnh là ghim tham chiếu ICL, chưa được coi là điểm khởi phát chính xác. Ảnh chi tiết được phóng lớn để xem; độ phân giải nguồn vẫn là 10 m.

| Khu vực | Ảnh trước sử dụng | Ảnh sau sử dụng | Quan sát |
|---|---|---|---|
| Làng Nủ, báo cáo xảy ra 10/09/2024 | 26/07/2024 | 03/11/2024; ảnh bổ sung 04/10/2024 | Xuất hiện dải đất trống rộng, liên tục từ gần ghim về phía đông bắc, thay cho bề mặt có thực vật trong ảnh trước. Đám mây/bóng mây cạnh phía tây nam làm một phần ranh giới khó đọc. |
| Đoàn 337, báo cáo xảy ra 18/10/2020 | 02/10/2020 | 25/01/2021; ảnh bổ sung 14/02/2021 | Có vùng đất trống mới gần và phía tây bắc ghim, gần khu nhà. Trong vùng còn nhiều vết đất trống và thay đổi đường/sườn dốc khác; không gán toàn bộ thay đổi cho một vụ. |

Ảnh Làng Nủ cho thấy thay đổi đã tồn tại vào 04/10/2024 so với ảnh rõ ngày 26/07/2024: khoảng ảnh cách nhau **70 ngày**. Cặp Đoàn 337 cách nhau **115 ngày**. Đây là khoảng quan sát ảnh, **không phải** thời lượng sự kiện, khoảng sai số giờ xảy ra hay cửa sổ nhãn 24 giờ. Các mâu thuẫn giờ trong báo cáo nguồn vẫn giữ nguyên.

## Vì sao chưa dùng trực tiếp làm nhãn

- Mây kéo dài quanh Đoàn 337 buộc phải tìm ảnh sau tới 120 ngày. Việc khắc phục, đường giao thông hoặc sự cố khác trong khoảng đó có thể làm thay đổi bề mặt.
- Ảnh Làng Nủ ngày 04/09/2024 vẫn có mù/mây và sai lệch mép mây rõ dù điểm số SCL ở quanh ghim cao. Ảnh này đã bị loại khỏi cặp chính khi đọc trực quan. SCL cao không tự chứng minh ảnh rõ hay không có sạt lở.
- Các khung hiện tại giúp chuyên gia tìm đúng vùng, chưa thay cho đo vẽ ranh giới khởi phát, đường di chuyển và vùng tích tụ. Sai số vị trí và giới hạn phát hiện chưa được định lượng.
- Toàn bộ ảnh là dữ liệu xử lý lại phục vụ đối chiếu hồi cứu, không được đưa vào đầu vào mô hình như thể đã sẵn có trước sự kiện. Không tạo mẫu âm từ ảnh hoặc tin thiếu thông tin.

**Bước tiếp theo:** dùng hai bộ ảnh này cùng bản đồ/ảnh khảo sát gốc để vẽ và kiểm tra polygon vùng trượt; ưu tiên Làng Nủ vì dấu vết lớn và ảnh sau gần sự kiện hơn. Sau khi xác minh hình học và khoảng thời gian mới xét gán ô không gian cho nhãn dự báo. Bộ train và raster cũ giữ nguyên.

## Nguồn và tệp trên máy

Ảnh Copernicus Sentinel-2 L2A của ESA được truy cập qua [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a). Vị trí tham chiếu từ [ICL Làng Nủ](https://www.landslides.org/report/lang-nu/) và [ICL Đoàn 337](https://www.landslides.org/report/the-deadliest-single-landslide-in-vietnam-2020/).

- `data/raw/event_imagery_review/`: STAC metadata và 57 tệp SCL, khoảng 108 MB thập phân.
- `data/processed/event_imagery_review/previews/`: 8 GeoTIFF RGB có tọa độ và metadata nguồn.
- `data/processed/event_imagery_review/`: ảnh so sánh/chi tiết, bảng chất lượng, kết luận, GeoJSON khung tìm kiếm và QA.
- `event_imagery_visual_review.json`: 8 nhận xét trực quan gắn với SHA256 ảnh. Đây là rà soát của trợ lý, không phải xác nhận thực địa của chuyên gia.

Tìm cảnh từ 60 ngày trước đến 60 ngày sau Làng Nủ; 60 ngày trước đến 120 ngày sau Đoàn 337. Loại toàn bộ ngày địa phương được tường thuật, ưu tiên cảnh phủ đầy vùng và chọn tối đa hai cảnh mỗi phía theo chất lượng SCL quanh ghim rồi kiểm tra trực quan. Không kết luận đây là tìm kiếm hết mọi nguồn ảnh hoặc mọi độ phân giải.

Kiểm tra SHA256 của nguồn, tọa độ tham chiếu, ảnh và nhận xét; đã đối chiếu độc lập điểm số SCL quanh ghim cho cả 8 ảnh bằng lấy mẫu tâm pixel. Không lưu khóa truy cập tài sản ảnh tạm thời vào tệp hoặc gói ZIP.

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python prepare_event_imagery_review.py
.venv\Scripts\python finalize_event_imagery_review.py
```

Lệnh đầu yêu cầu kho bằng chứng trước đó còn nguyên; có thể cập nhật lựa chọn ảnh khi chạy lại nên cần đọc và ghim lại nhận xét nếu ảnh thay đổi. Gói `geosentry-event-imagery-review.zip` ở thư mục dự án chứa dữ liệu ảnh/kiểm tra cần để chạy lệnh thứ hai độc lập sau khi giải nén và cài các thư viện trong `requirements.txt`. Không chứa toàn bộ raster quốc gia hoặc bộ train.
