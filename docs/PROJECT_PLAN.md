# KẾ HOẠCH DỰ ÁN: HỆ THỐNG GỢI Ý PHIM

Phiên bản: 2.0 — 18/11/2026  
Trạng thái: Đã chỉnh theo bản review; sẵn sàng triển khai theo các cổng kiểm tra. Đang chuẩn bị Phase 0, chưa có dữ liệu thực nghiệm hoặc mô hình đã huấn luyện.  
Ngôn ngữ sản phẩm và báo cáo: tiếng Việt.

## 1. Bối cảnh và yêu cầu gốc

Nhóm cần xây dựng một sản phẩm cho đề tài **Hệ thống gợi ý phim**. Repository bike-demand-prediction được gửi trước đó chỉ là tham khảo cách tổ chức một dự án học máy, không phải mã nền hoặc đề tài cần tiếp tục.

Nội dung đọc được từ ảnh đề bài:

| Hạng mục | Nội dung |
|---|---|
| Tên đề tài | Hệ thống gợi ý phim |
| Tài nguyên tính toán | CPU |
| Phương pháp | Popularity baseline, collaborative filtering, matrix factorization |
| Đánh giá | RMSE, Precision@K, Recall@K |
| Công cụ/tài liệu được nêu | TensorFlow Recommenders |
| Nguồn dữ liệu | GroupLens MovieLens |
| Mức độ | Trung bình |

Ảnh không thể hiện rõ tên cột chứa TensorFlow Recommenders. Để bám sát đề bài, kế hoạch chủ động sử dụng thư viện này cho mô hình Matrix Factorization; cần đối chiếu đề cương đầy đủ nếu giảng viên có quy định khác.

### 1.1. Các giả định cần ghi rõ

- Thời gian đề xuất: 4 tuần, chưa phải deadline được người dùng xác nhận.
- Phân công mẫu theo 4 vai trò, chưa biết số thành viên thực tế.
- Sản phẩm chính chạy local bằng Streamlit trên CPU; triển khai online là tùy chọn.
- Dùng MovieLens 100K làm bộ dữ liệu chính; không trộn với ml-latest-small.
- Chưa cam kết ngưỡng độ chính xác trước khi chạy thực nghiệm.
- Không yêu cầu xem phim trực tuyến, thanh toán, đăng ký tài khoản hoặc hệ thống quản trị phức tạp.

## 2. Mục tiêu và phạm vi

### 2.1. Mục tiêu

Xây dựng hệ thống nhận lịch sử đánh giá phim của một người dùng, xếp hạng các phim chưa được người đó đánh giá và trả về Top K gợi ý. Đồng thời, xây dựng quy trình thực nghiệm tái lập được để so sánh ba phương pháp theo chất lượng và chi phí chạy CPU.

Hai nhiệm vụ phải được phân biệt:

1. **Rating prediction:** dự đoán điểm đánh giá 1–5 cho cặp người dùng–phim.
2. **Top-K recommendation:** xếp hạng phim chưa đánh giá để đề xuất danh sách.

RMSE tốt không đồng nghĩa Precision@K/Recall@K tốt. Báo cáo phải phân tích cả hai nhiệm vụ.

### 2.2. Phạm vi bắt buộc — MVP

- Tiền xử lý và phân tích MovieLens 100K.
- Chia train/validation/test và lưu manifest chia dữ liệu.
- Popularity theo số lượt đánh giá tích cực.
- Item-based Collaborative Filtering.
- Matrix Factorization dùng TensorFlow/TensorFlow Recommenders.
- Đánh giá RMSE cho mô hình dự đoán rating và Precision/Recall tại K = 5, 10, 20.
- Giao diện chọn người dùng có sẵn, xem lịch sử và nhận gợi ý.
- Chế độ người mới đánh giá phim, dùng Item-based CF; fallback về popularity khi thiếu thông tin.
- Trang kết quả thực nghiệm, lưu/nạp mô hình, README và hướng dẫn demo. Ba trang chính: Tổng quan, Gợi ý (hai tab người cũ/mới), So sánh.

### 2.3. Mở rộng sau khi MVP ổn định

- Thử MovieLens 1M.
- Lưu hồ sơ người dùng demo bằng SQLite.
- Poster phim từ nguồn ngoài với cơ chế cache và ảnh thay thế.
- NDCG@K, coverage, diversity hoặc một mô hình hybrid.
- Triển khai online.

Không để các mục mở rộng làm chậm việc hoàn thành ba thuật toán và đánh giá bắt buộc. MovieLens 100K không cung cấp sẵn bộ poster; bản MVP dùng tên phim, thể loại và ảnh thay thế, không phụ thuộc API ngoài.

## 3. Sản phẩm và luồng sử dụng

| Trang/chế độ | Chức năng | Tiêu chí hoàn thành |
|---|---|---|
| Tổng quan | Giới thiệu bài toán, dataset, ba phương pháp | Nội dung khớp cấu hình và dữ liệu thực |
| Người dùng có sẵn | Chọn ID, xem lịch sử được phép dùng, chọn phương pháp và K | Gợi ý hợp lệ, không trùng, không chứa phim đã đánh giá |
| Người dùng mới (tab trong trang Gợi ý) | Tìm phim, chấm 1–5 sao, nhận gợi ý; chỉnh sửa nâng cao để sau | Có gợi ý Item-CF hoặc thông báo fallback rõ ràng |
| So sánh mô hình | Bảng metrics, biểu đồ và cấu hình chạy | Đọc file kết quả thật, không nhập số minh họa như kết quả |
| Thông tin/giới hạn trong trang Tổng quan | Nguồn dữ liệu, cách hiểu score, hạn chế | Không gọi score là xác suất thích phim |

