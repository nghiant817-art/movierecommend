# Phase 3 — Item-based Collaborative Filtering

Ngày 18/11/2026. Đã fit, tuning, kiểm tra save/load và tích hợp mã giao diện. MF MovieLens và đánh giá test chưa thực hiện.

## Thuật toán và protocol

Fit 90.570 rating train, regularized bias với lambda=10 và 20 vòng cập nhật. Cosine trên residual quan sát, chuẩn hóa bằng toàn bộ norm residual của mỗi phim. Ô chưa quan sát không được xem là rating 0. Chỉ giữ similarity dương, bỏ đường chéo, min-common=3, shrinkage n/(n+s). Top-neighbors chọn trước theo từng phim; nếu bằng điểm ưu tiên movie_id nhỏ.

Dự đoán bằng baseline + trung bình residual có trọng số similarity từ lịch sử train. Không có hỗ trợ thì dùng baseline. Score xếp hạng không clip để tránh tạo hòa điểm; RMSE chính clip về [1,5], đồng thời ghi RMSE chưa clip.

Thử đủ 6 cấu hình neighbors={40,100,200}, shrinkage={10,50}. Không cấu hình nào fallback quá 50%, nên không mở rộng grid. Chọn theo Recall@10; nếu hòa ưu tiên RMSE warm thấp hơn, ít neighbors hơn, shrinkage thấp hơn. Cấu hình chọn: **40 neighbors, shrinkage=10, min-common=3**. Config 200/50 có RMSE thấp hơn (1,005344) nhưng không thắng tiêu chí Recall@10 đã chốt.

Catalog giữ nguyên 1.666 phim train, loại phim user đã thấy; cùng 841 user ranking và 4.710 rating warm như baseline. Không thay catalog để nâng điểm. Chỉ đọc train/validation, chưa đánh giá test.

## Validation

| Model | RMSE warm | Precision@10 | Recall@10 | Recall@20 |
|---|---:|---:|---:|---:|
| Popularity | N/A | 0,029132 | 0,084126 | 0,144828 |
| Bias-only | 1,009363 | 0,017241 | 0,046889 | 0,078656 |
| Item-CF được chọn | 1,051405 | 0,009156 | 0,027566 | 0,050654 |

CF chưa vượt baseline. Đây là kết quả validation dùng chọn cấu hình, không phải kết quả test độc lập. Không kết luận mô hình cá nhân hóa luôn tốt hơn popularity.

## Diagnostics

- 4.398/4.715 rating validation có láng giềng hỗ trợ; fallback 6,72% bao gồm unknown item và không có láng giềng.
- 840/841 user ranking có ít nhất một gợi ý Top-20 được CF hỗ trợ.
- Số rating train trung vị của phim được gợi ý Top-20: Popularity 310, Bias-only 183, Item-CF 78.
- 6,43% gợi ý CF là phim có dưới 5 rating train; hai baseline là 0%.
- Trung vị số láng giềng hỗ trợ trong Top-20 CF là 1; 2,50% gợi ý Top-20 dùng baseline fallback.
- Những thống kê này cho thấy hỗ trợ còn mỏng; chưa chứng minh đây là nguyên nhân duy nhất làm ranking thấp. Không âm thầm đổi score hoặc lọc bớt catalog.

## Người dùng mới và app

Người mới chấm 1–5 sao trong session; user bias được ước lượng từ rating phiên với regularization=10, giữ nguyên item bias và similarity đã học. Không huấn luyện lại khi đổi widget. Không có rating trong catalog thì trả Popularity với nhãn rõ ràng; có rating thì CF kèm số phim fallback. Không lưu rating phiên vào file. Dưới 5 rating có thông báo ít thông tin. Có cập nhật rating và xóa toàn bộ phiên.

Chế độ người mới là demo; chưa có benchmark cold-start định lượng. Cache giữ model dùng chung nhưng logic suy luận không thay đổi model; rating riêng nằm trong session_state.

## Kiểm chứng và giới hạn

- 12 unit tests PASS, 1 AppTest SKIPPED (opt-in), 4,48 giây.
- Kiểm tra cosine/shrinkage bằng đáp án tính tay; weighted residual; min-common, self-edge, giới hạn neighbors; fallback/unknown IDs; không thay đổi model khi dùng rating phiên.
- Model save/load so sánh dự đoán toàn validation, atol=1e-12: PASS.
- Compile mã app/src/scripts/tests: PASS.
- AppTest đã bổ sung chọn CF, nhập và xóa rating phiên nhưng chưa chạy được do môi trường chặn socket. Chưa xác nhận bố cục hoặc tương tác qua trình duyệt. Cách chạy trực tiếp ở QUICKSTART.

## Tái tạo và đầu ra

Chạy scripts/train_cf.py sau train_baselines.py, rồi scripts/diagnose_cf.py. Kết quả: results/phase3/validation_report.json, validation_metrics.csv, tuning.csv, diagnostics.json. Artifact local: models/item_cf_train/model.npz và metadata.json, có checksum train, validation, split manifest, model. ZIP loại dữ liệu, artifact chứa ID và per-user metrics; tái tạo tại máy người chạy.

Bước tiếp theo: MF bằng TensorFlow Recommenders trên MovieLens, early stopping và export NPZ. Chưa refit train+validation hoặc mở test ở giai đoạn này.
