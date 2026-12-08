import json
import importlib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.demo_resources import load_demo, resource_files
from src import catalog_ui
from src import sync_ui


st.set_page_config(page_title="CineMatch · Gợi ý phim", page_icon="🎬", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&display=swap');
html, body, .stApp, button, input, select, textarea {font-family:'Space Grotesk',sans-serif !important;}
.stApp {background: radial-gradient(circle at 15% 0%, #dbeafe 0, transparent 40%), radial-gradient(circle at 90% 10%, #e0e7ff 0, transparent 35%), #E2E8F0; color:#1E293B;}
[data-testid="stHeader"] {background:rgba(255,255,255,.75);backdrop-filter:blur(12px);}
h1,h2,h3 {letter-spacing:-0.025em;color:#1E293B;font-weight:700;}
[data-testid="stMetric"] {background:#fff;padding:18px;border-radius:24px;border:1px solid #CBD5E1;box-shadow:0 20px 25px -5px rgba(0,0,0,.05);}
[data-testid="stSidebar"] {background:rgba(255,255,255,.8);backdrop-filter:blur(12px);border-right:1px solid #CBD5E1;}
[data-testid="stMainBlockContainer"] {max-width:1200px;}
[data-testid="stVerticalBlockBorderWrapper"] {background:#fff;border:1px solid #CBD5E1;border-radius:24px;box-shadow:0 20px 25px -5px rgba(0,0,0,.05);transition:transform .25s,border-color .25s;}
[data-testid="stVerticalBlockBorderWrapper"]:hover {border-color:rgba(59,130,246,.4);}
[data-testid="stImage"] img {aspect-ratio:2/3;object-fit:cover;border-radius:16px;}
[data-testid="stColumn"] {min-width:0 !important;}
[data-testid="stText"] {white-space:pre-wrap;overflow-wrap:anywhere;color:#475569;font-size:14px;}
.stButton>button, .stDownloadButton>button, .stLinkButton>a {border-radius:12px;font-weight:700;border:1px solid #CBD5E1;transition:all .2s;}
.stButton>button:hover, .stDownloadButton>button:hover {transform:translateY(-2px);border-color:#3B82F6;color:#3B82F6;}
.stButton>button[kind="primary"] {background:#3B82F6;color:#fff;box-shadow:0 10px 15px -3px rgba(59,130,246,.25);}
[data-baseweb="select"]>div, [data-baseweb="input"]>div {border-radius:12px;}
[data-testid="stExpander"] {border-radius:16px;background:#fff;border:1px solid #CBD5E1;}
.hero {text-align:center;padding:36px 20px 28px;margin-bottom:12px;}
.hero .badge {display:inline-flex;align-items:center;gap:8px;padding:4px 14px;border-radius:999px;background:#fff;border:1px solid #3B82F6;color:#1D4ED8;font-size:12px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;box-shadow:0 6px 16px -6px rgba(15,23,42,.25);}
.hero .badge i {width:8px;height:8px;border-radius:50%;background:#3B82F6;display:inline-block;animation:pulse 1.6s infinite;}
.hero h1 {font-size:clamp(34px,5vw,56px);font-weight:900;line-height:1.1;margin:16px 0 10px;}
.hero h1 span {background:linear-gradient(90deg,#1D4ED8,#3B82F6);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;}
.hero p {margin:0 auto;max-width:640px;color:#475569;font-size:18px;}
@keyframes pulse {50% {opacity:.35;}}
</style>""", unsafe_allow_html=True)
st.markdown('<div class="hero"><div class="badge"><i></i>MovieLens 100K · Popularity · CF · MF</div><h1>Chọn một bộ phim cho <span>tối nay</span></h1><p>Khám phá theo lịch sử đánh giá của bạn và xem từng phương pháp gợi ý khác nhau thế nào.</p></div>', unsafe_allow_html=True)
page = st.sidebar.radio("Điều hướng", ["Kho phim", "Đồng bộ phim VSMOV", "Gợi ý phim", "So sánh mô hình", "Giới thiệu"])
if page == "Đồng bộ phim VSMOV":
    sync_ui.render_sync()
    st.stop()
if page == "Kho phim":
    importlib.reload(catalog_ui).render_catalog()
    st.stop()
@st.cache_resource
def load_resources(signatures):
    return load_demo(ROOT)


try:
    signatures = tuple((str(p), p.stat().st_mtime_ns if p.exists() else None) for p in resource_files(ROOT))
    model, cf_model, mf_model, train, movies, metadata, report, final_mode = load_resources(signatures)
except (OSError, ValueError, KeyError) as error:
    st.error("Chưa nạp được dữ liệu hoặc mô hình. Xem hướng dẫn docs/QUICKSTART.md.")
    with st.expander("Chi tiết để kiểm tra"):
        st.text(str(error))
    st.stop()
fit_label = "train + validation" if final_mode else "train"
importlib.reload(catalog_ui)
catalog_entries = {record["movielens_id"]: record for record in catalog_ui.get_catalog() if record["movielens_id"] is not None}
movies = movies.copy()
for movie_id, record in catalog_entries.items():
    movies.loc[movies.movie_id == movie_id, "title"] = record["movie"]["name"]
st.sidebar.caption("Mô hình học từ train + validation. Bảng so sánh là kết quả test với cấu hình đã khóa." if final_mode else "Mô hình học từ train. Bảng so sánh là validation.")
if page == "Gợi ý phim":
    st.subheader("Hôm nay bạn muốn xem gì?")
    mode = st.radio("Hồ sơ", ["Người dùng có sẵn", "Người dùng mới"], horizontal=True)
    is_new = mode == "Người dùng mới"
    if is_new:
        if cf_model is None:
            st.warning("Chạy scripts/train_cf.py để bật gợi ý cho người dùng mới.")
            st.stop()
        if "session_ratings" not in st.session_state:
            st.session_state.session_ratings = {}
        catalog = movies[movies.movie_id.isin(model.movies)].set_index("movie_id")
        with st.form("rate_movie"):
            chosen = st.selectbox("Tìm phim để chấm điểm", catalog.index.tolist(), format_func=lambda m: f"{catalog.loc[m, 'title']} · ID {m}")
            rating = st.slider("Điểm của bạn", 1, 5, 4)
            if st.form_submit_button("Lưu / cập nhật đánh giá"):
                st.session_state.session_ratings[int(chosen)] = rating
        if st.button("Xóa toàn bộ đánh giá phiên"):
            st.session_state.session_ratings = {}
        profile = dict(st.session_state.session_ratings)
        st.caption("Đánh giá chỉ lưu trong phiên hiện tại. Chấm ít nhất 5 phim để cung cấp thêm thông tin. Chưa có rating sẽ dùng Popularity.")
        if 0 < len(profile) < 5:
            st.info("Bạn mới chấm dưới 5 phim; gợi ý có thể còn ít thông tin.")
    a, b, c = st.columns([2, 2, 1])
    user = None if is_new else a.selectbox("Người dùng", [int(u) for u in model.users])
    method = "Item-CF" if is_new else b.selectbox("Phương pháp", ["Popularity", "Bias-only"] + (["Item-CF"] if cf_model is not None else []) + (["MF"] if mf_model is not None else []))
    k = c.selectbox("Số phim gợi ý", [5, 10, 20], index=1)
    genres = sorted({g for value in movies.genres.dropna() for g in value.split("|")})
    genre = st.selectbox("Thể loại", ["Tất cả"] + genres)
    history = pd.DataFrame(list(profile.items()), columns=["movie_id", "rating"]) if is_new else train[train.user_id == user]
    allowed = None if genre == "Tất cả" else set(movies.loc[movies.genres.fillna("").map(lambda x: genre in x.split("|")), "movie_id"])
    if is_new:
        ids, scores, source = cf_model.recommend_profile(profile, k, allowed)
        st.info(source)
        if source.startswith("Popularity"):
            method = "Popularity"
    elif method == "Item-CF":
        ids, scores, source = cf_model.recommend_profile(cf_model.profile(user), k, allowed, user)
        st.caption(source)
    elif method == "MF":
        ids, scores = mf_model.recommend(user, set(history.movie_id), k, allowed=allowed)
    else:
        ids, scores = model.recommend(user, set(history.movie_id), k, method, allowed)
    stats = st.columns(3)
    stats[0].metric("Phim đã đánh giá trong phiên" if is_new else f"Phim đã đánh giá trong {fit_label}", len(history))
    stats[1].metric("Điểm đánh giá trung bình", f"{history.rating.mean():.2f} / 5" if len(history) else "Chưa có")
    stats[2].metric("Phim được gợi ý", len(ids))
    st.caption("Popularity dựa trên lượt chấm từ 4 sao. Bias-only dựa trên độ lệch điểm. Item-CF dùng phim tương đồng; thiếu láng giềng dùng baseline. MF học các vector đặc trưng từ rating. Tất cả loại phim đã chấm; score xếp hạng không phải xác suất và có thể ngoài [1,5].")
    if len(ids) < k:
        st.info(f"Chỉ còn {len(ids)} phim phù hợp với bộ lọc và lịch sử.")
    result = pd.DataFrame({"movie_id": ids, "score": scores}).merge(movies, on="movie_id", how="left", validate="one_to_one")
    if not len(result):
        st.info("Không còn phim phù hợp. Chọn thể loại khác hoặc chọn Tất cả.")
    else:
        export = result[["movie_id", "title", "genres", "score"]].copy()
        export.insert(0, "rank", range(1, len(export) + 1))
        export["method"] = method
        st.download_button("Tải danh sách gợi ý CSV", export.to_csv(index=False).encode("utf-8-sig"), "cinematch_recommendations.csv", "text/csv")
    grid = st.columns(3)
    for rank, row in enumerate(result.itertuples(), 1):
        with grid[(rank - 1) % 3]:
            with st.container(border=True):
                label = f"{int(row.score)} lượt đánh giá tích cực" if method == "Popularity" else f"Điểm xếp hạng: {row.score:.3f}"
                entry = catalog_entries.get(int(row.movie_id)) or catalog_ui.fallback_record(row)
                catalog_ui.render_card(entry, f"recommend_{row.movie_id}", rank=rank, score_label=label)
    with st.expander("Lịch sử đánh giá trong phiên" if is_new else f"Lịch sử đánh giá trong {fit_label}"):
        display = history.merge(movies[["movie_id", "title", "genres"]], on="movie_id")
        st.dataframe(display[["title", "genres", "rating"]].rename(columns={"title": "Phim", "genres": "Thể loại", "rating": "Điểm"}), hide_index=True)
elif page == "So sánh mô hình":
    st.subheader("Kết quả test cuối cùng" if final_mode else "Kết quả validation")
    st.info("Cùng tập người dùng hợp lệ và toàn bộ catalog của tập fit, loại phim đã thấy. RMSE Popularity không áp dụng. " + ("Cấu hình khóa trước khi đánh giá test; không tuning theo test." if final_mode else "Validation được dùng chọn cấu hình; chưa phải kết quả test độc lập."))
    metrics = pd.DataFrame(report["metrics"]).set_index("model")
    best_rmse = metrics.rmse_warm.dropna().idxmin()
    best_recall = metrics["recall@10"].idxmax()
    st.success(f"Trong lần đánh giá này: {best_rmse} có RMSE thấp nhất; {best_recall} có Recall@10 cao nhất.")
    st.caption("RMSE: sai số dự đoán sao, càng thấp càng tốt. Precision@K: tỷ lệ phim đúng trong K gợi ý. Recall@K: tỷ lệ phim thích được tìm lại, càng cao càng tốt.")
    st.dataframe(metrics[["rmse_warm", "precision@5", "recall@5", "precision@10", "recall@10", "precision@20", "recall@20"]])
    st.download_button("Tải bảng kết quả CSV", metrics.to_csv().encode("utf-8-sig"), f"cinematch_{report['evaluation_split']}_metrics.csv", "text/csv")
    st.bar_chart(metrics[["precision@10", "recall@10"]])
    st.caption(f"Số người dùng đánh giá ranking: {report['cohort']['ranking_users']}; tương tác rating warm: {report['cohort']['warm_rating_interactions']}.")
    with st.expander("Cohort và thông tin thực nghiệm"):
        st.json(report["cohort"])
        st.json(report["metadata"])
    curves_path = ROOT / "results/phase4/learning_curves.json"
    if mf_model is not None and curves_path.exists():
        with st.expander("Quá trình chọn cấu hình MF trên validation"):
            curves = json.loads(curves_path.read_text())
            trial = st.selectbox("Cấu hình MF", list(curves))
            curve = pd.DataFrame(curves[trial]).set_index("epoch")
            st.line_chart(curve[["train_rmse", "warm_validation_rmse_unclipped"]])
            st.caption("Train RMSE tổng hợp các batch trong epoch; validation tính bằng trọng số cuối epoch. Early stopping dùng validation RMSE chưa clip.")
else:
    st.subheader("Một bài toán, nhiều cách gợi ý")
    overview = st.columns(3)
    overview[0].metric("Người dùng trong mô hình", len(model.users))
    overview[1].metric("Phim trong catalog", len(model.movies))
    overview[2].metric("Đánh giá dùng huấn luyện", f"{len(train):,}")
    st.markdown("**Bắt đầu:** mở Gợi ý phim → chọn người dùng có sẵn để so sánh mô hình, hoặc Người dùng mới để chấm một vài phim và nhận gợi ý riêng.")
    st.dataframe(pd.DataFrame([
        {"Phương pháp": "Popularity", "Cách hoạt động": "Xếp theo số lượt đánh giá từ 4 sao", "Phù hợp": "Khởi đầu khi chưa có lịch sử"},
        {"Phương pháp": "Bias-only", "Cách hoạt động": "Điểm trung bình cộng độ lệch user/phim", "Phù hợp": "Mốc so sánh dự đoán rating"},
        {"Phương pháp": "Item-CF", "Cách hoạt động": "Dùng residual của các phim tương đồng đã chấm", "Phù hợp": "Lịch sử có sẵn hoặc rating của phiên mới"},
        {"Phương pháp": "MF", "Cách hoạt động": "Học vector user/phim bằng TensorFlow Recommenders", "Phù hợp": "User có trong tập huấn luyện"}
    ]), hide_index=True)
    st.write("Hệ thống gợi ý phim dùng MovieLens 100K: Popularity, Bias-only, Item-CF và Matrix Factorization. Mô hình xuất hiện trong menu khi đã có artifact hợp lệ. MF huấn luyện bằng TensorFlow Recommenders và suy luận bằng NumPy. Người mới dùng Item-CF/Popularity vì MF chưa có vector cho ID mới. Chế độ người mới là demo, chưa có benchmark cold-start riêng.")
    st.write("Dữ liệu thu thập năm 1997–1998. Score không phải xác suất yêu thích. Người dùng trong demo là ID ẩn danh của bộ dữ liệu, không phải tài khoản đăng nhập.")
    st.write("Nguồn: GroupLens, University of Minnesota. Harper & Konstan (2015), The MovieLens Datasets: History and Context. DOI: 10.1145/2827872.")