Luồng demo người dùng có sẵn:

1. Chọn người dùng có trong tập huấn luyện của model demo.
2. Xem các phim người đó đã đánh giá trong dữ liệu model được phép dùng.
3. Chọn Popularity, Item-CF hoặc MF; chọn K.
4. Nhận các thẻ phim gồm tên, năm nếu trích xuất được, thể loại và score có nhãn đúng.
5. Chuyển thuật toán để đối chiếu kết quả.

Luồng người dùng mới:

1. Khi chưa có rating: hiển thị phim phổ biến, có thể lọc thể loại.
2. Khuyến khích chấm tối thiểu 5 phim; vẫn xử lý được 1–4 rating với cảnh báo ít thông tin.
3. Item-CF dùng trực tiếp các rating của phiên để tính gợi ý, không huấn luyện lại toàn bộ mô hình.
4. Không gọi MF bằng user ID mới rồi ngụy trang kết quả popularity thành MF. Nếu người mới chọn MF, giải thích chưa có embedding và chuyển sang phương pháp hỗ trợ với nhãn rõ ràng.

Gợi ý giải thích: Item-CF có thể nêu phim đã đánh giá đóng góp lớn nhất và có similarity dương. MF chỉ mô tả là xếp hạng theo mô hình, không tạo giải thích quan hệ nhân quả không được tính toán.

## 4. Công nghệ và kiểm tra môi trường

| Thành phần | Lựa chọn đề xuất |
|---|---|
| Ngôn ngữ | Python 3.11, xác nhận tương thích trong Phase 0 |
| Xử lý dữ liệu | pandas, NumPy |
| Ma trận thưa và tính similarity | SciPy, scikit-learn hoặc phép toán NumPy/SciPy rõ ràng |
| MF | TensorFlow, TensorFlow Recommenders, Keras tương thích |
| Giao diện | Streamlit |
| Biểu đồ | Plotly hoặc Matplotlib |
| Cấu hình | JSON |
| Kiểm thử | pytest |
| Lưu kết quả | CSV, JSON; NPZ cho ma trận/embedding |

Không chốt phiên bản package bằng suy đoán. Phase 0 tạo virtual environment sạch, kiểm tra import, train một batch, lưu/nạp và dự đoán lại. Sau khi chạy thành công mới pin phiên bản vào requirements/lock file. Ghi nhận OS, CPU, RAM, Python, TensorFlow, Keras và TFRS.

TFRS có task ranking và ví dụ đánh giá RMSE. Dự án dùng task này với **dot product + biases** để thực hiện MF; không sao chép mạng MLP của tutorial rồi gọi đó là MF thuần túy.

## 5. Dữ liệu và hợp đồng dữ liệu

MovieLens 100K có 100.000 rating, 943 người dùng, 1.682 phim, rating nguyên từ 1 đến 5. Đây là bộ dữ liệu lịch sử; không đại diện trực tiếp cho thị hiếu phim hiện nay.

### 5.1. Nguồn vào

- `u.data`: user_id, item_id, rating, timestamp.
- `u.item`: ID phim, tiêu đề, thông tin ngày phát hành và cờ thể loại.
- `u.genre`: danh mục thể loại.
- `u.user`: không cần cho mô hình lõi; không dùng nhân khẩu học khi không có mục đích thực nghiệm rõ ràng.

Giữ dữ liệu raw nguyên trạng. Ghi nguồn tải, ngày tải, checksum và điều khoản sử dụng từ README dataset. Parser phải chỉ định separator/encoding theo dữ liệu thực tế; kiểm tra ký tự trong tên phim.

### 5.2. Schema chuẩn hóa

| Bảng | Cột chính |
|---|---|
| ratings | user_id, movie_id, rating, timestamp |
| movies | movie_id, title, release_year (nullable), genres |
| split_manifest | interaction_id, split, timestamp |
| mappings | original_id, internal_index, entity_type |

Không dùng tên phim làm khóa. ID gốc và index nội bộ phải được lưu riêng, đảm bảo round-trip đúng.

### 5.3. Kiểm tra chất lượng

- Giá trị thiếu, rating ngoài [1,5], ID không có metadata.
- Timestamp không parse được; record trùng hoàn toàn; cặp user–movie lặp.
- Nếu có nhiều rating cho cùng cặp: báo cáo và chốt chính sách trước khi split, tránh một cặp xuất hiện ở nhiều tập; không âm thầm gộp theo tương lai.
- Phân bố rating, số rating/user và/movie, độ thưa ma trận.
- Phim ít tương tác, người dùng ít tương tác và biến động theo thời gian.

## 6. Protocol chia dữ liệu và chống leakage

### 6.1. Kiểm tra cohort trước khi khóa protocol

**Quyết định v2:** không mặc định một split sẽ phù hợp. Phase 1 chạy audit cấu trúc dữ liệu trước khi huấn luyện; quy tắc dưới đây được khai báo trước, không chọn protocol theo điểm model.

**Phương án A — global temporal 70/15/15:** sắp xếp timestamp, chọn hai cutoff gần phân vị 70% và 85%; record cùng timestamp luôn cùng tập. Lưu tỷ lệ thực tế, cutoff và interaction IDs. Đánh giá khả năng dự đoán sau một mốc thời gian chung.

