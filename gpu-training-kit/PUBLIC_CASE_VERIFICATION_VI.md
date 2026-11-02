# Đối chiếu và định vị 11 hồ sơ — 03/11/2026

Đã đọc thêm **10 trang nguồn và tải 2 tệp KMZ**, đối chiếu 11 hồ sơ với bảng kiểm kê 12.963 điểm hiện có. Kết quả: **1 hồ sơ có liên kết mạnh với bản ghi cũ; 2 vụ có tọa độ tham chiếu từ nguồn khoa học; 4 vụ có thông tin giờ mâu thuẫn**. Chưa tạo nhãn train, chưa ghép hoặc xóa bản ghi cũ.

## Mở kết quả

- [Bảng 11 hồ sơ](data/processed/public_case_verification/reviewed_cases.csv): kết luận đối chiếu, trạng thái thời gian và việc cần xác minh tiếp.
- [Bảng bằng chứng](data/processed/public_case_verification/source_evidence.csv): nguồn, SHA256 và nhận xét từng hồ sơ.
- [Liên kết với kho điểm](data/processed/public_case_verification/inventory_relations.csv): phân biệt tin cùng vụ với liên hệ cấp huyện/ngày.
- [Tọa độ tham chiếu GeoJSON](data/processed/public_case_verification/spatial_reference_candidates.geojson): mở trong QGIS; 4 ghim cho **2 vụ**, gồm tọa độ trang ICL và tọa độ trong KMZ.
- [Các điểm gần ghim Đoàn 337](data/processed/public_case_verification/nearest_inventory_review.csv): xếp hạng để kiểm tra tiếp, chưa phải xác nhận trùng.
- Nguồn đầy đủ trên máy: `data/raw/public_case_followup/`. Không nằm trong thư mục raster và chưa tải lên Drive.

Gói `D:\SECapstone\geosentry-public-event-review-v2.zip` chứa mã, bảng dữ kiện, GeoJSON và kiểm kê SHA256. Toàn văn báo/HTML, KMZ gốc, tài khoản và raster không đưa vào gói; các bản nguồn vẫn lưu trên máy này.

## Kết quả chính

| Hồ sơ | Kết quả |
|---|---|
| Phú Cường, 12/10/2017 | Khớp mạnh ngày/địa danh với `reports:7020`; nguồn QĐND nêu khoảng 1 giờ. Bài Chính phủ dẫn lại QĐND nên không phải hai phép đo độc lập. Tọa độ kho cũ có sai số 5 km; dùng tin mới làm bằng chứng bổ sung, chưa thêm một vụ mới. |
| Làng Nủ, 10/09/2024 | ICL có tọa độ DMS và KMZ; hai ghim cách khoảng 47,1 m. ICL nêu khoảng 5:55 giờ Việt Nam, tin cũ nêu 6 giờ. Chưa biết ghim chỉ điểm khởi phát hay vùng chịu tác động, chưa có sai số vị trí và ranh giới trượt. |
| Đoàn 337, 18/10/2020 | ICL có ghim tại khoảng 16,722192°N, 106,640797°E. Điểm kho `mapped:18232` cách ghim KMZ khoảng 26,1 m theo UTM48, là ứng viên cần kiểm tra hình học. ICL ghi 1:05, QĐND ghi 1:25; giữ mâu thuẫn. |
| Trà Leng, 28/10/2020 | Có nguồn nói chiều/khoảng 13:30, nguồn khác nói tối. Kho polygon Molave có thể chứa vùng liên quan nhưng chưa xác định polygon nào là vụ này. |
| Tăk Đoàn | Bản đăng lại NLĐ nêu chiều tối 06/11/2020, giúp thu hẹp ngày được tường thuật so với 06–07/11. Đây vẫn là báo cáo nhiều nhà ven sông, cần xét cơ chế xói lở/bờ sông. |
| Lũng Súng | Nguồn cũ ghi 1:30, VOV ghi khoảng 2:00 ngày 09/09/2024. Chưa chọn một giờ. |
| Lũng Nọi và Lũng Lỳ | Có thêm nguồn cùng nêu khoảng 4 giờ và 5 giờ ngày 09/09/2024; chưa có vị trí khởi phát được xác minh. |
| Khuổi Ngọa | Có lý trình Km180+680 QL34; nguồn ghi khoảng 5 giờ hoặc 5:45. Lý trình và vị trí xe bị cuốn không tự trở thành tọa độ điểm khởi phát. |
| Đèo Bảo Lộc | Mốc 14:30 trong nguồn bổ sung là lúc nhận tin/triển khai cứu hộ trước vụ vùi lấp, chưa đủ để coi là giờ của lần trượt gây tử vong. |
| Các đường Phúc Khánh, 12–13/09/2025 | Vẫn là tin tổng hợp nhiều đoạn đường; chưa thể tách thành các sự kiện có tọa độ riêng. |

