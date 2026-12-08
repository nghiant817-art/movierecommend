import json
import re
import sqlite3

import streamlit as st
import streamlit.components.v1 as components

from src.catalog_store import ROOT, load, save


def field(label, value, hide_empty=False):
    if hide_empty and value in (None, ""):
        return
    st.text(f"{label}: {value if value not in (None, '') else 'Chưa có thông tin'}")


def fallback_record(row):
    return {
        "key": f"ml_{row.movie_id}", "movielens_id": int(row.movie_id), "episodes": [],
        "movie": {
            "name": str(row.title), "origin_name": re.sub(r"\s*\(\d{4}\)$", "", str(row.title)),
            "year": int(row.release_year) if str(row.release_year) not in ("nan", "None", "") else None,
            "category": [{"name": value} for value in str(row.genres).split("|")],
            "country": [], "actor": [], "director": [], "tmdb": {"vote_count": 0},
        },
    }


def render_details(record, prefix):
    movie = record["movie"]
    st.subheader(movie["name"])
    field("Tên gốc", movie.get("origin_name"))
    field("Trạng thái", {"completed": "Hoàn tất", "ongoing": "Đang phát hành"}.get(movie.get("status"), movie.get("status")))
    field("Thể loại", " · ".join(v["name"] for v in movie["category"]))
    field("Nội dung", movie.get("content"))
    field("Đạo diễn", ", ".join(movie["director"]))
    field("Diễn viên", ", ".join(movie["actor"]))
    if movie.get("trailer_url"):
        st.link_button("Mở trailer", movie["trailer_url"])
    else:
        st.caption("Trailer: Chưa có từ nguồn cung cấp.")
    groups = record["episodes"]
    if not groups:
        st.info("Chưa có nguồn phát cho phim này.")
        return
    group_index = st.selectbox("Máy chủ", range(len(groups)), format_func=lambda i: groups[i]["server_name"], key=f"{prefix}_server")
    entries = groups[group_index]["server_data"]
    field("Số tập hiện có trên máy chủ", len(entries))
    field("Tổng số tập theo nguồn", movie.get("episode_total"))
    index = st.selectbox("Chọn tập", range(len(entries)), format_func=lambda i: "Full" if entries[i]["name"].lower() == "full" else f"Tập {entries[i]['name']}", key=f"{prefix}_{group_index}_episode")
    if st.checkbox("Mở trình phát từ nguồn bên ngoài", key=f"{prefix}_play"):
        url = entries[index]["link_embed"]
        components.iframe(url, height=360, scrolling=False)
        st.link_button("Mở tập tại nguồn", url)
        st.caption("Trình phát phụ thuộc khả năng hoạt động và cho phép nhúng của nguồn.")


def render_card(record, prefix, rank=None, score_label=None):
    movie = record["movie"]
    if rank is not None:
        st.caption(f"GỢI Ý {rank:02d}")
    if movie.get("poster_url"):
        st.image(movie["poster_url"], width="stretch")
    else:
        st.markdown('<div style="aspect-ratio:2/3;background:linear-gradient(145deg,#dbeafe,#e0e7ff);border:1px solid #CBD5E1;border-radius:16px;display:flex;align-items:center;justify-content:center;color:#3B82F6;font-weight:600;font-size:18px">🎬 Chưa có poster</div>', unsafe_allow_html=True)
    st.subheader(movie["name"])
    field("Tên gốc", movie.get("origin_name"), True)
    field("Năm", movie.get("year"), True)
    field("Quốc gia", " · ".join(v["name"] for v in movie["country"]), True)
    duration = str(movie.get("time") or "")
    field("Thời lượng", f"{duration} phút" if duration.isdigit() else duration, True)
    field("Thể loại", " · ".join(v["name"] for v in movie["category"]), True)
    field("Chất lượng", movie.get("quality"), True)
    field("Ngôn ngữ / phụ đề", movie.get("lang"), True)
    field("Tập hiện tại", movie.get("episode_current"), True)
    rating = movie["tmdb"]
    field("Điểm TMDB", f"{rating['vote_average']:g} / 10 ({rating['vote_count']} lượt)" if rating["vote_count"] > 0 else "Chưa có đánh giá")
    if score_label:
        st.info(score_label)
    saved = st.session_state.setdefault("catalog_watch_later", [])
    identity = f"ml_{record['movielens_id']}" if record.get("movielens_id") is not None else record["key"]
    if st.button("♥ Đã lưu · Bỏ lưu" if identity in saved else "♡ Xem sau", key=f"{prefix}_save", width="stretch"):
        if identity in saved:
            saved.remove(identity)
        else:
            saved.append(identity)
        st.rerun()
    st.caption("Xem sau chỉ lưu trong phiên hiện tại.")
    with st.expander("Xem chi tiết / Chọn tập"):
        render_details(record, prefix)


def get_catalog():
    records = load()
    if not records:
        for path in sorted((ROOT / "examples").glob("*.json")):
            save(json.loads(path.read_text(encoding="utf-8")))
        records = load()
    return records


def render_catalog():
    st.subheader("Kho phim")
    records = get_catalog()
    with st.expander("Nhập phim bằng JSON API"):
        st.caption("Dán toàn bộ JSON có status, movie và episodes. Phim được lưu trên máy chủ; nhập lại cùng ID sẽ cập nhật. Công cụ hiện dành cho bản chạy trên máy cá nhân.")
        with st.form("import_movie"):
            raw = st.text_area("Dán JSON API phim", height=240)
            submitted = st.form_submit_button("Nhập / cập nhật phim", type="primary")
        if submitted:
            try:
                if len(raw.encode("utf-8")) > 2_000_000:
                    raise ValueError("JSON quá lớn (tối đa 2 MB).")
                record = save(json.loads(raw))
            except (ValueError, TypeError, OSError, sqlite3.Error) as error:
                st.error(f"Chưa nhập được: {error}")
            else:
                st.session_state.import_notice = f"Đã lưu {record['movie']['name']}. " + (f"Đã liên kết MovieLens ID {record['movielens_id']}." if record["movielens_id"] else "Chưa tìm được phim MovieLens trùng tên gốc và năm; phim có trong kho, chưa tham gia mô hình gợi ý.")
                st.rerun()
    if "import_notice" in st.session_state:
        st.success(st.session_state.pop("import_notice"))
    search = st.text_input("Tìm trong kho phim", placeholder="Tên tiếng Việt hoặc tên gốc")
    records = [r for r in records if search.casefold() in (r["movie"]["name"] + " " + str(r["movie"].get("origin_name", ""))).casefold()]
    st.caption(f"Số phim: {len(records)}")
    if not records:
        st.info("Không tìm thấy phim phù hợp.")
    grid = st.columns(3)
    for index, record in enumerate(records):
        with grid[index % 3], st.container(border=True):
            render_card(record, f"catalog_{record['key']}")