**Cổng quyết định trên validation:** fit chỉ là train. U_val là toàn bộ user có ít nhất một tương tác validation, không lọc theo rating. Tính (a) tỷ lệ user U_val có lịch sử train; (b) tỷ lệ interaction validation có cả user và movie trong train. Giữ phương án A nếu có ít nhất 100 user warm và cả hai tỷ lệ >= 70%. Các ngưỡng này là quy ước quản lý rủi ro của nhóm, không phải chuẩn học thuật hay bảo đảm thống kê. Chỉ dùng IDs/timestamps để chọn protocol; không dùng test labels hoặc metric của bất kỳ model nào.

**Phương án B — per-user temporal holdout:** nếu A không đạt, với mỗi user sắp xếp theo (timestamp, movie_id, interaction_id), lấy 5 record cuối làm test, 5 record ngay trước làm validation, phần còn lại train; yêu cầu ít nhất 10 record train. Đây là benchmark cá nhân hóa từ lịch sử user, không mô phỏng một thời điểm toàn cục. Tương tác người khác trong train có thể muộn hơn tương tác held-out của user đang xét; phải nêu rõ giới hạn này. Nếu timestamp bằng nhau ở biên, dùng tie-break xác định nêu trên và công bố số user bị ảnh hưởng; không gọi các record đồng timestamp là bằng chứng thứ tự sở thích thật.

Nếu dữ liệu khác kỳ vọng, user không đủ 20 record được đưa vào thống kê loại trừ, không tự tạo thêm rating. Nếu B cũng không có đủ 100 warm validation users, dừng để kiểm tra parser/cohort, không tiếp tục thử hàng loạt split để tìm điểm đẹp.

Sau khi chọn protocol bằng validation structural audit, lưu split_decision.json (số lượng, tỷ lệ, lý do và protocol) và split_manifest.csv. Không đổi protocol sau khi xem test. Báo cáo test cohort khi đánh giá cuối; nếu test cohort nhỏ, công bố hạn chế thay vì chuyển split dựa trên test. Kiểm tra overlap/schema có thể đọc ID của test; không dùng nhãn test để quyết định thiết kế.

Ngưỡng relevant = rating >= 4. Số user có positive held-out được báo cáo trong evaluator nhưng không dùng để lựa chọn giữa A/B. MovieLens có rating theo phiên, nên holdout per-user là thứ tự ghi rating chứ không chắc là thứ tự xem phim.

### 6.2. Quy trình huấn luyện/đánh giá

- Tuning: fit trên train, chọn cấu hình bằng validation.
- Mặc định ưu tiên Recall@10 cho bài toán gợi ý; nếu bằng nhau ưu tiên Precision@10, rồi chi phí thấp hơn. Nguyên tắc này cố định trước khi xem test.
- MF early stopping theo validation RMSE trên warm cohort (user và phim có trong train); chọn giữa các cấu hình đã early-stop bằng Recall@10. Báo cáo rõ hai vai trò khác nhau của validation.
- Khóa cấu hình, fit lại train + validation. MF dùng số epoch tốt nhất đã chọn, không early-stop theo test.
- Đánh giá test một lượt theo protocol đã khóa; lưu kết quả của cả ba mô hình, không chỉ mô hình tốt nhất.
- Artifact demo dùng bản fit trên train + validation, không fit thêm test trong bản nộp mặc định.
- Nếu phát hiện bug sau khi xem test, ghi rõ lần sửa và lần chạy lại; không coi test là tập tuning.

### 6.3. Những gì chỉ được tính từ tập fit hiện tại

- Popularity, số rating, trung bình rating, user/item bias.
- Similarity và thông tin đồng đánh giá.
- Embedding, mapping ID được model biết, tham số regularization.
- Toàn bộ thống kê fallback.

Metadata dùng để hiển thị không được chứa thống kê rating từ toàn dataset. Catalog đánh giá mặc định chỉ gồm phim có tương tác trong tập fit để giữ cùng điều kiện warm-start.

### 6.4. Cold-start và tập đánh giá chung

- Warm-start rating cohort: các tương tác held-out mà cả user và movie đã xuất hiện trong tập fit.
- Ranking cohort: user warm-start có ít nhất một phim relevant held-out thuộc catalog ứng viên.
- Tất cả mô hình dùng chính xác cùng cohort cho bảng so sánh chính.
- Báo cáo số user/interaction bị loại và lý do. Không bỏ cold-start mà không thống kê.
- Bảng phụ: RMSE toàn bộ held-out với fallback thống nhất; tỷ lệ unknown-user, unknown-item, both-unknown.
- Người dùng không có positive held-out: không tính Recall; báo cáo số lượng và tỷ lệ. Không đặt Recall = 1 hoặc bỏ âm thầm.

## 7. Thiết kế ba phương pháp

### 7.1. Popularity baseline

- Positive: rating >= 4.
- Score xếp hạng = số positive của phim trong tập fit.
- Tie-break: tổng số rating giảm dần, sau đó movie_id tăng dần.
- Loại các phim người dùng đã đánh giá; kết quả không cá nhân hóa ngoài bước loại phim và bộ lọc.
- Đánh giá Precision@K và Recall@K.
- **RMSE của popularity count ghi N/A**, vì số lượt thích không phải dự đoán sao.
- Baseline phụ bắt buộc **Bias-only**: global mean + user bias + item bias, dùng regularization; đánh giá cả RMSE và Top-K để đo đóng góp thêm của CF/MF. User/item không biết có bias = 0. ItemMean giữ ở mức tùy chọn. Không gắn RMSE của baseline phụ cho popularity count.

