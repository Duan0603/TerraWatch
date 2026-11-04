# GeoSentry — gói huấn luyện GPU cho Việt Nam

**Trạng thái hiện tại và gói chuyển máy: đọc [BAT_DAU_TAI_DAY_VI.md](BAT_DAU_TAI_DAY_VI.md).** Đã train benchmark hồi cứu; đã căn giờ và ghép GFS cho 7.471 ứng viên; có bản vá nghiên cứu riêng đủ 7 giờ mưa. Nhãn và mức sẵn có lịch sử vẫn chưa đủ để xác nhận dự báo NEXT24H. Các mục bên dưới là lịch sử chuẩn bị, có số liệu tại từng thời điểm.

Nguồn tìm thêm ngày 02/11/2026: xem [NEW_DATA_SEARCH_VI.md](NEW_DATA_SEARCH_VI.md). Đã tải riêng 19.916 đa giác kiểm kê miền Trung, bộ nhãn ngày Sitka và một mẫu ảnh/mặt nạ Việt Nam. Các nguồn mới chưa được trộn vào dữ liệu train.

Đã rà soát đa giác: 19.402 ứng viên hình học sau chuẩn hóa, 514 bản ghi giữ để kiểm tra. Xem [POLYGON_AUDIT_VI.md](POLYGON_AUDIT_VI.md). Các giá trị GIS 0/1 chưa được dùng làm nhãn huấn luyện.

Đã ghép địa hình và đất cho 19.402 đa giác: 19.401 đạt độ phủ ít nhất 95% cho cả năm biến. CSV và 36 nhóm không gian ở `data/processed/polygon_features/`. Xem [POLYGON_FEATURES_VI.md](POLYGON_FEATURES_VI.md); nhãn và tập train/test vẫn chưa được gán.

Đã tạo lưới nghiên cứu cố định gồm 336.388 ô 1 km và bảng liên kết đa giác/điểm/bản ghi rà soát với ô. Xem [ASSESSMENT_GRID_VI.md](ASSESSMENT_GRID_VI.md). Mọi kết quả ô vẫn là UNKNOWN; chưa đủ nhãn để train dự báo 24 giờ.

Đã tổng hợp địa hình và đất trên toàn bộ 336.388 ô: 294.367 ô đạt độ phủ ít nhất 95% cho cả năm biến. Xem [GRID_FEATURES_VI.md](GRID_FEATURES_VI.md) và `data/processed/grid_static_features_national/`. Bản tập con có liên kết bằng chứng lưu riêng, không thay cho dữ liệu toàn lưới.

Đã ghép mưa 168 giờ và GFS ngày đầu cho các cửa sổ ngày nghiên cứu: 2.956 dòng, 2.813 dòng đạt độ phủ đồng thời các biến. Xem [GRID_RAIN_VI.md](GRID_RAIN_VI.md). Chưa phải nhãn hay đầu vào lịch sử đã xác minh cho train dự báo 24 giờ.

Mục tiêu dự báo 24 giờ đã được xác nhận giữ nguyên. [FORECAST_READINESS_VI.md](FORECAST_READINESS_VI.md) ghi rõ các điều kiện chưa đạt và một trường hợp mốc UTC có thể nằm sau sự kiện. Chưa có dòng vượt qua kiểm tra tài liệu để train; không dùng trực tiếp bảng nghiên cứu làm dữ liệu dự báo trước sự kiện.

Đính chính 7 giờ thiếu: đã kiểm tra đủ 42 tệp; nhóm gọi là “V07C” chính là IMERG Late và trùng SHA256 toàn bộ 14 tệp PPS Late. Xem [GAP_PRODUCT_IDENTITY_VI.md](GAP_PRODUCT_IDENTITY_VI.md). Chưa trộn nguồn hoặc thay đổi bộ mưa/train.

Đã sàng lọc ảnh cho 299 ô chờ rà soát: 103 tệp SCL, 15 cặp vượt ngưỡng mask ở cả hai phía; đã xem trực quan cả 15 cặp và giữ UNKNOWN. Có hai đề xuất nguyên ngày địa phương từ báo cáo đã đọc nguồn. Xem [OBSERVATION_REVIEW_VI.md](OBSERVATION_REVIEW_VI.md); chưa tạo nhãn âm hoặc dữ liệu train mới.

## Trạng thái

Đã chuẩn bị mã CNN 1D + MLP, bộ kiểm tra CPU, tải dữ liệu NASA công khai,
ranh giới quốc gia, mã xuất raster GEE và bản clone NASA LHASA để tham khảo.
LHASA là baseline tham khảo, KHÔNG phải mã deep learning đang huấn luyện ở đây.
Đọc `STATUS.json` và `data/raw/download_manifest.json` để biết tệp thực sự đã tải.
Chưa có CSV ghép nhãn/mưa/đất/địa hình hoàn chỉnh. Không thể bắt đầu train thật
chỉ bằng việc chạy mô hình; dữ liệu thiếu không tự đổi thành dữ liệu giả.

