# Rà soát nhãn sạt lở Việt Nam

Chạy ngày 02/11/2026 (giờ Việt Nam). Đây là kết quả rà soát nguồn, chưa phải bộ nhãn đã xác minh để train dự báo 24 giờ.

## Kết quả

| Hạng mục | Số lượng |
|---|---:|
| Bản ghi NASA đầu vào | 12.694 |
| Điểm bổ sung từ bộ gốc Lower Mekong | 269 |
| Tổng bản ghi đã kiểm tra | 12.963 |
| Bản ghi nghi trùng được đánh dấu | 11 |
| Bản ghi được giữ nguyên | 12.963 |
| Ứng viên có ngày sự kiện đơn | 1.614 |
| Ứng viên thuộc khoảng nhiều ngày | 8.963 |
| Bản ghi giữ để kiểm tra thêm | 2.386 |
| Nhãn đã xác minh cho dự báo 24 giờ | 0 |
| Mẫu không sạt lở đã xác minh | 0 |

10.577 ứng viên hồi cứu được xuất riêng. “Ứng viên” nghĩa là vượt các kiểm tra tự động hiện tại, chưa phải xác nhận độc lập ngoài thực địa. Ngày đơn cũng chưa xác định chắc chắn được múi giờ và cửa sổ dự báo. Xem thêm [đối chiếu nguồn trực tuyến](SOURCE_VERIFICATION_VI.md): 7 bản ghi đã được đọc đối chiếu, sửa 2 ngày và giữ riêng các trường hợp bờ sông.

## Những gì đã sửa khi đối chiếu

Bộ gốc có 10.873 điểm Việt Nam. Có 10.580 lượt ghép duy nhất với NASA trong bán kính 1 m và cùng năm; 269 điểm chưa có đối tác trong bán kính này được bổ sung; 24 điểm gốc ghép với nhiều ứng viên được giữ để kiểm tra. Đây là đối chiếu hai bản sao cùng nguồn, không phải hai nguồn xác nhận độc lập.

Ngày NASA không luôn là thời điểm sạt lở chính xác. Bảng 1 của bài báo gốc xác định một số đợt kéo dài 2–6 ngày. Ví dụ Mù Cang Chải/Mường La: 02–03/08/2017; Mường Lát: 27/08–01/09/2018. Đã giữ nguyên khoảng ngày này, ngày danh mục ban đầu và căn cứ nguồn trong các cột riêng. Các khoảng ngày là quy kết theo đợt/huyện của công bố, chưa xác minh thời điểm từng điểm. Khoảng ảnh trước/sau được lưu riêng.

Có 290 bản ghi nằm ngoài hình học ranh giới đang dùng, 111 báo cáo có độ chính xác vị trí quá thô hoặc chưa rõ, 15 bản ghi có tác nhân chưa rõ/không trực tiếp là mưa, và 24 bản ghi có ghép nguồn mơ hồ. Các cờ có thể chồng lấp; không cộng chúng thành số bản ghi. Ranh giới hiện tại chỉ là bộ lọc nghiên cứu, chưa chứng nhận đầy đủ đảo và vùng biên. Không tự xóa các điểm ngoài ranh giới.

11 bản ghi nghi trùng có cùng tọa độ làm tròn 7 chữ số thập phân, cùng khoảng ngày và cùng URL nguồn sau chuẩn hóa. Chúng có mã sự kiện nguồn khác nhau nên chưa đủ căn cứ kết luận trùng; giữ trong bảng tổng và bảng canonical, tạm giữ khỏi tập ứng viên. 6 cặp khác nằm gần nhau trong 5 m có khoảng ngày giao nhau được ghi vào bảng xem xét; không tự gộp vì có thể là các vụ khác nhau.

## Tệp để sử dụng

1.950 điểm năm 2023 chỉ có ngày danh mục 05/08/2023 và ảnh trước/sau trải từ tháng 7 đến tháng 9; chưa đủ bằng chứng xác định từng điểm xảy ra trong ngày đó. Đã giữ riêng để xác minh thay vì coi là ứng viên nhãn ngày.

Trong `data/processed/label_audit/`:

- `all_audited_records.csv`: toàn bộ bản ghi và cờ kiểm tra.
- `canonical_records.csv`: bảng chuẩn hóa giữ toàn bộ 12.963 bản ghi, kể cả các trường hợp nghi trùng; lọc theo cờ trước khi sử dụng.
- `retrospective_candidates.csv`: ứng viên hồi cứu; không đưa thẳng vào trainer dự báo 24 giờ.
- `original_inventory_crosswalk.csv`: vết đối chiếu từng điểm gốc với NASA.
- `nearby_pairs_for_review.csv`: các cặp gần nhau cần xem xét.
- `event_date_windows.csv`: 25 nhóm khoảng ngày của ứng viên; không phải 25 cơn bão độc lập đã xác minh.
- `summary.json`: thống kê và SHA256 của dữ liệu đầu vào để tái lập.

Chạy lại trong môi trường đã cài `requirements.txt`:

```powershell
python audit_labels.py
python -m unittest test_label_audit -v
```

Không thay đổi các GeoJSON, shapefile hay raster gốc. Đã thử truy cập 116 URL; lấy được HTML của 31 URL, chưa đồng nghĩa xác minh nội dung. Kết quả đọc đối chiếu 7 bản ghi được lưu riêng trong `source_reviewed_records.csv`.

## Điều còn thiếu trước khi thuê GPU train thật

1. Xác minh thời gian/múi giờ và nguồn sự kiện; với nhãn nhiều ngày, dùng bài toán theo đợt hoặc xác minh thêm trước khi gán nhãn ngày.
2. Có vùng và thời gian quan sát đủ để xác minh mẫu không sạt lở. Không coi nơi không có báo cáo là mẫu âm chắc chắn; footprint ảnh đơn thuần chưa đủ.
3. Thu thập dự báo mưa lịch sử đúng phiên bản đã phát hành nếu mục tiêu là dự báo 24 giờ tới. Không dùng mưa quan trắc của tương lai làm đầu vào dự báo.
4. Ghép mưa–địa hình–đất; xử lý nodata có cờ nguồn; chia tập theo thời gian, đợt và không gian trước khi chuẩn hóa/huấn luyện.

Chưa tạo nhãn âm, thời điểm giả, tập train/test hay CSV huấn luyện thật. Chưa đến bước chạy GPU hoặc tự học từ sự kiện mới.

## Nguồn

- Amatya, Kirschbaum & Stanley, *Rainfall-induced landslide inventories for Lower Mekong*, [DOI](https://doi.org/10.1002/gdj3.145), [bản thảo NASA, Bảng 1](https://ntrs.nasa.gov/api/citations/20210026415/downloads/Manuscript_Accepted.pdf).
- [Bộ dữ liệu gốc Figshare](https://doi.org/10.6084/m9.figshare.14199227), CC BY 4.0. Metadata nguồn được giữ trong `data/raw/`.
- Các điểm NASA và đường dẫn nguồn theo từng bản ghi trong hai GeoJSON đầu vào; xuất xứ tải về nằm trong `SOURCES.md`.