### 7.2. Item-based Collaborative Filtering

- Xây ma trận user–movie thưa từ rating quan sát.
- Ước lượng baseline `b_ui = global_mean + user_bias + item_bias` bằng regularization trên tập fit.
- Tính cosine similarity trên residual quan sát `r_ui - b_ui`; phần chưa quan sát không phải rating 0.
- Tính số user đồng đánh giá từng cặp phim; áp dụng min-common và shrinkage để hạn chế similarity thiếu tin cậy.
- Chỉ giữ similarity dương và tối đa k láng giềng/phim.
- Dự đoán: baseline + trung bình có trọng số residual của những phim user đã đánh giá và nằm trong láng giềng.
- Mẫu số là tổng trị tuyệt đối similarity; nếu không có hỗ trợ hoặc mẫu số bằng 0, dùng baseline fallback.
- Người mới: ước lượng user bias từ các rating phiên, dùng item bias/similarity đã học; không thêm ID mới vào model MF.
- Grid ban đầu: k thuộc {40,100,200}, shrinkage thuộc {10,50}, min-common = 3 (6 cấu hình). Nếu tỷ lệ fallback validation > 50%, thử thêm giữ toàn bộ similarity dương cho hai giá trị shrinkage; giới hạn tối đa 8 cấu hình. Đánh giá cùng cohort.
- Kiểm tra số user hỗ trợ và tỷ lệ fallback; không coi kết quả toàn fallback là CF hoạt động tốt.

### 7.3. Matrix Factorization

Công thức dự đoán:

`r_hat(u,i) = global_mean + user_bias[u] + item_bias[i] + dot(user_embedding[u], item_embedding[i])`

- Dùng TensorFlow/TFRS Ranking task với MSE và metric RMSE.
- Embedding user/movie và biases được học từ rating quan sát; không huấn luyện MSE trên toàn ma trận với missing = 0.
- L2 regularization; batch và seed cố định; early stopping theo validation RMSE.
- Pilot MF: dim=32, learning rate=0.001, batch_size=1024, max_epochs=50, patience=5. Kiểm tra learning curve trước khi tuning. Dùng mean squared error của batch + lambda nhân trung bình bình phương toàn bộ tham số embedding/bias (không regularize global mean); chuẩn hóa và định nghĩa loss phải ghi trong config. Grid 6 cấu hình: dim thuộc {16,32}, lambda thuộc {1e-4,1e-3,1e-2}. Các giá trị này chỉ là khởi điểm. Cho phép tối đa 2 cấu hình bổ sung dựa trên validation curve (đổi LR hoặc tăng epoch lên 100); ghi lý do trước khi mở test. Không cộng regularization hai lần qua TFRS task và Keras.
- Khóa cách tổng hợp loss và regularization, ghi rõ optimizer và learning rate thực tế.
- User/item chưa biết: dùng fallback baseline phù hợp trong bảng cold-start; không dùng embedding OOV ngẫu nhiên làm dự đoán đáng tin cậy.
- Chấm điểm catalog theo batch bằng dot product trên CPU; chưa cần ANN hay retrieval tower riêng.

### 7.4. Quy ước score

- RMSE rating tính với prediction clip về [1,5]; lưu thêm RMSE trước clip để minh bạch tác động.
- Xếp hạng Item-CF/MF bằng score chưa clip để tránh tạo nhiều tie ở 1 hoặc 5.
- UI hiển thị score xếp hạng có nhãn; nếu hiển thị sao dự đoán thì dùng bản clip. Không gọi score là phần trăm phù hợp.
- Tie-break Item-CF, Bias-only và MF: movie_id tăng dần. Popularity có quy tắc riêng đã ghi: positive_count, rating_count giảm dần rồi movie_id tăng dần.

## 8. Đánh giá và kiểm chứng công bằng

### 8.1. RMSE

`RMSE = sqrt(mean((rating_true - rating_pred)^2))`

Tính trên rating held-out quan sát, gồm cả rating thấp. Báo cáo số record, warm-start và bảng phụ có fallback. RMSE càng nhỏ càng tốt.

### 8.2. Precision@K và Recall@K

Với mỗi user u:

- `C_u`: tất cả phim trong catalog fit, trừ phim user đã đánh giá trong tập fit.
- `G_u`: phim trong held-out có rating >= 4 và thuộc `C_u`.
- `L_u`: Top K phim theo score trong `C_u`.
- `Precision@K(u) = |L_u ∩ G_u| / K`.
- `Recall@K(u) = |L_u ∩ G_u| / |G_u|`.

Lấy trung bình theo user (macro), K = 5, 10, 20. Để so sánh cùng cohort ở mọi K, bảng chính chỉ dùng user có `|C_u| >= 20` và `|G_u| > 0`; báo cáo số user không đạt điều kiện. App vẫn trả ít hơn K nếu catalog lọc quá nhỏ và thông báo số thực tế.

Không lấy mỗi phim positive rồi trộn một vài negative ngẫu nhiên cho bảng chính. Với 100K, chấm toàn catalog giúp tránh phụ thuộc mẫu negative. Các phim chưa có positive held-out được xem là không relevant **trong phép đo offline**, không khẳng định người dùng thật sự không thích chúng.

