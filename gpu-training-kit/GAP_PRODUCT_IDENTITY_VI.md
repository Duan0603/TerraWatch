# Quyết định với 7 giờ mưa còn thiếu

**Giữ nguyên raster mưa và bộ train hiện tại.** Chưa trộn Early, Late, GSMaP hoặc ERA5-Land vào chuỗi. Lưu Early riêng để thiết kế và đánh giá đầu vào có độ trễ cho mục tiêu dự báo 24 giờ; không chỉ thay bảy giờ trong chuỗi Late bằng Early rồi coi là chuỗi vận hành nhất quán.

## Kiểm tra thực tế

Đã đọc metadata và tính SHA256 toàn bộ **42 tệp**, gồm ba nhóm × 14 nửa giờ. **14/14 cặp GES DISC–PPS Late trùng toàn bộ tệp**, không còn chỉ là kết quả trên mẫu. Early khác SHA256 ở 14/14 cặp.

Tên nhóm GES DISC/PPS ở đây theo nhãn thư mục tải đã có; lượt kiểm tra này chưa xác minh độc lập URL/nhật ký tải gốc. Danh tính DOI/metadata bên trong và SHA256 toàn tệp được kiểm tra trực tiếp.

Nhóm được gọi là “V07C” thực chất có tên ngoài `3B-HHR-L...V07C.HDF5`, DOI nội bộ `10.5067/GPM/IMERG/3B-HH-L/07`, tên nội bộ đuôi `V07C.RT-H5` và `ProcessingSystem=PPS-NRT`. Đó là **Late**, cùng danh tính sản phẩm với nhóm PPS Late. `V07C` là mã phiên bản, không tự biểu thị Final.

[Danh mục GEE chính thức](https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07) mô tả bộ sưu tập có sản phẩm tạm thời rồi được thay thế, dẫn cả DOI Late lẫn Final; hiện ghi không có permanent sau 30/09/2025 do chuyển phiên bản. Vì vậy tên bộ sưu tập GEE cũng không đủ xác định mọi giờ đều là Final. Định danh cần bám metadata của tệp cụ thể.

Hai đường tải cho cùng nội dung không chứng minh PPS vừa xử lý lại dữ liệu. Không có kiểm tra phiên bản trước/sau trong lượt này. Hai sản phẩm khác nhau cũng chưa phải hai phép đo độc lập: Early và Late vẫn thuộc IMERG và có thể chia sẻ đầu vào. Tương quan cao/thấp chưa chứng minh nguồn nào chính xác hơn nếu chưa có quan trắc đối chứng phù hợp.

Metadata còn có `ProductVersion=07B` trong khi tên tệp mang `V07C`; giữ nguyên cả hai trường để đối chiếu, không tự sửa. Thời gian tạo tệp trễ khoảng 4,59–5,08 giờ (Early) và 14,68–15,17 giờ (Late), tính từ **đầu khoảng đo nửa giờ** trong các tệp này. Đây không phải bằng chứng thời điểm tệp đã được người dùng tải được; `historical_available_at` vẫn trống.

## Bảng kiểm kê và chạy lại

R01/R03 của bảng kiểm kê cũ cần đọc cùng đính chính này: Late đã tải đủ; “V07C” ở đây chính là Late; trạng thái Early-only hoặc Late chưa tải là cũ. Không gọi trường hợp này là Final trùng Late hoặc kết luận tái xử lý chỉ từ SHA256.

```text
python audit_gap_product_identity.py
```

Cần `h5py` và ba thư mục tệp đã tải. Đầu ra trong `data/processed/gap_product_identity/`:

- `all_granule_metadata.csv`: 42 định danh, metadata gốc, SHA256 và thời gian tạo.
- `all_pair_hashes.csv`: đủ 14 cặp đối chiếu theo nửa giờ.
- `summary.json`: kết luận và giới hạn.

Không đọc thông tin đăng nhập, không thay đổi tệp nguồn, không sửa bảng đặc trưng hoặc chạy train. Mật khẩu đã từng lộ trong hội thoại cần được chủ tài khoản thay đổi tại dịch vụ; không đưa mật khẩu vào các tệp dữ liệu hay gói chia sẻ.
