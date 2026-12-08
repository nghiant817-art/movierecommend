# Phase 4 — Matrix Factorization bằng TensorFlow Recommenders

Ngày 18/11/2026. Huấn luyện, tuning và export MF trên MovieLens hoàn tất. Chưa refit train+validation hoặc đánh giá test. Kiểm thử tương tác giao diện cần thực hiện trực tiếp.

## Thuật toán và protocol

Dự đoán = mean train cố định + user bias + movie bias + dot(user embedding, movie embedding). TFRS Model và Ranking task dùng MSE trên rating quan sát. Loss = MSE batch + lambda × tổng bình phương toàn bộ embedding/bias chia số phần tử của chúng. Không regularize mean, không cộng penalty lần thứ hai qua Keras, không huấn luyện trên ô thiếu.

Adam LR=0,001, batch_size=1024, seed=42, CPU, intra/inter threads=2/2, tf.data private pool=2. Embedding khởi tạo mặc định uniform [-0,05;0,05], bias=0. Bật deterministic ops; tái lập vẫn phụ thuộc môi trường/phần cứng.

Fit chỉ 90.570 rating train. Max 50 epoch; dừng sau 5 epoch không cải thiện RMSE warm validation chưa clip, khôi phục epoch tốt nhất. Grid dimension={16,32}, lambda={0,0001;0,001;0,01}; pilot 32/0,0001 chạy trước rồi 5 cấu hình còn lại. Tất cả có loss hữu hạn và dừng sau 18–20 epoch; không mở rộng grid.

Chọn bằng Recall@10; hòa thì RMSE warm thấp hơn, dimension nhỏ hơn, lambda nhỏ hơn. Cấu hình chọn **dimension=32, lambda=0,01, best_epoch=13**, chạy đến epoch 18 rồi dừng. Đây là lựa chọn cho bước refit sau, chưa có test metrics.

## Validation

Cùng 841 user ranking, 4.710 rating warm, catalog 1.666 phim train trừ phim đã chấm. RMSE chính clip [1,5]; ranking không clip. Không thay catalog theo support để nâng điểm.

| Phương pháp | RMSE warm | Precision@10 | Recall@10 | Recall@20 |
|---|---:|---:|---:|---:|
| Popularity | N/A | 0,029132 | 0,084126 | 0,144828 |
| Bias-only | 1,009363 | 0,017241 | 0,046889 | 0,078656 |
| Item-CF | 1,051405 | 0,009156 | 0,027566 | 0,050654 |
| MF | 0,993190 | 0,019857 | 0,056005 | 0,092489 |

MF giảm RMSE so với Bias-only, ranking tốt hơn Bias-only/Item-CF nhưng vẫn dưới Popularity. Chỉ một seed, chưa có độ bất định; chênh lệch nhỏ giữa các lambda không phải bằng chứng mạnh. Validation được dùng cho cả early stopping và chọn cấu hình nên chưa phải đánh giá độc lập.

RMSE MF chưa clip 0,993204; RMSE toàn validation với fallback 0,993858. Có 5/4.715 rating dùng Bias-only do item chưa biết (0,106%); không dùng embedding OOV ngẫu nhiên. MF Top-20 có số rating train trung vị 162; 1,11% gợi ý là phim dưới 5 rating train. Latency warm lần chạy p50=0,250 ms, p95=0,398 ms, không tính nạp model, không cam kết máy khác.

## Kiểm chứng

- TensorFlow vs NumPy trên warm validation của cả 6 cấu hình: sai lệch lớn nhất 4,7684e-7, dưới atol=1e-5.
- Save/load NPZ: dự đoán toàn validation khớp atol=1e-12.
- Process NumPy riêng: 4.715 dự đoán hữu hạn, Top-20 của 943 user không trùng/không chứa seen; recommend/predict khớp atol=1e-5. Không import TensorFlow.
- 14 unit tests PASS, 1 AppTest SKIPPED theo opt-in. Test mới: công thức dot+bias tính tay, unknown fallback, ranking/mask, save-load.
- App thêm MF cho user có sẵn, bảng 4 phương pháp và đường học. Người mới vẫn CF/Popularity vì MF chưa có embedding cho họ.
- AppTest đã bổ sung chọn MF nhưng chưa xác nhận qua trình duyệt do hạn chế socket của môi trường tự động.

## Đầu ra và tái tạo

Chạy scripts/train_mf.py sau train_cf.py, rồi scripts/verify_mf_inference.py và scripts/diagnose_cf.py --include-mf. results/phase4 chứa learning_curves.json, tuning.csv, validation_report.json, validation_metrics.csv, diagnostics.json, inference_check.json. Curves ghi train RMSE tổng hợp qua batch và validation RMSE cuối epoch.

Artifact local models/mf_train/model.npz và metadata.json có parameters, seed, optimizer, versions và checksum train/validation/manifest/model. ZIP không chứa dataset, model có ID hoặc per-user metrics. Người nhận chạy script để tái tạo.

Bước tiếp theo: khóa cấu hình, refit train+validation (MF 13 epoch cố định), đánh giá test cùng cohort, xuất báo cáo cuối. Không tuning theo test.
