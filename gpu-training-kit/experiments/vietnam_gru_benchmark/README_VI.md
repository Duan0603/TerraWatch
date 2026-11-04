# GRU thử nghiệm trên dữ liệu công bố tại Việt Nam

Cập nhật: đã [chẩn đoán ngưỡng và thử bỏ một đặc trưng trên validation](DIAGNOSIS_VI.md). Kết quả cho thấy chưa thể khắc phục báo động tràn lan chỉ bằng thao tác đó.

Đã [kiểm tra thời gian từ bài toàn văn và notebook](TEMPORAL_AUDIT_VI.md): 1.998/2.759 mẫu thuộc các đợt nhiều ngày; chưa xác minh timestamp và thời điểm sẵn có cho F1–F30. Bộ này tiếp tục được giữ là benchmark hồi cứu.

Đã chạy được lượt train đầu tiên. Đây là **benchmark hồi cứu theo nhãn tác giả**, chưa phải mô hình dự báo trước 24 giờ hay mô hình phủ toàn Việt Nam. Mục tiêu NEXT24H của dự án chính được giữ nguyên.

## Nguồn và những gì đã có

Nghiên cứu [An ensemble neural network approach for space–time landslide predictive modelling](https://www.sciencedirect.com/science/article/pii/S1569843224003911) cung cấp [kho dữ liệu/mã của tác giả](https://github.com/spacekatze/vietnam-gru). Bài xác định đây là hindcasting; mở rộng sang mưa dự báo là hướng chưa được kiểm nghiệm trong nghiên cứu đó.

Đã clone commit `18d3836e8d70b7d03449eab8f9874a01ddf4a424`. ZIP nguồn SHA256 `69b29dbc66b02e3bfaf184adebae1510d1959cc0e199ce80577ab9153e1ebe88`, chứa bảng 2.759 dòng × 89 cột: 1.172 dòng nhãn 1 và 1.587 dòng nhãn 0 theo tác giả; 9 mã inventory, các năm 2017/2018/2020, chuỗi mưa 30 chỉ số ngày và đặc trưng địa hình. Không có tọa độ trực tiếp trong bảng.

Mã ở đây là triển khai GRU gọn riêng, không thực thi notebook tải về và không tuyên bố tái lập chính xác kiến trúc/kết quả bài báo. Dùng 14 bước cuối F17→F30, mỗi bước hai trường max/sum theo thứ tự chỉ số nguồn. Ý nghĩa tích lũy, thời điểm kết thúc mỗi bước và mức sẵn có lúc phát hành dự báo chưa đủ để gọi đây là đầu vào NEXT24H.

## Chạy trên Colab hoặc máy thuê

Chép nguyên thư mục này sang máy thuê, mở terminal tại đây. Cài Python 3.11 và PyTorch có CUDA phù hợp theo [hướng dẫn chính thức](https://pytorch.org/get-started/locally/); Colab GPU thường có sẵn PyTorch. Sau đó:

```bash
python -m pip install -r requirements.txt
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
python train.py --device cuda --epochs 40
```

Kiểm tra GPU phải trả `True`. Nếu không có CUDA, lệnh train yêu cầu CUDA sẽ báo lỗi. Có thể chạy kiểm tra CPU bằng `python train.py --device cpu --epochs 40`.

Lần đầu mã tự tải ZIP nguồn cố định từ GitHub và kiểm tra SHA256 trước khi đọc CSV. Đầu ra trong `outputs/`: `gru_benchmark.pt`, `data_manifest.json`, `split_manifest.csv`, `test_predictions.csv`, `history.json`, `metrics.json`. `--prepare-only` chỉ tải, kiểm tra và chia dữ liệu. `--out` đặt thư mục cho lượt chạy mới; dùng tên khác để giữ lại kết quả cũ.

Nguồn công khai chưa kèm giấy phép rõ trong repository. Gói này không kèm ZIP dữ liệu/mã bên thứ ba; giữ thông tin trích dẫn và kiểm tra quyền trước khi phân phối lại nguồn. Không cần Earth Engine, Earthdata, Drive hay mật khẩu để chạy thử này.

## Chia tập và kiểm tra

| Tập | Năm | Số dòng | Nhãn 1 | Nhãn 0 nguồn |
|---|---|---:|---:|---:|
| Train | 2017 | 1.179 | 494 | 685 |
| Validation | 2018 | 887 | 505 | 382 |
| Test | 2020 | 693 | 173 | 520 |

Không trộn ngẫu nhiên inventory giữa các tập. Kiểm tra không trùng `su_ID` và inventory giữa các tập; các đơn vị lặp giữa tập nếu có sẽ chỉ giữ ở tập muộn hơn. Với dữ liệu hiện tại không cần loại dòng nào theo quy tắc đó. Chưa thể chứng nhận tách biệt khối không gian vì không có tọa độ/hình học trong bảng. Nhiều inventory có thể cùng một đợt thời tiết, không được gọi là 9 cơn bão độc lập.

Chuẩn hóa chỉ fit tập train. Không dùng nhãn, ngày, mã inventory hoặc mã slope unit làm đặc trưng. GRU chọn checkpoint theo average precision validation, dừng sớm sau 8 epoch không cải thiện. Ngưỡng tối đa F1 cũng chỉ chọn trên validation. Test chỉ đánh giá sau khi chọn xong. Logistic regression dùng cùng đặc trưng và tập chia để có mốc so sánh.

## Lượt đầu đã chạy ngày 04/11/2026

CPU, PyTorch `2.15.0+cpu`, seed 42; hoàn tất 21 epoch, checkpoint tốt nhất ở epoch 13. Đã kiểm tra lưu/nạp checkpoint cho cùng dự đoán.

| Chỉ số trên test | GRU | Logistic regression |
|---|---:|---:|
| Average precision | 0,3545 | 0,3040 |
| ROC AUC | 0,6768 | 0,5868 |
| Tỷ lệ nhãn 1 của test | 0,2496 | 0,2496 |

**Hạn chế thực tế:** ngưỡng tối đa F1 ở validation khiến cả 693 mẫu test đều bị báo dương: 173 đúng và 520 báo động giả. Recall 100% ở ngưỡng đó không thể hiện mô hình cảnh báo tốt. Chưa có ngưỡng vận hành hữu ích, chưa hiệu chỉnh xác suất, chưa đánh giá độ bất định qua nhiều đợt độc lập. Không tiếp tục chọn ngưỡng dựa trên test này để làm đẹp kết quả.

Nhãn 0 của nguồn chưa được xác minh riêng thành ngày không sạt lở có giám sát; một số ngày inventory quy chiếu đợt nhiều ngày. Vì vậy không nhập bảng này vào trainer NEXT24H chính, không ghi đè nhãn/mưa cũ và không tự công bố kết quả dự báo 24 giờ. Lượt thử giải quyết việc có pipeline deep learning chạy được; phần kiểm chứng dự báo thực tế vẫn cần bổ sung dữ liệu.
