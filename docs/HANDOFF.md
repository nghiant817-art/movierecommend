# Bàn giao CineMatch

## Phạm vi sản phẩm

Ứng dụng Streamlit local có ba trang: Gợi ý phim, So sánh mô hình, Giới thiệu. Hỗ trợ người dùng có sẵn và người mới chấm phim trong phiên. Có lọc thể loại, chọn K, lịch sử đánh giá và xuất CSV. Không có đăng nhập, lưu tài khoản dài hạn, xem video phim, poster API hoặc triển khai công khai.

## File cần đọc

| Nhu cầu | File |
|---|---|
| Chạy app và tái tạo | docs/QUICKSTART.md |
| Kế hoạch và protocol | docs/PROJECT_PLAN.md |
| Kết quả test, cohort, giới hạn | docs/PHASE_5_STATUS.md |
| Kịch bản thuyết trình | docs/DEMO_SCRIPT.md |
| Tình trạng kiểm thử giao diện | docs/PHASE_6_STATUS.md |
| Cấu hình khóa trước test | configs/final_locked.json |
| Bảng kết quả chính xác | results/phase5/test_metrics.csv |

## Cấu trúc chính

- app/app.py: giao diện; không huấn luyện model khi đổi widget.
- src/demo_resources.py: chọn bundle cuối hoặc model train; kiểm tra nguồn dữ liệu khi nạp.
- src/final_bundle.py: kiểm tra checksum bundle cuối, nạp dữ liệu fit và báo cáo.
- src/models/: baseline, Item-CF, MF inference và TFRS training.
- src/evaluation.py: RMSE và ranking trên cùng cohort/catalog.
- scripts/: chuẩn bị dữ liệu, train, refit/test, kiểm chứng, đóng gói.
- tests/: unit tests; AppTest opt-in do cần socket local.

ZIP có mã, config và báo cáo tổng hợp. Dataset, model chứa ID và per-user metrics không nằm trong ZIP. Không chia sẻ lại MovieLens nếu chưa đáp ứng điều khoản nguồn. Dataset và artifact trên workspace hiện tại đã có để demo.

## Dàn ý báo cáo/slide đề xuất

1. Bài toán và mục tiêu: rating prediction và Top-K recommendation.
2. Dữ liệu: MovieLens 100K, schema, nguồn, chất lượng và giới hạn.
3. Protocol: gate split, per-user temporal, train/validation/test, chống leakage, relevance và cohort.
4. Thuật toán: Popularity, Bias-only, residual cosine Item-CF, MF dot+bias dùng TFRS.
5. Thực nghiệm: grid validation, early stopping, khóa cấu hình, refit và bảng test.
6. Sản phẩm: ba trang, luồng người cũ/mới, fallback, xuất CSV.
7. Phân tích: MF thắng RMSE nhưng Popularity thắng ranking; diagnostics support.
8. Giới hạn và hướng phát triển; không tiếp tục tuning trên test đã xem.

Đây là dàn ý để nhóm biên soạn theo mẫu môn học, không phải file Word/slide hoàn chỉnh. Nhóm tự bổ sung tên thành viên, phân công thật, mẫu bìa và yêu cầu giảng viên.

## Checklist trước khi nộp

- [x] Có đủ ba phương pháp bắt buộc và Bias-only bổ sung.
- [x] Có kết quả test thật, cấu hình khóa và provenance.
- [x] Có ứng dụng, hướng dẫn chạy, demo script và bảng CSV.
- [x] Kiểm tra trực tiếp các luồng chính của bản giao diện mới nhất trên máy hiện tại; xem UI_ACCEPTANCE.md về phạm vi còn lại.
- [ ] Cài thử trên máy sạch hoặc máy thành viên khác.
- [ ] Diễn tập 5–7 phút bằng dữ liệu/artifact sẵn có.
- [ ] Hoàn thiện Word/slide theo mẫu và ghi đóng góp thực tế của nhóm.

Không thay đổi mô hình để cải thiện con số test đã công bố. Nếu có sửa lỗi thuật toán thực sự, cần ghi rõ ảnh hưởng và đánh giá lại bằng protocol/tập giữ riêng phù hợp.