Trong validation, không nhìn test để loại phim hoặc tạo positive. Khi test sau refit, phim đã thấy là phim đã đánh giá trong train + validation.

### 8.3. Chẩn đoán xếp hạng trước khi mở test

- Giữ bảng chính dùng toàn catalog fit, không tự loại phim ít rating để làm điểm cao hơn.
- Báo cáo số rating trung vị của phim trong Top-20, tỷ lệ gợi ý phim có < 5 rating fit, số láng giềng hỗ trợ và tỷ lệ fallback của Item-CF.
- So sánh Bias-only với CF/MF. Rating prediction và ranking có thể xung đột; popularity thắng không tự động đồng nghĩa code lỗi.
- Nếu cần, chạy ablation catalog min-support=5 như bảng phụ cố định trước test: dùng cùng catalog cho mọi phương pháp, báo tỷ lệ positive/cohort bị mất, không so trực tiếp số này với bảng chính như cùng bài toán. Không tune min-support dựa trên metric rồi che giấu việc thay ground truth.
- Biến thể CF top-N (tổng similarity với phim đã thích) là mở rộng tùy chọn, có tên riêng, không thay score âm thầm trong mô hình CF rating.

### 8.4. Bảng kết quả cần sinh

| Model | RMSE warm | P@5 | R@5 | P@10 | R@10 | P@20 | R@20 | Fit time | Predict p50/p95 | Fallback rate |
|---|---|---|---|---|---|---|---|---|---|---|
| Popularity | N/A | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | N/A |
| Bias-only (baseline phụ) | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| Item-CF | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| MF | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |

- Ghi phần cứng, số thread, kích thước catalog, K và việc đã warm-up khi đo latency.
- Tách thời gian load model khỏi latency recommend sau load.
- MF cấu hình cuối thử tối thiểu 3 seed nếu thời gian cho phép; báo mean/std, không chỉ chọn seed đẹp nhất. Nếu chỉ một seed, ghi hạn chế.
- Lưu metrics per-user phục vụ kiểm tra; thử bootstrap theo user nếu cần phân tích chênh lệch nhỏ.
- Phân tích người ít/nhiều rating, phim phổ biến/ít phổ biến và các ví dụ gợi ý tốt/xấu.
- Không hứa MF chắc chắn vượt Item-CF hoặc popularity. Báo cáo trung thực kết quả và trade-off.

## 9. Kiến trúc và tổ chức mã nguồn

Nguyên tắc: notebook phục vụ diễn giải/thực nghiệm; logic tái sử dụng nằm trong `src/`. App chỉ nạp artifact và suy luận, không train khi người dùng bấm nút.

| Đường dẫn dự kiến | Trách nhiệm |
|---|---|
| `README.md` | Cài đặt, chạy, kết quả và giới hạn |
| `requirements.txt` | Phiên bản môi trường đã kiểm chứng |
| `configs/default.json` | Split, seed, hyperparameters, K, threshold |
| `data/raw/` | MovieLens gốc; giữ README nguồn |
| `data/processed/` | Bảng sạch, split, mappings |
| `src/data.py` | Đọc, kiểm tra schema, chuẩn hóa |
| `src/split.py` | Cutoff theo thời gian và manifest |
| `src/models/popularity.py`, `src/models/bias.py` | Popularity và Bias-only |
| `src/models/item_cf.py` | Similarity, prediction, new-user inference |
| `src/models/mf.py` | MF TensorFlow/TFRS |
| `src/evaluation.py` | Candidate masks, RMSE, P@K, R@K |
| `src/recommender.py` | Giao diện suy luận thống nhất và fallback |
| `src/artifacts.py` | Lưu/nạp, version và checksum |
| `scripts/prepare_data.py` | Chuẩn bị dữ liệu |
| `scripts/train.py` | Huấn luyện/tuning/refit với cấu hình |
| `scripts/evaluate.py` | Đánh giá artifact trên split chỉ định |
| `notebooks/` | EDA, minh họa thuật toán, so sánh và phân tích lỗi |
| `app/app.py` | Điểm chạy Streamlit |
| `app/pages/` | Các trang chức năng |
| `models/` | Artifact theo run_id |
| `results/metrics/` | CSV/JSON tổng hợp và per-user |
| `results/figures/` | Biểu đồ từ kết quả thật |
| `tests/` | Kiểm tra split, metric, model và artifact |
| `docs/` | Thiết kế, kế hoạch demo và nội dung báo cáo |

Notebook chỉ tổng hợp kết quả từ src/scripts, không sao chép logic: `01_Data_Audit`, `02_Models`, `03_Comparison_Analysis`. Không bắt buộc mỗi thuật toán một notebook.

### 9.1. Hợp đồng suy luận

- `predict_rating(user_id, movie_id)`: prediction và metadata fallback, chỉ với model hỗ trợ rating.
- `recommend(user_id, k, filters=None)`: danh sách movie_id, rank_score, method, fallback flag, reason nếu có căn cứ.
- `recommend_from_ratings(ratings, k, filters=None)`: Item-CF/new-user hoặc popularity fallback.
- `save(path)` / `load(path)`: lưu/nạp cùng metadata và mappings.
- ID không hợp lệ, phim không tồn tại, K không hợp lệ: thông báo rõ, không trả kết quả ngầm sai.

### 9.2. Artifact bundle

