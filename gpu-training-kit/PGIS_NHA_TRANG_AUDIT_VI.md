# Đối chiếu bản đồ tác động Nha Trang 2018

Cập nhật 04/11/2026. Đây là bằng chứng bổ sung cho khâu xác minh nhãn; chưa phải bộ nhãn train dự báo 24 giờ.

## Nguồn mới đã lấy

[Bài P-GIS ngày 21/11/2018](https://www.p-gis.com/2018/11/vu-sat-lo-at-o-nha-trang-ngay-18-11-2018.html) công bố bản đồ giám sát sự kiện ngày 18/11. Bài ghi sử dụng ảnh Planet ngày 16 và 21/11, ghi nhận hỗ trợ của Hà Thanh Lân, Bùi Quang Huy và Nguyễn Bá Thành cùng các cơ quan thuộc Bộ NN&PTNT khi đó.

Bản đồ nhúng GIS Cloud số `944166` vẫn cung cấp dữ liệu công khai qua GET, không cần đăng nhập. Đã lấy đủ 48 đối tượng của lớp `2551765`, không chỉ ảnh chụp màn hình. Theo [tài liệu API](https://docs.giscloud.com/rest), truy vấn dùng `geometry=geojson`, `epsg=4326`, `perpage=1000`, `page=1`; trường total và số đối tượng đều bằng 48.

Chú giải gốc giải thích rõ:

| Mã | Ý nghĩa nguyên văn | Số đa giác |
|---|---|---:|
| 1 | Sạt lở hoặc bị bùn lấp | 33 |
| 2 | Khu vực có nhà ở bị ảnh hưởng | 15 |

Cả hai nhóm đều là tác động; mã 2 tuyệt đối không phải nhãn không sạt lở. Cả 48 hình học hợp lệ; diện tích hợp nhất khoảng 43,02 ha, tính trên EPSG:32648. Không chỉnh sửa hình học nguồn.

## Kết quả đối chiếu

Đối chiếu toàn bộ 207 điểm Nha Trang trong kho Figshare 14199227:

- 20 điểm nằm trong đa giác nhóm 1; không điểm nào nằm trong nhóm 2.
- 36 điểm cách vùng tác động không quá 100 m, gồm cả 20 điểm nằm trong. 100 m chỉ là bán kính tìm tương ứng, không phải sai số đo của nguồn.
- Trong 54 điểm đã rà có khoảng xuất hiện khả dĩ 15 ngày, 9 điểm nằm trong vùng tác động của nguồn mới.

Sự trùng không gian hỗ trợ chọn ca để rà kỹ hơn, chưa xác nhận hai nguồn mô tả cùng một lần trượt. Vị trí khởi phát có thể nằm ngoài vùng bùn lấp/tác động. Các điểm ngoài bản đồ vẫn UNKNOWN, không phải âm tính.

## Điều còn thiếu

Nguồn không có giờ/ngày riêng từng đa giác, không có chứng cứ quan trắc vắng mặt, chưa xác minh giấy phép tái sử dụng bộ dữ liệu. Ngày 18/11 là quy chiếu của bài và bản đồ, chưa phải thời điểm được xác minh cho từng điểm. Vì vậy thêm **0 nhãn NEXT24H và 0 nhãn âm được xác minh**.

Metadata lớp ảnh phía nam ghi 16→21/11; phía bắc ghi 02→21/11. Không áp khoảng 16→21/11 cho mọi đa giác. Thử lấy ảnh render công khai chỉ nhận PNG trong suốt 1×1; chưa lấy được raster Planet có thể sử dụng và chưa xác minh khả năng xuất ảnh gốc. Không gán hệ quy chiếu cho ảnh xem trước.

Ưu tiên tiếp: kiểm tra trực quan 9 điểm giao nhau với ảnh trước/sau đủ gần, tách rõ vùng khởi phát và bùn lấp, xác minh liên hệ với sự kiện 18/11; đồng thời tìm ca khác và bằng chứng âm tính có giám sát. Nhiều điểm trong một trận mưa không phải nhiều sự kiện độc lập.

## Tệp và chạy lại

- `data/raw/nha_trang_mapping_leads/`: phản hồi API gốc, bài nguồn, biên nhận SHA256.
- `data/processed/pgis_nha_trang_audit/source_impact_polygons.geojson`: đa giác kèm mã và chú giải nguồn, giữ nhãn train rỗng.
- `point_polygon_correspondence.csv`: kết quả cho từng điểm, khoảng cách theo mét, cờ đối chiếu chưa xác minh.
- `spatial_correspondence.png`: bản đồ tổng quan, không phải ảnh vệ tinh.
- `summary.json`: thống kê, cảnh báo, hash đầu vào/đầu ra.
- `pgis_nha_trang_source_pins.json`: hash cố định để phát hiện nguồn bị thay đổi.

Chạy từ thư mục kit: `.venv\Scripts\python.exe audit_pgis_nha_trang.py`.

Script kiểm tra số lượng, tọa độ, hình học, định danh, hash nguồn và bảo toàn bảng 299 UNKNOWN. Không ghi vào dữ liệu mưa, bảng nhãn hay bộ train.
