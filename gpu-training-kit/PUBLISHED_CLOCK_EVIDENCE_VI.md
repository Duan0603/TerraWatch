# Nguồn băng ghi địa chấn và kiểm tra đợt mưa khác — 04/11/2026

Đã tải bài nghiên cứu của nhóm Viện Vật lý địa cầu, DOI [10.15625/vap.2019.000113](https://doi.org/10.15625/vap.2019.000113), đọc nội dung và hình băng ghi gốc. Đã tải thêm bản ghi số công khai tại trạm DLV để kiểm tra. **Chưa xác định bản ghi số nào tạo nên hình trong bài hoặc vị trí nguồn đủ để nối giờ này với từng điểm GIS.**

## Nguồn mới hỗ trợ gì?

[Hình 3 đã render](data/processed/nha_trang_clock_evidence/published_figure3.png), trang PDF 4/trang in 190, ghi rõ giờ GMT trên tiêu đề hai đồ thị. Nội dung trang PDF 2/trang in 188 mô tả khoảng giờ địa phương tương ứng.

| Trường hợp | Đoạn thời gian hiển thị GMT | Quy đổi UTC+7 |
|---|---|---|
| Phú Cường | 18:09:35–18:11:15 ngày 11/10/2017 | 01:09:35–01:11:15 ngày 12/10/2017 |
| Nha Trang | 01:29:20–01:37:40 ngày 18/11/2018 | 08:29:20–08:37:40 ngày 18/11/2018 |

Đây là **đoạn dữ liệu được vẽ**, không phải thời điểm bắt đầu/kết thúc khối trượt hoặc thời lượng sạt lở đã đo. Không suy ra 08:29:20 là giờ phát sinh. Chưa tự đánh dấu onset trên ảnh phổ, hiệu chỉnh thời gian truyền sóng hoặc ước lượng độ chính xác đồng hồ. GMT được hiểu là UTC khi quy đổi, không phải xác nhận hiệu chuẩn thiết bị.

Khoảng hiển thị Phú Cường có chứa mốc khoảng 01:10 đã tìm trong luận án trước đây. Bài mô tả sự kiện Nha Trang khoảng 08–09 giờ sáng cùng ngày, nhưng chỉ nêu cấp thành phố; không đủ nhận dạng đó là điểm nào trong 207 điểm kiểm kê hoặc 54 ứng viên biến đổi ảnh. Không nhập các mốc mới vào nhãn hay sửa giờ nguồn cũ.

Tài liệu thuộc kỷ yếu hội nghị tháng 11/2019. Thành phần `2020/4/26` trong URL lưu PDF không được dùng làm năm xảy ra hay năm hội nghị.

## Có thêm một đợt mưa trong khoảng ảnh

[Bản tin TTXVN ngày 25/11/2018](https://baotintuc.vn/thoi-su/nhieu-noi-o-khanh-hoa-bi-sat-lo-ngap-lut-co-lap-do-anh-huong-bao-so-9-20181125153316863.htm) ghi nhận đợt mưa bão số 9 và sạt lở tiếp diễn ở Khánh Hòa, có ảnh chú thích sạt lở tại Phước Đồng sáng 25/11. Bản chụp HTML và hash được lưu; chưa nối hiện trường trong bản tin với một trong 54 vệt ứng viên.

Đã đối chiếu kho mưa IMERG hồi cứu cho **16 ô** của 54 ứng viên có khoảng ảnh 14–29/11. Tính tổng theo ngày Việt Nam, trung bình theo phần diện tích hợp lệ trong ô 1 km:

| Ngày địa phương | Nhỏ nhất trong 16 ô | Trung vị | Lớn nhất |
|---|---:|---:|---:|
| 18/11/2018 | 137,5 mm | 142,7 mm | 152,2 mm |
| 24/11/2018 | 24,3 mm | 26,8 mm | 31,3 mm |
| 25/11/2018 | 62,6 mm | 63,4 mm | 63,9 mm |

Đây là ước tính từ lưới mưa gốc 0,1 độ, không phải lượng đo tại từng sườn dốc hoặc trạm trong bản tin. Các ô có thể dùng chung pixel mưa; không tạo độ phân giải mưa mới khi gán sang lưới 1 km. Không dùng số liệu sau ngày phát dự báo làm đầu vào cho ngày 18/11. Bảng đầy đủ gồm 224 ô–ngày từ 15–28/11, nằm giữa hai thời điểm chụp, tại [CSV mưa đối chiếu](data/processed/nha_trang_clock_evidence/local_day_rainfall_context.csv).

Khoảng ảnh chứa nhiều đợt mưa và có ghi nhận sạt lở sau ngày 18/11. Vì vậy ảnh 29/11 chưa xác minh độc lập mọi vệt ứng viên hình thành ngày 18/11. Điều này **không bác bỏ** ngày tác giả kiểm kê đã gán: ảnh Planet sau của kiểm kê gốc được công bố là 21/11, sớm hơn đợt ngày 25. Vẫn cần nối đúng đặc trưng/vị trí với bằng chứng nguồn trước khi chốt nhãn.

## Bản ghi số công khai vừa tải

Hai truy vấn hẹp quanh Nha Trang ở EarthScope/IRIS và GEOFON trả HTTP 204. Khi mở rộng hộp tìm kiếm ra Việt Nam và vùng lân cận, EarthScope trả metadata có trạm DLV. Bản ghi `RM.DLV` của mạng RIMES tải được bằng FDSN; một yêu cầu ở mã mạng AD trước đó chỉ trả metadata, không trả waveform trong khoảng đã hỏi. Không dùng kết quả rỗng làm bằng chứng không có tín hiệu.

Tệp `rm_dlv_bh_20181118_0120_0145.mseed` có 209.408 byte, đã giải mã bằng ObsPy 1.5.1: ba kênh BHE/BHN/BHZ, mỗi kênh 30.000 mẫu ở 20 Hz, trong khoảng xấp xỉ 01:20–01:45 UTC ngày 18/11/2018. Kiểm tra cấu trúc không phát hiện khoảng đứt giữa các trace; điều đó chưa xác nhận độ chính xác đồng hồ hoặc đầy đủ mọi dữ liệu sự kiện.

StationXML tương ứng mã mạng RM định danh DLV là “Dalat Central Vietnam”, tọa độ khai báo 11,952° Bắc; 108,481499° Đông. Khoảng cách đến tâm vùng kiểm kê đang xem khoảng 79,2 km. Chưa nhận dạng đây là trạm của hình công bố, chưa định vị hoặc phân loại nguồn rung.

[Đồ thị kiểm tra ba kênh](data/processed/nha_trang_clock_evidence/dlv_receiver_diagnostic.png) dùng bộ lọc chẩn đoán 2–9 Hz bậc 4, zero-phase, đơn vị counts chưa hiệu chỉnh đáp ứng thiết bị. Vùng tô màu chỉ là đoạn giờ ghi trên hình công bố, không đánh dấu tín hiệu đã được xác nhận là sạt lở. Bản MiniSEED gốc được giữ nguyên; không bù dữ liệu thiếu, không gán nhãn từ biên độ hay việc thiếu đỉnh sóng. [QA tệp và kênh](data/processed/nha_trang_clock_evidence/dlv_waveform_qa.json).

## Nguồn bổ sung

- Ngưỡng đầy đủ theo độ lớn **động đất** trong bài không phải giới hạn phát hiện mọi sạt lở. Không dùng thiếu sự kiện địa chấn để tạo mẫu âm sạt lở.
- [Nghiên cứu Nha Trang năm 2026](https://doi.org/10.1007/s40515-026-01077-1) có bản xem trước công khai; phần Data Availability ghi dữ liệu cấp khi liên hệ tác giả. Chỉ tải HTML xem trước và hai ảnh thu nhỏ công khai; chưa lấy toàn văn hoặc dữ liệu gốc, chưa gửi liên hệ.
- Kiểm tra lại kho công khai `dangkinhbac/BBN_landslide`: tại lần kiểm tra này chỉ có `Landslide_BBN_V3.neta`, không có bảng mẫu trong danh sách tệp hoặc tài sản release. Không tạo nhãn quan trắc từ xác suất của mạng Bayes.

## Tái lập

Trong thư mục kit, cài gói tùy chọn bằng `.venv\Scripts\python -m pip install -r requirements-seismic.txt`, chạy `inspect_dlv_waveform.py`, rồi `audit_published_seismic_clocks.py` bằng Python trong `.venv`. Cần nguồn PDF/biên nhận, MiniSEED, StationXML, các bản chụp nguồn, raster mưa và kết quả rà ứng viên đã lưu. Script kiểm tra hash, quy đổi múi giờ, kiểm tra kênh, xuất đoạn hiển thị, render lại trang nguồn và tính bảng mưa. Kết quả tại `data/processed/nha_trang_clock_evidence/summary.json`.

Nhận xét về giờ trên hình nằm trong `published_seismic_clock_review.json`; [bảng đoạn thời gian](data/processed/nha_trang_clock_evidence/published_clock_segments.csv) giữ cờ không phải thời lượng sạt lở. Chưa tạo thêm nhãn dương/âm, chưa thay đổi bộ train hoặc trạng thái sẵn sàng huấn luyện 24 giờ.