Nguồn khoa học chính: [ICL Làng Nủ](https://www.landslides.org/report/lang-nu/) và [ICL vụ Đoàn 337](https://www.landslides.org/report/the-deadliest-single-landslide-in-vietnam-2020/). Báo cáo ICL dẫn các nghiên cứu DOI `10.1007/s10346-025-02490-2` và `10.1007/s10346-021-01664-y`; chưa tải toàn văn trả phí. Các tệp KMZ chỉ chứa **Point**, không phải polygon vùng trượt. Camera `LookAt` và ngày ảnh xem trong KML được bỏ qua khi đọc vị trí/thời gian sự kiện.

Kho Lower Mekong có **1.138 điểm cùng liên hệ huyện Hướng Hóa/ngày 18/10/2020** (971 điểm mapped và 167 điểm bổ sung). Chúng không đồng nghĩa 1.138 điểm đều thuộc vụ Đoàn 337. Tương tự, các polygon có năm công bố gắn với 2020 không tự có ngày xảy ra 28/10 hay 06/11. Chưa tìm thấy bản ghi phù hợp trong kho hiện tại không chứng minh một hồ sơ là sự kiện mới.

## Việc nên làm tiếp

Ưu tiên **Làng Nủ và Đoàn 337**: đối chiếu ghim với ảnh trước/sau và bản đồ vùng trượt, xác định điểm khởi phát/vùng tác động và độ bất định. Với Đoàn 337, kiểm tra thêm các điểm `mapped:18232`, `mapped:18222`; chưa tự gộp chúng. Sau đó mới ghép vào ô không gian và xét cửa sổ nhãn 24 giờ. Bốn hồ sơ có giờ mâu thuẫn cần đối chiếu báo cáo gốc thay vì lấy trung bình hoặc tự đặt khoảng sai số.

Chưa đủ bằng chứng để tạo bộ train dự báo 24 giờ: vẫn thiếu mẫu không sạt lở đã kiểm chứng, hình học/time uncertainty được duyệt và khả năng truy cập đầu vào tại thời điểm dự báo trong quá khứ. Raster và dữ liệu train hiện có giữ nguyên.

## Tái tạo

```powershell
cd D:\SECapstone\gpu-training-kit
.venv\Scripts\python collect_case_followup_sources.py
.venv\Scripts\python verify_public_event_cases.py
.venv\Scripts\python -m unittest test_public_case_verification
```

Lệnh thu thập chỉ đọc các URL đã chọn và hai liên kết KMZ cùng miền ICL, kiểm tra robots và tốc độ; không đăng nhập. Lệnh đối chiếu xác minh SHA256 cả đợt thu thập trước lẫn đợt bổ sung, kiểm tra câu bằng chứng và xuất bảng riêng. Nên sao lưu kết quả trước khi chạy lại vì robots hoặc nội dung website có thể thay đổi. Phân loại trong bảng là rà soát của trợ lý, không phải xác nhận thực địa của chuyên gia.