## 1. Mang sang máy thuê

Giải nén gói ZIP; mở terminal tại thư mục này. Python 3.11 hoặc 3.12.
Tạo venv: `python -m venv .venv`; kích hoạt bằng `.venv\Scripts\activate`
(Windows) hoặc `source .venv/bin/activate` (Linux).

Cài PyTorch đúng GPU theo https://pytorch.org/get-started/locally/.
RTX 5090 cần bản có hỗ trợ Blackwell; không cài CUDA build cũ theo tutorial cũ.
Ví dụ CUDA 13.0: `pip install torch --index-url https://download.pytorch.org/whl/cu130`
(kiểm tra driver/OS và bộ chọn chính thức trước khi cài).
T4 có thể dùng bản PyTorch đã cài trong Colab.

`pip install -r requirements.txt`

`python -c "import torch; print(torch.__version__, torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO GPU')"`

## 2. Kiểm tra pipeline (không cần dữ liệu thật)

`python smoke_test.py`

Dữ liệu giả chỉ sinh trong thư mục tạm và được xóa sau kiểm tra. Không có chỉ số
nào từ lần chạy này được coi là kết quả dự báo thật. Kiểm tra này dùng CPU.

## 3. Dữ liệu toàn Việt Nam

`python fetch_public.py` tải lại ranh giới và kiểm kê NASA (cần internet, không GPU).
Các file `candidates` chứa cả nước láng giềng trong khung bao; chỉ file
`vietnam_reports_points.geojson` được lọc country_code VN. Nó vẫn cần xác minh.
Ranh giới geoBoundaries là dữ liệu nghiên cứu nguồn mở, KHÔNG phải bản đồ pháp lý;
cần đối chiếu đầy đủ đảo và vùng theo bộ ranh giới được dự án chấp nhận.

GEE cần Google Cloud project đã đăng ký Earth Engine và xác thực do chính bạn làm:

`earthengine authenticate`

`python export_gee.py --project nhien-504619 --kind terrain --submit`

`python export_gee.py --project nhien-504619 --kind soil --submit`

`python export_gee.py --project nhien-504619 --kind rain --start 2024-01-01 --end 2024-02-01 --submit`

Thay nhien-504619 bằng project thật. Mưa chia theo tháng, không quá 31 ngày/job.
Lặp cho các tháng thực sự cần và theo hạn mức GEE. Mã gửi tác vụ xuất vào Google
Drive/GeoSentry_Vietnam; nó chưa tải các kết quả Drive về máy. Tải GeoTIFF về
data/raw sau khi tác vụ hoàn tất. Xem `SOURCES.md` trước khi chọn giai đoạn.
Không cần bật GPU trong thời gian đợi tải/xuất dữ liệu.

## 4. Ghép dữ liệu và huấn luyện

Theo `DATA_CONTRACT.md`, tạo `data/processed/train.csv` từ dữ liệu đã xác minh.
Đây là bước còn cần làm khi biết độ phủ/độ chính xác nhãn và forecast archive.

`python train.py --data data/processed/train.csv --provenance data/processed/provenance.json --out artifacts/run-001 --epochs 50`

provenance.json cần các mục rain_source, forecast_source, terrain_source, soil_source,
label_audit, availability_policy: ghi nguồn, phiên bản, thời gian trích xuất, cách
xác minh nhãn, phiên bản đơn vị không gian và các mã lần chạy dự báo liên quan.

CPU để kiểm tra: thêm `--cpu`. Mỗi lần chạy dùng output mới. Có early stopping,
mixed precision trên CUDA, checkpoint, baseline cây, chuẩn hóa chỉ từ train và
ngưỡng chọn bằng validation. best model dùng cho đánh giá cuối. Checkpoint cuối có
trọng số/optimizer nhưng chưa có lệnh tự resume; chưa bảo đảm bitwise reproducibility.

Đầu ra: model_best.pt, normalization.npz, feature_schema.json, split_manifest.csv,
history.json, metrics.json, test_scores.csv. Toàn bộ là kết quả thử nghiệm, cần
đánh giá sự kiện/cảnh báo nhầm và hiệu chuẩn trước khi đưa vào hệ thống cảnh báo.
Sao lưu artifacts ra Drive/ổ bền vững trước khi hết phiên thuê.

Không mang .env của dự án, token, cookie hay mật khẩu sang máy thuê.

Project hi?n t?i ?? x?c th?c th?nh c?ng: **nhien-504619**. C?c t?c v? ?? g?i ???c l?u trong earth_engine_project.json; tr?ng th?i n?y l? ?nh ch?p t?i th?i ?i?m ki?m tra, kh?ng t? c?p nh?t.

## T?i li?n t?c ban ??m

Xem COLLECTION_NIGHT.md. B? t?i qu?c gia: `python collect_history.py --download`. Ti?n tr?nh ? NIGHT_PROGRESS.json, log trong data/raw/night_collection.log. Raster th?c ? data/rasters; ZIP m? ngu?n kh?ng ch?a raster. ??i RASTER_QA.json collection_complete=true r?i m?i coi ph?m vi raster l? ??; ??y ch?a ph?i d? li?u supervised ?? gh?p nh?n.