Lưu model/weights, mappings, catalog, seen-items của tập fit, fallback statistics, config, cutoff, checksum dữ liệu, run_id, seed, package versions và metrics liên quan.

Chốt train MF bằng TensorFlow/TFRS và xuất embedding/bias sang NPZ. App suy luận bằng NumPy, không import TensorFlow/TFRS. Kiểm tra prediction TensorFlow và NumPy sau nạp khớp atol=1e-5, rtol=1e-5. Artifact chứa schema_version, mappings và fit history cần để lọc seen-items. requirements-app và requirements-train tách riêng; lock chỉ được gọi là verified sau khi smoke test qua.

## 10. Các giai đoạn triển khai

| Phase | Công việc | Đầu ra | Điều kiện qua giai đoạn |
|---|---|---|---|
| 0 — Môi trường | Xác minh phụ thuộc, CPU, train một batch và save/load | Môi trường pin phiên bản, smoke test | Import/train/load/infer thành công |
| 1 — Dữ liệu | Tải, kiểm tra, EDA và split | Dataset sạch, manifest, biểu đồ EDA | Không overlap, cutoff đúng, có thống kê cohort |
| 2 — Baseline + app sớm | Toy metrics; popularity, Bias-only; Streamlit nạp artifact thật | Baseline validation và demo đầu tiên | Metric đúng, app không train khi bấm nút |
| 3 — Item-CF | Similarity, fallback, grid nhỏ, new-user | Model CF và báo cáo validation | Không gợi ý phim đã thấy; fallback hữu hạn |
| 4 — MF | TFRS MF, regularization, early stopping, tuning | Weights, lịch sử train, validation metrics | Không NaN; save/load khớp |
| 5 — So sánh cuối | Khóa config, refit, đánh giá test | Bảng/biểu đồ kết quả, artifact demo | Cùng protocol/cohort, ghi đầy đủ provenance |
| 6 — Hoàn thiện app | Tích hợp CF/MF vào khung có từ Phase 2 | Website Streamlit local | Hoàn thành hai luồng người cũ/người mới |
| 7 — Kiểm thử và bàn giao | Chạy trên môi trường sạch, README, báo cáo, demo | Repo hoàn chỉnh và bộ tài liệu | Người khác chạy lại theo hướng dẫn được |

Phụ thuộc chính: Phase 0 → 1 → 2; Phase 3 và 4 có thể do các thành viên khác nhau làm sau khi chốt hợp đồng dữ liệu; Phase 5 cần cả hai; UI có thể dựng sớm nhưng chỉ tích hợp artifact đã kiểm chứng.

## 11. Tiến độ và phân công mẫu

| Tuần | Mục tiêu | Mốc kiểm tra |
|---|---|---|
| 1 | Môi trường, audit split, metric, Popularity/Bias-only và app tối giản | Demo Popularity từ dữ liệu thật |
| 2 | Item-CF và MF pilot, tích hợp CF sớm | Chung evaluator, app có CF |
| 3 | Khóa cấu hình, refit/test, tích hợp app | Demo đầy đủ trên CPU |
| 4 | Kiểm thử, phân tích, báo cáo và diễn tập | Bản nộp tái lập và demo dự phòng |

| Vai trò | Trách nhiệm chính | Người review chéo |
|---|---|---|
| A — Dữ liệu/evaluation | Parser, split, EDA, metric | B hoặc C |
| B — Baseline/CF | Popularity, Bias-only, Item-CF, cold-start | A |
| C — MF | TFRS, tuning, save/load | A hoặc B |
| D — Sản phẩm/tích hợp | Streamlit, artifacts, README, demo | B và C |

Điều chỉnh theo số người thực tế; mỗi thành viên cần hiểu protocol đánh giá. Không để chỉ một người nắm toàn bộ dữ liệu và kết quả.

## 12. Kiểm thử bắt buộc và tiêu chí nghiệm thu

### 12.1. Kiểm thử kỹ thuật

- Split không giao nhau; timestamp cùng mốc không bị cắt; tổng record được giải thích đầy đủ.
- Thay rating held-out không làm thay đổi model fit hoặc các thống kê fit.
- Candidate mask loại đúng seen-items, không loại dựa trên test trong validation.
- Metric toy case: top-5 có 2 hit và 4 positive thật → Precision@5 = 0,4; Recall@5 = 0,5.
- RMSE toy case tính tay; kiểm tra clipping nhất quán.
- Không positive, catalog nhỏ, toàn rating thấp, ID mới và phim mới không gây crash.
- Missing rating không bị diễn giải thành rating 0 khi tính loss.
- Item-CF không chia cho 0; kiểm tra similarity và fallback trên ma trận nhỏ biết đáp án.
- MF dự đoán trước/sau save-load khớp với `atol=1e-5` hoặc ngưỡng có giải thích theo dtype.
- Gợi ý không trùng movie_id, không chứa phim đã đánh giá, metadata khớp ID.
- App không tự train lại khi tương tác widget; trạng thái rating giữa các phiên không lẫn nhau.

### 12.2. Nghiệm thu sản phẩm

