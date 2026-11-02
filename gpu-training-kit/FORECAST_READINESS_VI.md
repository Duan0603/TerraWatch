# Giữ mục tiêu dự báo 24 giờ — kiểm tra điều kiện train

Người dùng xác nhận tiếp tục dự báo 24 giờ ngày 02/11/2026. Không đổi mục tiêu thành bản đồ nguy cơ dài hạn.

Đã kiểm tra 2.956 ô–cửa sổ ngày: **0 dòng vượt qua các điều kiện tài liệu hiện có**, dù 2.813 dòng đạt độ phủ các biến. Có 2.410 cửa sổ kéo dài nhiều ngày; 17 báo cáo ứng viên có sai số vị trí nguồn là 1 km (1 báo cáo) hoặc 5 km (16 báo cáo), chưa đủ để tự khẳng định đúng ô 1 km. Toàn bộ 299 bản ghi rà soát không xảy ra chưa có trường bằng chứng được điền và chưa được đánh dấu xác minh.

## Phát hiện từ nguồn

1. **Phước Đồng, `reports:4528`:** nguồn đã lưu mô tả sáng 20/12/2016, nhân chứng nói khoảng 4 giờ. Nếu hiểu là giờ Việt Nam UTC+7 theo văn cảnh đã ghi nhận, thời điểm minh họa là khoảng 21:00 UTC hôm trước. Mốc nghiên cứu 00:00 UTC ngày 20/12 nằm khoảng ba giờ sau đó; một phần chuỗi mưa trước mốc có thể đã xảy ra sau sạt lở. Không coi giờ nhân chứng xấp xỉ là mốc đo chính xác. [VnExpress](https://e.vnexpress.net/news/news/4-killed-as-landslide-buries-houses-in-central-vietnam-3516126.html)
2. **QL4D, `reports:3972`:** bài tổng hợp đăng 15/08/2015 nêu vị trí Km67+800 và dùng cách gọi tương đối ngày trước đó. Danh mục ghi 12/08. Bài tổng hợp có thể giữ văn cảnh của bản tin gốc, nên không đủ căn cứ sửa thành 14/08 hoặc kết luận ngày danh mục sai. [VietNamNet](https://vietnamnet.vn/en/social-news-158-E138825.html)
3. **Nhơn Đức, `reports:13108`:** bài SGGP có bối cảnh sạt bờ, nhà rơi xuống kênh, nhưng chưa xác nhận chính sự kiện ngày 31/08/2012 trong danh mục. Chỉ dùng làm đầu mối kiểm tra cơ chế, không tự đổi nhãn hay ngày. [SGGP](https://en.sggp.org.vn/rainy-season-worrisome-for-residents-in-landslide-prone-areas-post50591.html)

Đã lưu thêm hai trang nhà xuất bản và SHA256. Ba nhận định nằm trong `forecast_source_constraints.json`. Không sửa ngày/tọa độ nguồn hoặc các bảng đặc trưng đã tạo. Các bảng đó vẫn chỉ phục vụ nghiên cứu hồi cứu, chưa được chứng nhận đầu vào trước sự kiện.

## Các điều kiện cần giải quyết

- **Nhãn dương:** vị trí hoặc vùng sai số đủ để gán đơn vị; bằng chứng sạt lở do mưa; cửa sổ xảy ra nằm trong đúng 24 giờ cần đánh giá. Không nhất thiết phải biết chính xác từng phút nếu ngày địa phương và cửa sổ 24 giờ đã được căn chỉnh, nhưng không được lấy ngày xuất bản làm ngày xảy ra.
- **Nhãn âm:** có quan trắc đủ toàn đơn vị và cửa sổ, kèm giới hạn phát hiện và bằng chứng nguồn. Không có tin báo hoặc không thấy một vết trên một ảnh không tự chứng minh không xảy ra.
- **Đầu vào trước dự báo:** thời điểm IMERG/GFS thực sự sẵn có, đúng khoảng hiệu lực dự báo và đúng phiên bản dữ liệu. Thời điểm chạy GFS không tự thay cho thời điểm tệp sẵn có; bản dữ liệu hồi cứu không tự chứng minh lịch sử phát hành.
- **Đánh giá:** giữ các sự kiện/bão tương quan cùng nhóm, khoảng đệm không gian và thời gian phù hợp. Chưa gán split ngẫu nhiên để tạo kết quả đẹp.

Đã chuẩn bị [bản yêu cầu dữ liệu](DATA_REQUEST_24H_VI.md) để dùng với giảng viên/đơn vị có quan trắc. Chưa gửi cho ai. Cần ưu tiên bằng chứng nhãn và lịch sử phát hành; tải thêm raster không tự xử lý được các khoảng trống này. Nếu lịch sử phát hành không thể phục hồi, hướng tiếp theo phù hợp là lưu đầu vào dự báo thực tế từ thời điểm thu thập trở đi và đối chiếu với sự kiện được xác minh, vẫn giữ mục tiêu 24 giờ.

## Kết quả kiểm tra

Chạy `python audit_forecast_readiness.py`. Kết quả ở `data/processed/forecast_readiness/window_blockers.csv` và `summary.json`: từng dòng có nguyên nhân giữ lại, dấu vân tay nguồn và kết quả kiểm tra tài liệu. Đây là công cụ chẩn đoán, không phải bộ cấp nhãn hoặc xác nhận tự động đủ điều kiện train. Các mã nguyên nhân có thể trùng trên cùng dòng, không cộng thành số mẫu.