## Tin sạt lở công khai (03/11/2026)

Đã kiểm tra 59 URL, trích nội dung 26 bài và lập 11 hồ sơ ứng viên từ 8 bài chính.
Mở [PUBLIC_EVENT_CRAWL_VI.md](PUBLIC_EVENT_CRAWL_VI.md) để xem bảng, nguồn và cách chạy.
Đây chưa phải nhãn train dự báo 24 giờ; bản nguồn nằm tại `data/raw/public_event_crawl/`.

Đã đối chiếu tiếp cả 11 hồ sơ: xem [PUBLIC_CASE_VERIFICATION_VI.md](PUBLIC_CASE_VERIFICATION_VI.md).
Có 1 liên kết mạnh với bản ghi cũ và 2 vụ có ghim vị trí từ ICL; chưa tự gộp hay tạo nhãn train.

Đã kiểm tra ảnh trước/sau Làng Nủ và Đoàn 337: [EVENT_IMAGERY_REVIEW_VI.md](EVENT_IMAGERY_REVIEW_VI.md).
Có 8 ảnh RGB, ảnh so sánh và 3 khung khu vực cần rà soát; chưa phải polygon hay nhãn đã xác minh.

Đã phác ranh giới ứng viên cho cả hai vùng: [EVENT_DELINEATION_VI.md](EVENT_DELINEATION_VI.md).
Khoảng 69,4 ha ở Làng Nủ và 4,8 ha ở Đoàn 337; chưa xác minh ranh giới khởi phát hay đưa vào bộ train.

Đã bổ sung nguồn khoa học, một hình UAV khảo sát và ba cửa sổ ngày địa phương đề xuất:
[LABEL_VALIDATION_PROGRESS_VI.md](LABEL_VALIDATION_PROGRESS_VI.md). Chưa tạo nhãn train hoặc mẫu âm.

Đã tìm tọa độ Phú Cường trong luận án và đối chiếu ảnh vệ tinh:
[PHU_CUONG_REFERENCE_VI.md](PHU_CUONG_REFERENCE_VI.md). Điểm nguồn cách điểm danh mục khoảng 3,31 km; chưa gắn tọa độ toàn bộ ảnh UAV.

## Rà soát nhãn (02/11/2026)

Đọc [LABEL_AUDIT_REPORT_VI.md](LABEL_AUDIT_REPORT_VI.md). Đã rà soát 12.963 bản ghi; hiện còn 10.577 ứng viên hồi cứu, 2.386 bản ghi cần kiểm tra sau đối chiếu nguồn. Chưa có bộ nhãn dự báo 24 giờ và mẫu âm đã xác minh. Chạy `python audit_labels.py` để tạo lại các bảng kiểm tra.

Đã tải GFS cho 32 ngày và ghép lại 10.577 ứng viên; 10.454 dòng đủ đặc trưng nghiên cứu. Xem [RESEARCH_PREPARATION_VI.md](RESEARCH_PREPARATION_VI.md) để mở CSV và 299 ô cần kiểm tra trước khi gán nhãn không sạt lở. Đây chưa phải dữ liệu train supervised dự báo 24 giờ.

Đã thử truy cập 116 URL và đọc đối chiếu 7 bản ghi; xem [SOURCE_VERIFICATION_VI.md](SOURCE_VERIFICATION_VI.md) để biết hai ngày sai đã sửa và các trường hợp sạt bờ sông cần kiểm tra cơ chế.

Xem [kiểm tra vùng phủ ảnh Lower Mekong](LMR_FOOTPRINT_AUDIT_VI.md): liên hệ lưới 1 km và điểm ngoài vùng phủ, chưa tạo nhãn âm.

Đã [rà ảnh tại 207 điểm Nha Trang](NHA_TRANG_POINT_REVIEW_VI.md): 88 ứng viên đất lộ mới trong 27 ô, còn 119 điểm chưa rõ; chưa tạo nhãn dự báo 24 giờ.

Đã [đọc lại ảnh gần ngày hơn](NHA_TRANG_TEMPORAL_REVIEW_VI.md): 54 ứng viên trong 16 ô có khoảng chuyển tiếp ảnh có thể khoảng 15 ngày; chưa xác minh cửa sổ xảy ra 24 giờ. Sản phẩm AIT tải thêm là đa giác ngập, chưa tạo mẫu âm sạt lở.

Đã [đối chiếu băng ghi địa chấn và các đợt mưa khác](PUBLISHED_CLOCK_EVIDENCE_VI.md), tải bản ghi số RM.DLV ba kênh để kiểm tra; chưa nối bản ghi này với hình công bố hoặc một điểm sạt lở. Khoảng ảnh 14–29/11 còn chứa đợt mưa/sạt lở 24–25/11.
