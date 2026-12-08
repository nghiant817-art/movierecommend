# Phase 5 — Đánh giá test cuối cùng

Ngày 18/11/2026. Đã khóa cấu hình, refit từ đầu trên train+validation, đánh giá test và tích hợp bundle cuối vào app. Không dùng test để chọn cấu hình, epoch hoặc sửa score.

## Thứ tự thực hiện và cấu hình khóa

Khóa lúc 17:24:26 giờ Việt Nam; refit/export hoàn tất trước khi đọc test lúc 17:24:55. configs/final_locked.json ghi nguồn lựa chọn, seed, parameters và checksum mã/dữ liệu liên quan. Báo cáo JSON giữ thời gian UTC chính xác.

- Baseline: lambda=10, 20 vòng; Popularity đếm rating >=4.
- Item-CF: neighbors=40, shrinkage=10, min-common=3.
- MF: dimension=32, L2=0,01, Adam LR=0,001, batch=1024, seed=42, **13 epoch cố định**. Khởi tạo lại, không warm-start, không early stopping bằng test.
- Refit dùng 95.285 rating train+validation, catalog 1.671 phim. Tập fit không giao test theo interaction_id; không trùng cặp user/movie.
- Model final lưu riêng models/final, không ghi đè mô hình train của các bước validation.

## Cohort test

4.715 rating của 943 user; 4.704 rating warm, 11 rating có item chưa biết, không có user chưa biết. Ranking chung cho cả bốn phương pháp gồm **809 user**; 134 user không có positive hợp lệ bị loại và công bố rõ. Có 2.497 positive của warm users, 2.490 nằm trong catalog/ứng viên hợp lệ.

Mỗi user xếp hạng toàn catalog fit, loại lịch sử train+validation. Relevant rating >=4; macro Precision/Recall tại K=5,10,20. Không dùng rating test làm lịch sử và không coi missing là dislike chắc chắn. RMSE chính clip [1,5], đồng thời lưu RMSE chưa clip. Score ranking không clip.

## Bảng kết quả test

| Model | RMSE warm | P@5 | R@5 | P@10 | R@10 | P@20 | R@20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Popularity | N/A | 0,032386 | 0,049670 | 0,025834 | 0,077441 | 0,021384 | 0,133066 |
| Bias-only | 1,028628 | 0,013597 | 0,020622 | 0,014833 | 0,045735 | 0,014339 | 0,088422 |
| Item-CF | 1,046625 | 0,006180 | 0,008488 | 0,006922 | 0,020169 | 0,007478 | 0,041883 |
| MF | 1,012440 | 0,025711 | 0,040132 | 0,018789 | 0,059044 | 0,016378 | 0,101648 |

MF có RMSE thấp nhất trong mô hình dự đoán rating; Popularity có Precision/Recall cao nhất trong lần chạy này. MF xếp hạng tốt hơn Bias-only và Item-CF. Không suy ra mọi mô hình cá nhân hóa đều thắng baseline phổ biến. Không so trực tiếp sự tăng/giảm giữa validation và test như cùng cohort: catalog và user hợp lệ đã khác nhau.

## Cold-start và hỗ trợ

| Model | RMSE toàn test có fallback | Tỷ lệ fallback | Diễn giải |
|---|---:|---:|---|
| Bias-only | 1,029255 | 0,2333% | 11 item chưa biết, bias item = 0 |
| Item-CF | 1,047199 | 5,6628% | 267 rating thiếu hỗ trợ, gồm 11 item chưa biết |
| MF | 1,013115 | 0,2333% | 11 item chưa biết dùng Bias-only |

CF hỗ trợ 4.448/4.715 rating. Tỷ lệ fallback CF bao gồm thiếu láng giềng nên không cùng nghĩa với chỉ unknown-ID của MF/Bias-only.

Top-20: trung vị số rating fit của phim lần lượt Popularity=324, Bias-only=186, CF=80, MF=168. Tỷ lệ gợi ý phim có <5 rating: 0%, 0%, 5,19%, 0,99%. CF có trung vị 1 láng giềng hỗ trợ; 0,91% gợi ý Top-20 dùng baseline; cả 809 user có ít nhất một gợi ý được CF hỗ trợ. Đây là diagnostics, không chứng minh quan hệ nhân quả và không làm thay đổi catalog.

## Hiệu năng và kiểm chứng

| Phương pháp | Fit giây | Recommend p50 ms | p95 ms |
|---|---:|---:|---:|
| Popularity/Bias-only | 0,072 (fit chung) | 0,233 / 1,507 | 0,322 / 2,539 |
| Item-CF | 0,757 | 0,961 | 1,949 |
| MF | 7,243 | 0,218 | 0,314 |

CPU Windows; TensorFlow 2.21.0; intra/inter threads=2/2, tf.data private pool=2. Latency warm gồm mask/sort, không tính load model. Không phải cam kết hiệu năng máy khác.

- TF/NumPy trên toàn tập refit: max abs error 4,7684e-7, dưới atol=1e-5.
- Cả ba artifact save/load khớp dự đoán trên tập refit với atol=1e-12.
- Process suy luận riêng không import TensorFlow: 943 user × 4 phương pháp = 3.772 kiểm tra Top-20 đạt; không trùng, không chứa seen, score hữu hạn.
- Kiểm tra checksum bundle, mapping, tập fit và thời điểm lock trước test: PASS.
- 16 unit tests PASS, 1 AppTest SKIPPED theo opt-in. Compile mã PASS. Chưa xác nhận tương tác/bố cục giao diện trực tiếp; không coi skipped là passed.

## App và giới hạn còn lại

App tự nạp bundle cuối khi có test_report.json, kiểm tra checksum và metadata. Lịch sử người cũ là train+validation. Trang so sánh hiển thị test; đường học MF vẫn là dữ liệu chọn cấu hình trên validation, được ghi nhãn riêng. Người mới tiếp tục dùng Item-CF/Popularity với rating phiên, không giả lập embedding MF mới.

Giới hạn: một seed, chưa có khoảng tin cậy; per-user split có timestamp ties và không mô phỏng strict global future; dataset 1997–1998; positive quan sát không đầy đủ; chưa benchmark cold-start riêng; chưa kiểm chứng cài sạch và UI trực tiếp.

## Đầu ra

- configs/final_locked.json: khóa trước test, không sửa sau khi xem kết quả.
- results/phase5/test_report.json, test_metrics.csv, diagnostics.csv, inference_check.json, refit_learning_curve.json.
- Local: data/processed/train_validation.csv, models/final/*.npz và metadata.json; không phân phối trong ZIP.
- scripts/evaluate_final.py: khóa/refit/test; không chạy lại khi báo cáo đã tồn tại. scripts/verify_final.py: kiểm tra bundle và suy luận, không tính lại metric test.
- Tái tạo từ ZIP mới: theo QUICKSTART, bảo toàn báo cáo gốc thành reference trước khi chạy pipeline mới. Không chạy thao tác chuẩn bị tái tạo trên workspace đã có final model.

Bước tiếp theo: hoàn thiện UI và kiểm thử trực tiếp, chuẩn bị báo cáo/thuyết trình, diễn tập và kiểm tra cài sạch. Không tiếp tục tuning bằng tập test hiện tại.
