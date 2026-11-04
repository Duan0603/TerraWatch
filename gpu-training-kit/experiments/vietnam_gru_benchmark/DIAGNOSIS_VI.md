# Vì sao bản đầu báo động toàn bộ?

Đã chẩn đoán checkpoint gốc và chạy một phép thử có kiểm soát ngày 04/11/2026. **Chưa giải quyết được chất lượng cảnh báo; không dùng bản này để vận hành.**

## Các nguyên nhân đã thấy

1. **Ngưỡng tối đa F1 gần với báo động mọi nơi.** Validation có 505/887 nhãn 1 (56,93%). Nếu báo dương mọi mẫu, F1 đã bằng 0,7256. Thuật toán chọn ngưỡng 0,0009755, đạt F1 0,7287 — chỉ hơn 0,0031. Ngưỡng này báo dương 881/887 mẫu validation, nhầm 376/382 mẫu nhãn 0. Đây là kết quả đúng của tiêu chí đang dùng, không phải lỗi so sánh dấu hay làm tròn ngưỡng.
2. **Một đặc trưng lệch rất mạnh ở nhóm validation 7.** Trung vị trường `fautltDiME` của nhóm này khoảng 354.170 đơn vị nguồn, so với khoảng 5.912–11.115 ở ba nhóm train. Sau chuẩn hóa bằng train, giá trị cực đại của nhóm 7 lên tới 53,89 độ lệch chuẩn. Chưa có căn cứ kết luận đây là lỗi đơn vị; có thể là khác biệt địa lý hoặc cách tạo đặc trưng, cần đối chiếu nguồn.
3. **Mô hình nhạy với độ lệch đó nhưng cũng phân biệt hai lớp còn yếu.** Nhóm 7 có 40 mẫu, 25 nhãn 1, nhưng điểm GRU trung vị chỉ 0,00178. Giữ nguyên mô hình và thay riêng đầu vào chuẩn hóa của đặc trưng đó bằng mức trung bình train làm điểm trung vị lên 0,28657. Đây chỉ là phép dò độ nhạy trong mô hình, không phải sửa đúng dữ liệu hoặc chứng minh quan hệ vật lý.

Ở test gốc, điểm mô hình nằm khoảng 0,03796–0,87662, đều cao hơn ngưỡng 0,0009755. Vì vậy cả 693 mẫu bị báo dương. Không thay đổi checkpoint, ngưỡng, dự đoán hay báo cáo gốc khi chẩn đoán.

## Đã thử sửa có kiểm soát

Train lại từ đầu với cùng split, seed, kiến trúc, optimizer và tiêu chí chọn checkpoint; **bỏ ảnh hưởng riêng `fautltDiME` bằng cách đặt kênh chuẩn hóa đó về 0 ở mọi tập**. Giữ nguyên dữ liệu nguồn. Lượt thử mới chỉ dự đoán/đánh giá validation, chưa chạy test.

| Chỉ số validation | Bản gốc | Bỏ đặc trưng đứt gãy |
|---|---:|---:|
| Average precision | 0,6213 | 0,6287 |
| ROC AUC | 0,5572 | 0,5651 |
| Tỷ lệ mẫu bị báo dương tại ngưỡng tối đa F1 | 99,32% | 99,21% |
| Nhãn 0 bị báo dương | 376/382 | 375/382 |

Bản thử dừng sớm sau 22 epoch, checkpoint tốt nhất epoch 14. Các chỉ số chỉ nhích nhẹ trong một lần chạy; chưa có căn cứ khẳng định cải thiện tổng quát. **Bỏ đặc trưng này chưa giải quyết được báo động tràn lan.** Không tiếp tục thay nhiều thứ hoặc chọn mô hình theo test.

## Đổi ngưỡng có đủ không?

Khảo sát đường đánh đổi của bản bỏ đặc trưng trên **validation**:

| Giới hạn tỷ lệ nhãn 0 bị báo động | Tỷ lệ nhãn 1 phát hiện được tốt nhất trong khảo sát |
|---|---:|
| Không quá 10% | 13,47% |
| Không quá 20% | 28,51% |
| Không quá 30% | 39,01% |

Giảm báo động giả bằng ngưỡng sẽ bỏ sót nhiều mẫu nhãn 1. Các giới hạn trên chỉ là khảo sát, chưa phải yêu cầu vận hành được chấp thuận. Không chọn hoặc triển khai ngưỡng mới. Nhãn 0 là nhãn tác giả, chưa được xác minh thành ngày không sạt lở có giám sát.

## Bước tiếp theo nên làm

Ưu tiên kiểm tra ý nghĩa, đơn vị và mốc thời gian của mưa `F17→F30` và các biến địa hình từ nguồn công bố; đối chiếu cách tạo nhãn và nhóm sự kiện. Chưa dùng mưa cùng/sau ngày xảy ra để gọi kết quả là dự báo trước 24 giờ. Chỉ cải tiến tiếp sau khi xác định được đầu vào/nhãn nhất quán, đồng thời chốt yêu cầu cân bằng bỏ sót–báo động giả. Không cần thêm GPU cho phép thử nhỏ này.

Test cũ đã được xem để chẩn đoán. Nếu dùng kết quả test đó để quyết định thiết kế tiếp theo, phải coi nó là dữ liệu phát triển và cần một tập đánh giá cuối độc lập mới. Không trình bày việc đánh giá lại liên tục trên test cũ là bằng chứng tổng quát hóa độc lập.

## Tái chạy và tệp

```bash
python train.py --device cpu --epochs 40 --omit-fault-distance --validation-only --out outputs/no_fault_validation
python diagnose.py --ablation-run outputs/no_fault_validation
```

Mặc định `diagnose.py` rà bản gốc ở `outputs/`; dùng `--run first_cpu_run` nếu chạy với checkpoint gốc trong gói ZIP. Chẩn đoán cần `split_manifest.csv` và `test_predictions.csv` gốc bên cạnh checkpoint; bản gói v2 đã kèm hai tệp này. Dùng `--out` để lưu kết quả ở thư mục khác.

- `outputs/diagnostics/diagnosis.json`: số liệu và hash bản gốc được giữ nguyên.
- `inventory_diagnostics.csv`, `feature_shift.csv`: đối chiếu từng nhóm/đặc trưng.
- `fault_distance_sensitivity.csv`: phép dò độ nhạy, không phải mô hình đã sửa.
- `validation_tradeoffs.csv`: các điểm khảo sát ngưỡng, không dùng test để chọn.
- `diagnosis.png`: biểu đồ phân bố điểm và độ lệch đặc trưng.
- `outputs/no_fault_validation/`: checkpoint, lịch sử và dự đoán validation của lượt thử.

Mã tự kiểm tra hash nguồn, tái lập kết quả gốc, so khớp dòng validation và cấm ghi lượt validation-only vào thư mục còn chứa dự đoán test cũ. Không thay đổi bảng 299 UNKNOWN hay bộ train NEXT24H chính.
