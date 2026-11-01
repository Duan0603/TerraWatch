# Nguồn dữ liệu tìm thêm — 02/11/2026

Đã tìm nguồn mới ngoài COOLR/Lower Mekong, tải tệp công khai và kiểm tra nội dung thực tế. Dữ liệu mới nằm riêng trong `data/raw/search_candidates/`; chưa trộn vào bảng huấn luyện hoặc thay đổi nhãn cũ.

## 1. Kiểm kê đa giác miền Trung Việt Nam — đã tải

Nguồn: [Zenodo 11095611](https://doi.org/10.5281/zenodo.11095611), nghiên cứu [Das và cộng sự, PLOS ONE 2024](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0308494). CC BY 4.0.

| Tệp shapefile | Số đa giác | Hệ tọa độ |
|---|---:|---|
| Ketsana_landslides | 8.744 | UTM 48N |
| Podul_landslides | 915 | UTM 49N |
| Molave_landslides | 10.257 | UTM 48N |
| Tổng | 19.916 | Không được giả định cùng một CRS |

Đường dẫn: `data/raw/search_candidates/11095611/extracted/Landslide_data/`.

Đã đối chiếu số đa giác với công bố và xác minh MD5 của RAR nguồn. Đây là số hình học kiểm kê, chưa phải số sự kiện độc lập hoặc số mẫu mới sau khử trùng. Cần đối chiếu chồng lấp với dữ liệu hiện có trước khi nhập.

Bài báo cho biết mẫu không sạt lở được tạo ngẫu nhiên ngoài vùng đệm 100 m của các đa giác. Phương pháp đó phục vụ susceptibility; chưa chứng minh không có sạt lở trong từng cửa sổ 24 giờ. Không tự coi các điểm ngoài đa giác là nhãn âm đã quan sát.

Tệp Molave còn có trường `Landslide` gồm 8.109 giá trị 1 và 2.148 giá trị 0, trong khi số hình học toàn tệp khớp số sạt lở công bố. Chưa có bảng giải thích trường để kết luận 0 là không sạt lở. Các trường `gridcode` cũng có cả 0/1; không dùng chúng làm nhãn trước khi xác minh ý nghĩa. Shapefile không có trường giờ xảy ra sự kiện.

## 2. Sitka — tìm được bộ có nhãn theo ngày và mẫu không sạt lở

Nguồn: [bài nghiên cứu NHESS](https://nhess.copernicus.org/articles/23/3261/2023/index.html), [kho tác giả](https://github.com/pattonai/sitka-lews).

Đã clone tại `references/sitka-lews`, commit `5f33735b03791a832f104d08dee62ccfe21a3daa`. CSV `00_sitkalandslidedays.csv` có 6.607 ngày từ 12/11/2002 đến 13/12/2020: 6.602 ngày mang `event=0` và 5 ngày `event=1`, theo bảng nhãn của tác giả.

Đây là dữ liệu Alaska, không phải Việt Nam; không chuyển nhãn âm này sang các địa điểm Việt Nam. Có thể dùng để kiểm tra thiết kế bài toán theo thời gian và cách xử lý mất cân bằng. Những trường mưa có tính cả ngày quan sát không được dùng nguyên trạng làm đầu vào dự báo ngày đó. Năm ngày dương cũng không tự trở thành hàng nghìn sự kiện độc lập để train deep learning.

## 3. GLaD4CD — có ảnh trước/sau và mặt nạ tại Việt Nam

Nguồn: [GLaD4CD v2, Zenodo 14226448](https://zenodo.org/records/14226448), CC BY 4.0. Đã tải metadata và đọc danh mục ZIP từ xa. CSV v1 có bốn tọa độ nằm trong ranh giới Việt Nam đang dùng; một tọa độ khác lọt hộp bao Việt Nam thực ra nằm ngoài ranh giới và không được tính.

Đã lấy riêng bộ `TEST/155` gồm ảnh PRE, POST và mặt nạ CM, tại `data/raw/search_candidates/14226448_vietnam_sample/`. Chỉ tải các member cần xem xét, xác minh CRC32 từng member và lưu SHA256; không tuyên bố đã kiểm tra MD5 toàn ZIP 295 MB.

Cặp ảnh là GeoTIFF 13 băng, 195×239 pixel, EPSG:32648; mặt nạ là PNG 2.048×2.048, có 3.909.703 pixel giá trị 0 và 284.601 pixel giá trị 1, không có tham chiếu địa lý riêng. Chưa xác minh được phép căn chỉnh mặt nạ với ảnh. Không ghép mặt nạ vào raster hoặc trainer khi chưa xử lý vấn đề này.

Bộ này phục vụ nhận dạng thay đổi/vết sạt lở trên ảnh. Pixel nền được gán nhãn trên ảnh chưa tự chứng minh một vùng không xảy ra sạt lở trong một ngày dự báo cụ thể.

## 4. Các nguồn đã kiểm tra nhưng chưa giải quyết được thiếu hụt

- **BBN Tây Bắc Việt Nam:** [nghiên cứu 2026](https://www.sciencedirect.com/science/article/pii/S2212420926004917) công bố có các trường hợp sạt lở/không sạt lở. Đã clone [kho tác giả](https://github.com/dangkinhbac/BBN_landslide), commit `5773fe059e02299deb09bea0fe32c290f28b4970`; tại commit này chỉ có `Landslide_BBN_V3.neta`, chưa có bảng mẫu để kiểm tra/tải. Không suy ra số mẫu đã tải từ số lượng được nêu trong bài.
- **Causal hydrologic priors, Zenodo 18816638:** đã tải XLSX và mã nguồn, MD5 khớp. XLSX chỉ có Italy, Hong Kong và sheet tên OHIO; chưa có Việt Nam hoặc cột nhãn nhị phân trong các sheet. Chưa chạy mã tải về.
- **FORINSEA, Zenodo 6200645:** đã tải ZIP và xem cấu trúc bảng. Đây là hồ sơ thiên tai đa loại; xem nhanh bảng sự kiện đã thấy một số năm tương lai cần kiểm tra. Không đưa trực tiếp vào nhãn 24 giờ.
- **NCEI GFS:** [trang chính thức](https://www.ncei.noaa.gov/products/weather-climate-models/global-forecast) có kho dự báo dài hạn và dịch vụ đặt dữ liệu HAS. Đã kiểm tra các danh sách cloud công khai; chưa thấy các tháng 2007–2013 cần bổ sung trong các nhánh dự báo được duyệt. Chưa gửi yêu cầu HAS hoặc nhập email thay người dùng.
- **CHIRPS3-GEFS:** [nhà cung cấp](https://www.chc.ucsb.edu/data/chirps-gefs) có archive từ 2001, nhưng phần lịch sử bao gồm reforecast và không có năm 2020 trong archive hiện tại. Không dùng reforecast như bằng chứng bản dự báo đã phát hành thật vào năm lịch sử đó.

## Kết quả sử dụng được ngay

Đã có thêm hình học kiểm kê Việt Nam để xác định diện tích vết sạt lở và đánh giá chồng lấp; một bộ nhãn ngày có cả hai lớp ở Alaska để nghiên cứu quy trình; và một mẫu ảnh/mặt nạ Việt Nam để kiểm tra nhận dạng vết sạt. Vẫn chưa tìm được nguồn công khai đáp ứng đầy đủ mẫu không sạt lở Việt Nam được quan sát theo từng cửa sổ 24 giờ. Không thay đổi `real_training_ready=False`.

Các tệp gốc tải trực tiếp từ Zenodo được ghi trong `data/raw/search_candidates/download_manifest.json`, có checksum nhà xuất bản và SHA256. Việc tải/clone không đồng nghĩa đã chạy mã hoặc kiểm chứng độc lập toàn bộ nhãn.