- Có đủ ba phương pháp và giải thích được cách hoạt động.
- Có bảng RMSE đúng phạm vi và Precision/Recall ở K = 5,10,20.
- Có protocol, config, seed, split checksum và cohort counts để AI/người khác kiểm tra.
- Website chạy CPU với người dùng có sẵn và người dùng mới.
- Kết quả trong app lấy từ artifact thực và khớp bảng báo cáo.
- Chạy lại được từ môi trường sạch theo README.
- Đo và báo cáo latency p50/p95 sau load, startup time và cấu hình CPU/RAM; không áp ngưỡng 2 giây tùy ý làm tiêu chí chất lượng.
- Không đặt điều kiện nghiệm thu là MF phải thắng mọi metric; nếu kém phải phân tích và kiểm tra lỗi trước khi kết luận.

## 13. Rủi ro và phương án xử lý

| Rủi ro | Ảnh hưởng | Hướng xử lý |
|---|---|---|
| TensorFlow/Keras/TFRS không tương thích | Không train hoặc export được | Làm smoke test ngay Phase 0, khóa phiên bản đã chạy |
| Train/test dùng cùng thống kê | Metrics lạc quan, không đáng tin | Fit-only statistics, manifest và leakage tests |
| Chia thời gian gây cold-start | Một số user/movie không có embedding | Cohort chung và bảng fallback riêng; báo coverage |
| Popularity count bị tính RMSE như rating | So sánh sai ý nghĩa | N/A cho count, Bias-only là baseline phụ |
| Phim chưa được đánh giá bị xem là không thích thật | Diễn giải sai metric offline | Nêu rõ giới hạn missing labels và dữ liệu quan sát |
| MF mất ổn định | NaN hoặc overfit | Theo dõi loss, giảm LR, regularization, kiểm tra ID/loss |
| Item-CF ít co-ratings | Gợi ý chủ yếu fallback | Báo tỷ lệ hỗ trợ, tuning shrinkage/min-common trên validation |
| UI đẹp nhưng không có ML thật | Không đáp ứng đề tài | Ưu tiên evaluator + baseline trước giao diện |
| Dataset cũ | Gợi ý không sát thị hiếu hiện nay | Trình bày là benchmark học thuật, không tuyên bố ứng dụng thị trường |
| Thiếu internet khi demo | Không tải được dữ liệu/API | Chuẩn bị artifact và dữ liệu hợp lệ trước, MVP không phụ thuộc poster API |
| Lệch mã train và app | Score không khớp kết quả | Chung module suy luận, test artifact và mappings |

## 14. Bộ bàn giao cuối cùng

1. Repository source với config và dependency versions.
2. Script tái tạo, checksum và hướng dẫn tải raw. Không đóng gói raw/processed dataset trong bản bàn giao mặc định; kiểm tra README/điều khoản nguồn trước khi phân phối bất kỳ dữ liệu hay artifact chứa lịch sử cá nhân hóa.
3. Ba implementation, artifact demo và metadata nguồn gốc.
4. Notebook EDA, thực nghiệm và phân tích.
5. CSV/JSON metrics, per-user results và biểu đồ.
6. Ứng dụng Streamlit chạy CPU.
7. README có lệnh cài đặt/chạy thực tế đã kiểm chứng.
8. Báo cáo: bài toán → dữ liệu → phương pháp → protocol → kết quả → phân tích → hạn chế.
9. Slide và kịch bản demo; ghi hình dự phòng là tùy chọn.

Kịch bản demo khoảng 5–7 phút: giới thiệu yêu cầu; chọn user và lịch sử; so sánh ba danh sách; chấm phim cho user mới; trình bày metrics, cold-start và giới hạn. Không chọn ví dụ đẹp rồi trình bày như hiệu quả trung bình toàn bộ hệ thống.

## 15. Checklist dành cho AI/người review kế hoạch

Hãy review kế hoạch trước khi triển khai, không giả định các model/metrics đã tồn tại. Phân loại phát hiện: Blocker / Major / Minor / Optional. Mỗi phát hiện cần chỉ ra mục liên quan, lý do và đề xuất sửa cụ thể.

- [ ] Có đáp ứng đủ tên đề tài, CPU, ba phương pháp và ba nhóm metric?
- [ ] Popularity, Item-CF và MF được phân biệt đúng; MF vẫn được giải thích là một dạng model-based CF?
- [ ] TFRS được dùng thực chất, dot product/bias đúng là MF?
- [ ] Cách chia thời gian và xử lý timestamp ties có khả thi?
- [ ] Validation/test, cohort, catalog, seen mask và denominator đã nhất quán?
- [ ] Có bất kỳ thống kê, ID mapping hay feature nào lấy trái phép từ held-out?
- [ ] Precision/Recall được tính trên toàn catalog; có công bố điều kiện user hợp lệ?
- [ ] RMSE của popularity count không bị đánh tráo với ItemMean?
- [ ] Rating thấp vẫn được dùng cho RMSE và không bị nhầm với missing?
- [ ] Refit/epoch selection/test reporting không tuning bằng test?
- [ ] New-user có đường suy luận thật; MF không giả vờ hỗ trợ ID chưa học?
- [ ] Model bundle đủ để suy luận và reproduce offline?
- [ ] Thử nghiệm, thời gian và RAM phù hợp CPU và 4 tuần giả định?
- [ ] Scope giao diện vừa đủ và không phụ thuộc API không cần thiết?
- [ ] Test thực sự bắt được lỗi ML quan trọng, không chỉ kiểm tra giao diện?
- [ ] Những điều chưa biết (deadline, thành viên, yêu cầu giảng viên, môi trường) được ghi là giả định?

