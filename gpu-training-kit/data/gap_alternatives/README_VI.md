# Dữ liệu thay thế cho 7 giờ thiếu trong GPM

Đã tải về ba tệp GeoTIFF. Mỗi tệp có đúng 7 band, một band cho mỗi khoảng 1 giờ.
Không sửa, ghi đè hay tự động ghép vào bộ GPM gốc.

| Band (giờ bắt đầu UTC) | Khoảng giờ Việt Nam (UTC+7) |
|---|---|
| 20260601_05 | 01/06/2026 12:00–13:00 |
| 20261019_05 | 19/10/2026 12:00–13:00 |
| 20261019_17 | 20/10/2026 00:00–01:00 |
| 20261019_18 | 20/10/2026 01:00–02:00 |
| 20261019_19 | 20/10/2026 02:00–03:00 |
| 20261019_20 | 20/10/2026 03:00–04:00 |
| 20261019_21 | 20/10/2026 04:00–05:00 |

## Các tệp

- gsmap_raw.tif: JAXA GSMaP V8 hourlyPrecipRate, bản chưa hiệu chỉnh trạm.
- gsmap_gauge_adjusted.tif: cùng nguồn, hourlyPrecipRateGC, bản hiệu chỉnh trạm.
- era5_land.tif: ECMWF ERA5-Land total_precipitation_hourly, tái phân tích.
- manifest.json: ID nguồn, band, UTC, quy đổi đơn vị, thống kê và SHA256.

Tất cả đầu ra là mm trong mỗi khoảng giờ, lưới khớp đúng raster GPM hiện có
(74 x 150 pixel, EPSG:4326). Lấy mẫu nearest-neighbour; không làm tăng độ chi tiết.
GSMaP dùng ảnh mang timestamp giờ H. ERA5-Land dùng ảnh H+1 cho lượng tích lũy
trong H..H+1; band hourly đã được GEE sai phân, chỉ nhân 1000 để đổi m sang mm.

## Kết quả kiểm tra

- Mỗi bản GSMaP có 3205 pixel hữu hạn trong vùng nghiên cứu ở cả 7 giờ; không có số âm.
- ERA5-Land có 2936 pixel hữu hạn mỗi giờ, thiếu ở một số khu vực ven bờ/đảo.
- ERA5-Land có 46 giá trị âm rất nhỏ; nhỏ nhất khoảng -0.00000745 mm.
  Giữ nguyên số gốc để kiểm toán, không tự ép về 0. Cần chính sách QC trước khi sử dụng.
- Hai tệp GPM gốc tháng 6 và tháng 10 vẫn khớp MD5 đã tải trước đó.

Đây là nguồn thay thế, không phải dữ liệu GPM được khôi phục. Trước khi ghép để train,
đo chênh lệch giữa nguồn trên các giờ xung quanh có GPM, xác định chính sách nguồn
và gắn cờ source/provider cho mọi ô được thay. Không coi reanalysis là đầu vào đã
có sẵn trong một phép thử dự báo vận hành tại thời điểm lịch sử.

## GPM gốc tại NASA

CMR tìm thấy 14 granule Late V07 tương ứng, nhưng tải HTTPS trả401 và yêu cầu
NASA Earthdata riêng. Chưa tải các granule gốc. Danh sách tệp và URL nằm trong
../raw/nasa_gap_granule_search.json; không có mật khẩu/token trong gói.
Nếu muốn tiếp tục giữ cùng nguồn GPM, cần tự đăng ký/đăng nhập Earthdata:
https://urs.earthdata.nasa.gov/

## Nguồn đối chiếu

- https://developers.google.com/earth-engine/datasets/catalog/JAXA_GPM_L3_GSMaP_v8_operational
- https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_HOURLY
- https://confluence.ecmwf.int/pages/viewpage.action?pageId=197702790
- https://gpm.nasa.gov/data/imerg

Tải lại: python download_gap_alternatives.py từ thư mục gốc của bộ kit.