Yêu cầu đầu ra review: (1) kết luận mức độ sẵn sàng; (2) danh sách lỗi theo ưu tiên; (3) sửa đổi đề xuất; (4) câu hỏi thật sự cần người dùng trả lời; (5) phạm vi có thể cắt nếu thiếu thời gian. Không bịa số thực nghiệm hoặc mặc định thuật toán phức tạp luôn tốt hơn.

## 16. Nguồn tham khảo chính thức

Đã đối chiếu thông tin nguồn ngày 17/11/2026. Các lựa chọn split, relevance threshold và timeline trong tài liệu là quyết định thiết kế của dự án, không phải quy định bắt buộc từ nguồn.

- GroupLens MovieLens: https://grouplens.org/datasets/movielens/
- MovieLens 100K: https://grouplens.org/datasets/movielens/100k/
- File dữ liệu và README gốc: https://files.grouplens.org/datasets/movielens/ml-100k/
- Harper & Konstan, The MovieLens Datasets: History and Context: https://files.grouplens.org/papers/harper-tiis2015.pdf
- TensorFlow Datasets — MovieLens: https://www.tensorflow.org/datasets/catalog/movielens
- TensorFlow Recommenders: https://www.tensorflow.org/recommenders
- TFRS ranking và RMSE: https://www.tensorflow.org/recommenders/examples/basic_ranking
- TFRS retrieval, để hiểu phân biệt retrieval/ranking: https://www.tensorflow.org/recommenders/examples/basic_retrieval


## 17. Chốt phạm vi và công việc bắt đầu ngay

### 17.1. Bắt buộc, tùy chọn và giới hạn

- Bắt buộc: audit split trước model, evaluator đúng, Popularity/Item-CF/MF, Bias-only, một seed cố định 42, bảng kết quả thật và Streamlit cho user có sẵn.
- MVP người mới: chấm phim và nhận CF/popularity; chưa có đánh giá cold-start định lượng thì ghi rõ là demo chưa đo. MF không hỗ trợ ID mới trong MVP.
- Tùy chọn: 3 seeds, bootstrap, min-support ablation, user mới ẩn lịch sử chỉ lộ 5/10 rating, poster, SQLite, online deployment. Không trì hoãn MVP vì các mục này.
- Tối thiểu tái lập: config, seed, package versions, checksum dữ liệu nguồn và split manifest. Không xây framework tracking nhiều tầng.
- Deadline, số thành viên và rubric chi tiết chưa được cung cấp. Không dừng chuẩn bị vì các thông tin này; điều chỉnh phân công/lịch khi có thông tin.

### 17.2. Backlog ưu tiên

| ID | Công việc | Phụ thuộc | Định nghĩa hoàn thành |
|---|---|---|---|
| P0-01 | Tìm interpreter Python hoạt động và tạo venv | Không | python --version, pip, import core chạy được |
| P0-02 | Train MF toy bằng TFRS, xuất NPZ, đối chiếu NumPy | P0-01 | Sai số trong tolerance; ghi phiên bản; app không import TF |
| P1-01 | Tải MovieLens và đọc README nguồn | P0-01 | File đủ, checksum và parser đúng schema |
| P1-02 | Audit A/B và khóa split | P1-01 | split_decision.json và manifest, cohort report |
| P2-01 | Toy tests evaluator và seen masks | P1-02 | Kiểm tra tay khớp; test leakage qua |
| P2-02 | Popularity/Bias-only + artifact | P2-01 | Metrics validation thật |
| P2-03 | Streamlit tối giản nạp Popularity | P2-02 | Người dùng chọn ID và nhận Top-K thật |
| P3-01 | CF, hỗ trợ user mới, tuning có giới hạn | P2-02 | Validation + fallback diagnostics |
| P4-01 | MF trên MovieLens, tuning có giới hạn | P0-02,P2-02 | Learning curve, metrics và NPZ inference |
| P5-01 | Khóa hyperparameters, refit, mở test | P3-01,P4-01 | Bảng chung cohort, thống kê loại trừ |
| P6-01 | Tích hợp app và tài liệu | P5-01 | Demo, kết quả, hướng dẫn môi trường sạch |

### 17.3. Trạng thái chuẩn bị ngày 18/11/2026

- Đã đọc và xử lý các góp ý từ tài liệu Word 3 trang; giữ riêng các đề xuất chưa bắt buộc.
- Đã chuẩn bị kế hoạch v2, default config, checklist, thư mục dự án và script kiểm tra môi trường.
- Chưa tải dataset, chưa train, chưa đo cohort hoặc chạy app.
- Kiểm tra hiện tại: node và git có mặt; Python trong PATH trỏ tới WindowsApps alias và lần chạy trước thất bại; py launcher không tìm thấy; biến runtime Python không được cung cấp. Vì vậy Phase 0 chưa đạt, không có requirements lock được xác minh.
- Bước tiếp theo: có Python 3.11 hoạt động, chạy scripts/check_environment.py, sau đó xác minh bộ phụ thuộc và smoke test TFRS. Không ghi kết quả PASS khi chưa chạy.

### 17.4. Các thay đổi theo review

Global split cố định → audit/gate trước model; thêm Bias-only; giữ ranking chính toàn catalog và chẩn đoán support; bổ sung k lớn; early stopping warm cohort; quy định loss MF; NPZ inference không TF; Streamlit từ tuần 1; gộp notebook/trang; công bố new-user chưa đo; bỏ SLA tùy ý; không phân phối dataset mặc định; làm rõ tie-break và giới hạn per-user split.
