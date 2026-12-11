const $ = (s) => document.querySelector(s);
const state = { ratings: {}, savingRatings: false, offset: 0, info: null, user: null, authConfig: { google_enabled: false, google_client_id: "" } };
const PAGE = 24;
const adminTabs = new Set(["sample", "compare"]);
const GRADS = ["from-blue-200 to-indigo-200", "from-sky-200 to-blue-300", "from-indigo-200 to-violet-200", "from-cyan-200 to-sky-200", "from-blue-100 to-slate-300"];

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = "Có lỗi xảy ra, vui lòng thử lại.";
    try { msg = (await r.json()).detail || msg; } catch (e) {}
    throw Object.assign(new Error(msg), { status: r.status });
  }
  return r.json();
}
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : "");

let sessionPending = true;
const initialSession = api("/api/auth/me").then((me) => {
  state.user = me.user;
  return me;
}).catch(() => null).finally(() => { sessionPending = false; });

async function show(tab) {
  if (tab === "pick" && !(await requireSignedIn("pick"))) return false;
  if (adminTabs.has(tab) && state.user?.role !== "admin") tab = "home";
  if (siteMenu.open) siteMenu.close();
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + tab));
  document.querySelectorAll(".tab-btn").forEach((button) => {
    const active = button.dataset.tab === tab;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  const watching = tab === "watch";
  document.body.classList.toggle("watch-mode", watching);
  $("#watch-menu").hidden = !watching;
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (tab === "watch") loadWatch();
  if (tab === "pick" || tab === "saved") refreshWatchPersonal();
  if (tab === "compare") loadCompare();
  if (tab === "sample") loadSampleUsers();
  return true;
}

function posterBox(m) {
  if (safeUrl(m.poster)) return `<img src="${esc(m.poster)}" alt="${esc(m.title)}" loading="lazy" class="poster w-full object-cover rounded-2xl" onerror="this.outerHTML=placeholder(${m.id},esc(this.alt))">`;
  return placeholder(m.id, esc(m.title));
}
function placeholder(id, title) {
  return `<div class="poster w-full rounded-2xl bg-gradient-to-br ${GRADS[id % GRADS.length]} flex items-center justify-center p-3 text-center font-bold text-slate-700 text-sm">${title}</div>`;
}

function stars(id) {
  const cur = state.ratings[id] || 0;
  return `<div class="flex justify-center" data-stars="${id}">` +
    [1, 2, 3, 4, 5].map((n) => `<button type="button" class="star ui-icon ${n <= cur ? "on" : ""}" onclick="rate(${id},${n})" aria-label="${n} sao" aria-pressed="${n === cur}" title="${n} sao"${state.savingRatings ? " disabled" : ""}>&#9733;</button>`).join("") + `</div>`;
}

function movieCardPoster(m, rank = "") {
  return `<div class="watch-cover">${posterBox(m)}${rank}${m.watchable ? '<span class="watch-play" aria-hidden="true"></span>' : ""}</div>`;
}

function pickCard(m, extra) {
  return `<div class="bg-white border ${state.ratings[m.id] ? "border-primary" : "border-slate-300"} rounded-2xl p-2 shadow-lg shadow-black/5 flex flex-col${extra ? " pick-extra-film" : ""}" id="pc-${m.id}">
    <button type="button" onclick="openMovie(${m.id}, !!event.target.closest('.watch-play'))" class="movie-poster-button text-left">${movieCardPoster(m)}
    <div class="font-bold text-sm mt-2 line-clamp-2 min-h-[2.5rem]">${esc(m.title)}</div>
    <div class="text-xs text-slate-500">${m.year ?? ""} · ${esc(m.genres.slice(0, 2).join(", "))}</div></button>
    ${stars(m.id)}${saveMovieControl("movielens:" + m.id, "card-save")}</div>`;
}

function recCard(m, i, carousel = false) {
  const why = m.note || (m.score != null ? `Điểm xếp hạng: ${m.score.toFixed(2)}` : "");
  const rank = `<span class="movie-rank absolute top-2 left-2 bg-primary text-white text-xs font-bold px-2 py-1 rounded-full">#${i + 1}</span>`;
  const poster = carousel ? movieCardPoster(m, rank) :
    `<div class="relative">${posterBox(m)}${rank}${m.watchable ? '<span class="absolute top-2 right-2 bg-white text-primary rounded-full p-1 ui-icon text-base">&#9654;</span>' : ""}</div>`;
  const cardClass = "bg-white border border-slate-300 hover:border-primary rounded-2xl p-2 shadow-lg shadow-black/5";
  const detail = `<button type="button" onclick="openMovie(${m.id}, !!event.target.closest('.watch-play'))" class="${carousel ? "movie-poster-button" : "reveal transition hover:-translate-y-1 " + cardClass} text-left" style="animation-delay:${i * 50}ms">
    ${poster}
    <div class="font-bold text-sm mt-2 line-clamp-2 min-h-[2.5rem]">${esc(m.title)}</div>
    <div class="text-xs text-slate-500">${m.year ?? ""} · ${esc(m.genres.slice(0, 2).join(", "))}</div>
    <div class="text-xs font-semibold text-blue-700 mt-1">${esc(why)}</div>
    ${m.fallback ? '<div class="text-xs text-slate-600">Thiếu phim tương tự, dùng điểm nền</div>' : ""}</button>`;
  return carousel ? `<div class="pick-recommendation ${cardClass}">${detail}${saveMovieControl("movielens:" + m.id, "card-save")}</div>` : detail;
}

function updateCount() {
  const n = Object.keys(state.ratings).length;
  $("#rated-count").textContent = n;
  $("#pick-hint").textContent = n === 0 ? "Hãy chấm điểm vài phim để nhận gợi ý riêng (chưa chấm sẽ hiện phim phổ biến)." : n < 5 ? `Bạn đã chấm ${n} phim. Chấm thêm ${5 - n} phim nữa để gợi ý chính xác hơn.` : `Tuyệt! Bạn đã chấm ${n} phim. Bấm "Gợi ý cho tôi".`;
}

function renderRatings() {
  document.querySelectorAll("#movie-grid [data-stars]").forEach((group) => {
    const id = Number(group.dataset.stars);
    const el = $("#pc-" + id);
    el.classList.toggle("border-primary", !!state.ratings[id]);
    el.classList.toggle("border-slate-300", !state.ratings[id]);
    group.outerHTML = stars(id);
  });
  $("#clear-ratings").disabled = state.savingRatings;
  $("#get-recs").disabled = state.savingRatings;
  updateCount();
}

async function saveRatings(change) {
  if (state.savingRatings) return;
  const message = $("#rating-status");
  message.textContent = "";
  if (!state.user) {
    if (change.clear) state.ratings = {};
    else if (change.rating === null) delete state.ratings[change.movie_id];
    else state.ratings[change.movie_id] = change.rating;
    renderRatings();
    return;
  }
  state.savingRatings = true;
  message.classList.remove("text-red-600");
  message.textContent = "Đang lưu đánh giá…";
  renderRatings();
  try {
    const result = await api("/api/ratings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(change) });
    state.ratings = result.ratings;
    message.textContent = "Đã lưu đánh giá.";
  } catch (e) {
    message.classList.add("text-red-600");
    message.textContent = `Chưa xác nhận được thay đổi. ${e.message} Hãy thử lại hoặc tải lại trang để kiểm tra.`;
  } finally {
    state.savingRatings = false;
    renderRatings();
  }
}

function rate(id, n) {
  return saveRatings({ movie_id: id, rating: state.ratings[id] === n ? null : n });
}
function clearRatings() {
  return saveRatings({ clear: true });
}

let movieRequest;
let movieQuery;
let movieTotal = 0;
const pickCatalog = $("#pick-catalog");
const pickLayout = $("#pick-layout");

pickLayout.onclick = () => {
  const expanded = pickCatalog.classList.toggle("is-expanded");
  pickLayout.setAttribute("aria-expanded", String(expanded));
  pickLayout.textContent = expanded ? "Thu gọn" : "Xem thêm phim";
  pickCatalog.scrollIntoView({ block: "start" });
  if (expanded && state.offset === PAGE && state.offset < movieTotal) loadMovies(false);
};

async function loadMovies(reset) {
  if (!state.user) return;
  const filters = new URLSearchParams({ q: $("#q").value, genre: $("#genre").value, with_poster: $("#with-poster").checked });
  if (filters.toString() !== movieQuery) reset = true;
  if (!reset && movieRequest) return;
  if (reset) {
    movieRequest?.abort();
    movieQuery = filters.toString();
    state.offset = 0;
    movieTotal = 0;
    $("#movie-grid").replaceChildren();
    $("#more").hidden = true;
  }
  const request = new AbortController();
  movieRequest = request;
  const offset = state.offset;
  const more = $("#more");
  more.disabled = true;
  $("#movie-status").textContent = "Đang tải phim…";
  filters.set("limit", PAGE);
  filters.set("offset", offset);
  try {
    const d = await api("/api/movies?" + filters, { signal: request.signal });
    if (request.signal.aborted || movieRequest !== request) return;
    $("#movie-grid").insertAdjacentHTML("beforeend", d.items.map((movie) => pickCard(movie, offset > 0)).join(""));
    state.offset = offset + d.items.length;
    movieTotal = d.total;
    pickLayout.hidden = !d.total && !pickCatalog.classList.contains("is-expanded");
    more.textContent = "Tải thêm phim";
    more.hidden = state.offset >= d.total;
    $("#movie-status").textContent = d.total ? "" : "Không tìm thấy phim phù hợp. Hãy thử đổi bộ lọc hoặc từ khóa.";
  } catch (e) {
    if (request.signal.aborted || movieRequest !== request) return;
    showLoadStatus("#movie-status", `Không tải được danh sách phim. ${e.message}`, () => loadMovies(reset));
  } finally {
    if (movieRequest === request) {
      movieRequest = null;
      more.disabled = false;
    }
  }
}

let recsRequest;
async function getRecs(scroll = true) {
  if (state.savingRatings || !(await requireSignedIn("pick"))) return;
  const box = $("#recs-box"); box.classList.remove("hidden");
  $("#recs-note").textContent = "";
  $("#recs").replaceChildren();
  $("#recs-status").textContent = "Đang tìm phim hợp với bạn…";
  recsRequest?.abort();
  const request = new AbortController();
  recsRequest = request;
  try {
    const d = await api("/api/recommend", {
      method: "POST", headers: { "Content-Type": "application/json" }, signal: request.signal,
      body: JSON.stringify({ ratings: state.ratings, k: +$("#k").value, genre: $("#genre").value, with_poster: $("#with-poster").checked }),
    });
    if (request.signal.aborted) return;
    const fallback = d.fallback_count ? ` ${d.fallback_count}/${d.items.length} phim thiếu phim tương tự và dùng điểm nền trước khi áp dụng ưu tiên thể loại (nếu có).` : "";
    $("#recs-note").textContent = `${d.method}: ${d.note}${fallback}`;
    $("#recs").innerHTML = d.items.map((movie, index) => recCard(movie, index, true)).join("");
    $("#recs-status").textContent = d.items.length ? "" : "Không còn phim phù hợp với bộ lọc.";
    if (scroll) box.scrollIntoView({ behavior: "smooth" });
  } catch (e) {
    if (!request.signal.aborted && !handleSignInError(e, "pick")) {
      $("#recs-status").textContent = `Không tải được gợi ý. ${e.message}`;
    }
  } finally {
    if (recsRequest === request) recsRequest = null;
  }
}

function showLoadStatus(id, message, retry) {
  const element = $(id);
  element.textContent = message;
  if (!retry) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "ml-2 font-bold text-primary underline";
  button.textContent = "Thử lại";
  button.onclick = retry;
  element.append(button);
}

async function triggerEnrich() {
  try {
    const s = await api("/api/enrich", { method: "POST" });
    showEnrichStatus(s);
    if (s.running) pollEnrich();
  } catch (e) {
    $("#enrich-status").classList.remove("hidden");
    showLoadStatus("#enrich-status", e.message, triggerEnrich);
  }
}

function showEnrichStatus(s) {
  const el = $("#enrich-status");
  el.classList.remove("hidden");
  el.textContent = s.running
    ? `Đang tự động tìm & nhập poster, link xem phim từ VSMOV (${s.checked}/${s.total}, đã thêm ${s.saved} phim)…`
    : s.checked
      ? `Đã kiểm tra ${s.checked} phim, thêm ${s.saved}, gặp lỗi ở ${s.failed} phim.`
      : "Hiện không có phim nào cần đồng bộ.";
}

let enrichPolling = false;
async function pollEnrich() {
  if (enrichPolling) return;
  enrichPolling = true;
  try {
    const s = await api("/api/enrich/status");
    showEnrichStatus(s);
    if (s.running) setTimeout(pollEnrich, 2000);
    else { loadWatch(true); loadMovies(true); }
  } catch (e) {
    showLoadStatus("#enrich-status", `Không cập nhật được tiến độ. ${e.message}`, pollEnrich);
    $("#enrich-status").classList.remove("hidden");
  } finally {
    enrichPolling = false;
  }
}

const HELP = {
  "Popularity": "Gợi ý phim được nhiều người thích nhất, giống nhau cho mọi người.",
  "Bias-only": "Dự đoán theo mức độ dễ/khó tính của người dùng và độ hay trung bình của phim.",
  "Item-CF": "Gợi ý phim tương tự những phim người này đã chấm cao.",
  "MF": "Matrix Factorization: học đặc trưng ẩn của người dùng và phim.",
};
let sampleRequest = 0;
async function loadSampleUsers() {
  if (state.user?.role !== "admin") return;
  const select = $("#s-user");
  if (select.dataset.loading || select.options.length) return;
  select.dataset.loading = "1";
  try {
    const data = await api("/api/users");
    select.replaceChildren(...data.users.map((user) => new Option(user, user)));
    $("#s-help").textContent = HELP[$("#s-method").value];
    $("#s-submit").disabled = !data.users.length;
  } catch (error) {
    showLoadStatus("#s-help", `Không tải được người dùng mẫu. ${error.message}`, loadSampleUsers);
  } finally {
    delete select.dataset.loading;
  }
}
async function sampleRecs() {
  if (state.user?.role !== "admin" || !$("#s-user").value) return;
  const request = ++sampleRequest;
  $("#s-help").textContent = HELP[$("#s-method").value];
  $("#s-stats").textContent = "";
  $("#s-history").hidden = true;
  $("#s-recs").textContent = "Đang tải gợi ý…";
  try {
    const d = await api(`/api/user-recommend?user=${$("#s-user").value}&method=${encodeURIComponent($("#s-method").value)}&k=${$("#s-k").value}`);
    if (request !== sampleRequest) return;
    $("#s-stats").textContent = `Người dùng này đã chấm ${d.seen} phim, điểm trung bình ${d.avg_rating}/5.`;
    $("#s-history-title").textContent = `Lịch sử chấm điểm (${d.history_split}, ${d.history.length} phim)`;
    $("#s-history-list").innerHTML = d.history.map((m) =>
      `<li class="flex justify-between gap-3 py-1"><span>${esc(m.title)}</span><span class="shrink-0">${m.rating}/5</span></li>`
    ).join("");
    $("#s-history").hidden = false;
    $("#s-recs").innerHTML = d.items.map((movie, index) => recCard(movie, index)).join("");
  } catch (e) {
    if (request === sampleRequest) $("#s-recs").innerHTML = `<p class="col-span-full text-red-600">${esc(e.message)}</p>`;
  }
}

async function loadCompare() {
  if (state.user?.role !== "admin") return;
  const table = $("#metrics-table");
  if (table.dataset.done || table.dataset.loading) return;
  table.dataset.loading = 1;
  showLoadStatus("#compare-status", "Đang tải kết quả đánh giá…");
  try {
    const d = await api("/api/metrics");
    renderMetrics(d);
    table.dataset.done = 1;
    showLoadStatus("#compare-status", "");
  } catch (e) {
    showLoadStatus("#compare-status", `Không tải được kết quả. ${e.message}`, loadCompare);
  } finally {
    delete table.dataset.loading;
  }
}

function renderMetrics(d) {
  const split = { test: "Tập kiểm tra (test)", validation: "Tập xác thực (validation)" }[d.split] || "Tập đánh giá chưa xác định";
  const count = (n) => n == null ? "chưa có số liệu" : n.toLocaleString("vi-VN");
  $("#metrics-context").textContent = `${split}. Xếp hạng trên ${count(d.cohort?.ranking_users)} người dùng. ` +
    `RMSE warm tính trên ${count(d.cohort?.warm_rating_interactions)} lượt chấm có cả người dùng và phim trong tập huấn luyện.`;
  const f = (v, n = 3) => (v == null || v === "" || Number.isNaN(+v) ? "–" : (+v).toFixed(n));
  const cols = [["rmse_warm", "RMSE warm"], ["precision@5", "P@5"], ["recall@5", "R@5"], ["precision@10", "P@10"], ["recall@10", "R@10"], ["precision@20", "P@20"], ["recall@20", "R@20"]];
  const best = {};
  for (const [key] of cols) {
    const values = d.metrics.map((m) => m[key]).filter(Number.isFinite);
    best[key] = values.length ? (key === "rmse_warm" ? Math.min(...values) : Math.max(...values)) : null;
  }
  $("#metrics-table").innerHTML = `<thead><tr class="text-slate-500 border-b"><th class="py-2 pr-4">Mô hình</th>${cols.map(([, l]) => `<th class="py-2 px-2">${l}</th>`).join("")}</tr></thead><tbody>` +
    d.metrics.map((m) => `<tr class="border-b last:border-0"><td class="py-3 pr-4 font-bold">${esc(m.model)}</td>${cols.map(([k]) => `<td class="px-2 ${m[k] != null && m[k] === best[k] ? "font-bold text-primary" : ""}">${k === "rmse_warm" && m[k] == null ? "N/A" : f(m[k])}</td>`).join("")}</tr>`).join("") + "</tbody>";
  const bars = (key, el) => { const max = Math.max(...d.metrics.map((m) => +m[key] || 0)); $(el).innerHTML = d.metrics.map((m) => `<div class="mb-3"><div class="flex justify-between text-sm"><span class="font-semibold">${esc(m.model)}</span><span>${f(m[key])}</span></div><div class="h-2 bg-slate-100 rounded-full overflow-hidden"><div class="h-full bg-gradient-to-r from-primary to-sky-300" style="width:${max ? (100 * (+m[key] || 0)) / max : 0}%"></div></div></div>`).join(""); };
  bars("precision@10", "#bars-p"); bars("recall@10", "#bars-r");
  const winners = (key) => d.metrics.filter((m) => Number.isFinite(m[key]) && m[key] === best[key]).map((m) => m.model).join(", ");
  $("#metrics-summary").textContent = [["rmse_warm", "RMSE warm thấp nhất"], ["precision@10", "Precision@10 cao nhất"], ["recall@10", "Recall@10 cao nhất"]]
    .filter(([key]) => best[key] !== null)
    .map(([key, label]) => `${label}: ${winners(key)} (${f(best[key])}).`).join(" ");
}

let detailRequest = 0;
const movieDialog = $("#modal");

function renderMovieMessage(title, message) {
  $("#modal-body").innerHTML = `<section class="movie-detail-message" role="status"><h2 id="movie-dialog-title">${esc(title)}</h2><p>${esc(message)}</p></section>`;
}

function beginMovieDetail() {
  const request = ++detailRequest;
  renderMovieMessage("Đang tải chi tiết", "Đang mở thông tin phim…");
  if (!movieDialog.open) movieDialog.showModal();
  $("#modal-body").scrollTop = 0;
  document.body.classList.add("movie-dialog-open");
  return request;
}

function renderMovieDetail({ title, original, poster, meta, genres, content, facts, trailer, actions = "", playback, report }) {
  const trailerHref = watchUrl(trailer, true);
  $("#modal-body").innerHTML = `<div class="movie-detail-hero">
    <div class="movie-detail-poster" aria-hidden="true"><span>${esc(title)}</span></div>
    <div class="movie-detail-identity">
      <h2 id="movie-dialog-title">${esc(title)}</h2>
      ${original && original !== title ? `<p class="movie-detail-original">${esc(original)}</p>` : ""}
      ${meta ? `<p class="movie-detail-meta">${esc(meta)}</p>` : ""}
      ${genres.length ? `<div class="movie-detail-chips">${genres.map((genre) => `<span>${esc(genre)}</span>`).join("")}</div>` : ""}
      <div class="movie-detail-actions">
        ${trailerHref ? `<a class="movie-detail-action" href="${esc(trailerHref)}" target="_blank" rel="noopener noreferrer">▶ Trailer</a>` : ""}
        ${actions}
        ${report ? '<button type="button" id="movie-report" class="movie-detail-action">Báo lỗi phim</button>' : ""}
      </div>
    </div></div>
    <div class="movie-detail-main">
      <section class="movie-detail-section"><h3>Nội dung phim</h3>
        <p>${esc(content || "Chưa có mô tả cho phim này.")}</p>
        ${facts.filter(([, value]) => value).map(([label, value]) => `<p><b>${esc(label)}</b> ${esc(value)}</p>`).join("")}
      </section>
      <section class="movie-detail-section"><h3>Xem phim</h3>${playback}</section>
    </div>`;
  const image = watchImage(poster, "", true);
  if (image) $(".movie-detail-poster").append(image);
  if (report) $("#movie-report").onclick = () => openReport(title, report);
}

function setMovieSource(screen, url, title) {
  const source = watchUrl(url, true);
  if (!source) {
    screen.textContent = "Nguồn phát không hợp lệ.";
    return false;
  }
  const player = document.createElement("iframe");
  player.src = source;
  player.title = title;
  player.allowFullscreen = true;
  player.referrerPolicy = "no-referrer";
  player.setAttribute("sandbox", "allow-scripts allow-same-origin allow-presentation");
  const link = document.createElement("a");
  link.href = source;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "Mở nguồn phát ở tab mới";
  screen.replaceChildren(player, link);
  return true;
}

async function openMovie(id, playNow = false) {
  if (!(await requireSignedIn("movie"))) return;
  const request = beginMovieDetail();
  try {
    const m = await api("/api/movie/" + id);
    if (request !== detailRequest) return;
    const d = m.detail;
    const playback = d?.episodes.length ? `<div class="movie-detail-controls">
      <label>Nguồn phát<select id="srv">${d.episodes.map((g, i) => `<option value="${i}">${esc(g.server)}</option>`).join("")}</select></label>
      <label>Tập phim<select id="ep"></select></label>
      <button id="play" type="button" class="movie-detail-action">▶ Phát</button>
      </div><div id="player" class="movie-detail-screen"></div>
      <p class="movie-detail-status">Video do nguồn bên ngoài cung cấp.</p>` :
      `<p>${m.enrichment_pending
        ? "Đang tìm mô tả và nguồn phát. Bạn có thể mở lại phim sau để kiểm tra."
        : "Phim này chưa có nguồn phát trên CineMatch."}</p>`;
    renderMovieDetail({
      title: d?.name || m.title, original: d?.origin_name || m.title, poster: m.poster,
      meta: [m.year, d?.time].filter(Boolean).join(" · "), genres: m.genres, content: d?.content,
      facts: [["Diễn viên", d?.actor?.slice(0, 6).join(", ")], ["Quốc gia", d?.country?.join(", ")],
        ["MovieLens", `${m.ratings.toLocaleString("vi-VN")} lượt đánh giá`]],
      trailer: d?.trailer, actions: saveMovieControl("movielens:" + m.id, "movie-detail-action", "watch-save"),
      report: { movie_id: m.id },
      playback: `${playback}<p id="watch-detail-status" class="movie-detail-status" role="status"></p>`,
    });
    if (d?.episodes.length) {
      const server = $("#srv"), episodes = $("#ep"), screen = $("#player");
      const fill = () => {
        screen.replaceChildren();
        episodes.replaceChildren(...d.episodes[Number(server.value)].items.map((episode, i) =>
          new Option(episode.name.toLowerCase() === "full" ? "Bản đầy đủ" : `Tập ${episode.name}`, i)));
      };
      fill();
      server.onchange = fill;
      $("#play").onclick = () => {
        const episode = d.episodes[Number(server.value)].items[Number(episodes.value)];
        setMovieSource(screen, episode.embed, `${m.title} — ${episode.name}`);
      };
      if (playNow) $("#play").click();
    }
  } catch (e) {
    if (request === detailRequest && !handleSignInError(e, "movie")) renderMovieMessage("Không mở được phim", e.message);
  }
}
function closeModal() {
  if (!movieDialog.open) return;
  detailRequest++;
  movieDialog.close();
  $("#modal-body").replaceChildren();
  document.body.classList.remove("movie-dialog-open");
}
const reportDialog = $("#report-dialog");
const reportForm = $("#report-form");
const reportButton = reportForm.querySelector("button");
const reportStatus = $("#report-status");
let reportContext;

function openReport(title = "", reference = {}) {
  reportContext = { ...reference };
  reportForm.reset();
  reportForm.hidden = !state.user;
  reportButton.disabled = false;
  reportStatus.textContent = "";
  $("#report-login").hidden = Boolean(state.user);
  $("#report-movie").textContent = title;
  $("#report-movie").hidden = !title;
  reportForm.elements.details.required = !title;
  reportForm.elements.details.placeholder = title ? "Thêm số tập hoặc mô tả lỗi nếu cần" : "Nhập tên phim (nếu có) và mô tả lỗi";
  reportDialog.showModal();
  if (state.user) reportForm.elements.category.focus();
}

const loginGate = $("#login-gate");
let loginAudio;

function playLoginChime() {
  try {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    loginAudio ??= new Audio();
    loginAudio.resume().then(() => {
      if (!loginGate.open || loginAudio.state !== "running") return;
      const start = loginAudio.currentTime;
      [520, 410].forEach((frequency, index) => {
        const at = start + index * .11;
        const tone = loginAudio.createOscillator();
        const volume = loginAudio.createGain();
        tone.frequency.value = frequency;
        volume.gain.setValueAtTime(0, at);
        volume.gain.linearRampToValueAtTime(.045, at + .015);
        volume.gain.exponentialRampToValueAtTime(.001, at + .11);
        tone.connect(volume).connect(loginAudio.destination);
        tone.start(at);
        tone.stop(at + .12);
      });
    }).catch(() => {});
  } catch {
    // A blocked audio context should not prevent the sign-in prompt.
  }
}

function openLoginGate(reason) {
  const messages = {
    pick: "Đăng nhập để nhận gợi ý phim dành riêng cho bạn.",
    chat: "Đăng nhập để trò chuyện về phim và nhận gợi ý theo điểm bạn đã chấm.",
    movie: "Đăng nhập để xem phim và thông tin chi tiết.",
  };
  $("#login-gate-message").textContent = messages[reason];
  if (siteMenu.open) siteMenu.close();
  if (!loginGate.open) {
    loginGate.showModal();
    playLoginChime();
  }
}

async function requireSignedIn(reason) {
  if (sessionPending) await initialSession;
  if (state.user) return true;
  openLoginGate(reason);
  return false;
}

function handleSignInError(error, reason) {
  if (error.status !== 401) return false;
  state.user = null;
  renderAuthBar();
  if (reason === "movie") closeModal();
  if (reason === "pick" && $("#view-pick").classList.contains("active")) show("home");
  openLoginGate(reason);
  return true;
}

$("#login-gate-close").onclick = () => loginGate.close();

$("#footer-report").onclick = () => openReport();
$("#report-close").onclick = () => reportDialog.close();
reportForm.onsubmit = async (event) => {
  event.preventDefault();
  const context = reportContext;
  const { category, details } = reportForm.elements;
  reportButton.disabled = true;
  reportStatus.textContent = "Đang gửi…";
  try {
    await api("/api/movie-reports", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...context, category: category.value, details: details.value }),
    });
    if (context !== reportContext) return;
    reportForm.hidden = true;
    reportStatus.textContent = "Đã gửi báo lỗi đến quản trị viên.";
    if (reportDialog.open) $("#report-close").focus();
  } catch (error) {
    if (context === reportContext) reportStatus.textContent = error.message;
  } finally {
    if (context === reportContext) reportButton.disabled = false;
  }
};

const movieRequestDialog = $("#movie-request-dialog");
const movieRequestForm = $("#movie-request-form");
const movieRequestSubmit = movieRequestForm.querySelector("button[type='submit']");
const movieRequestStatus = $("#movie-request-status");

function openMovieRequest() {
  if (siteMenu.open) siteMenu.close();
  if (!movieRequestSubmit.disabled) {
    movieRequestForm.hidden = !state.user;
    movieRequestForm.reset();
    movieRequestStatus.textContent = "";
  }
  $("#movie-request-login").hidden = Boolean(state.user);
  movieRequestDialog.showModal();
  if (state.user && !movieRequestSubmit.disabled) $("#movie-request-name").focus();
}

$("#movie-request-close").onclick = () => movieRequestDialog.close();
movieRequestForm.onsubmit = async (event) => {
  event.preventDefault();
  const fields = new FormData(movieRequestForm);
  const title = fields.get("title").trim();
  if (!title) {
    movieRequestStatus.textContent = "Hãy nhập tên phim bạn muốn yêu cầu.";
    return;
  }
  movieRequestSubmit.disabled = true;
  movieRequestStatus.textContent = "Đang gửi yêu cầu…";
  try {
    await api("/api/movie-requests", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, year: fields.get("year") ? Number(fields.get("year")) : null, details: fields.get("details") }),
    });
    movieRequestForm.hidden = true;
    movieRequestStatus.textContent = "Đã gửi yêu cầu đến quản trị viên CineMatch.";
    if (movieRequestDialog.open) $("#movie-request-close").focus();
  } catch (error) {
    movieRequestStatus.textContent = error.message;
  } finally {
    movieRequestSubmit.disabled = false;
  }
};

$("#movie-dialog-close").onclick = closeModal;
movieDialog.addEventListener("cancel", (event) => { event.preventDefault(); closeModal(); });
function isMovieBackdrop(event) {
  if (event.target !== movieDialog) return false;
  const { left, top, right, bottom } = movieDialog.getBoundingClientRect();
  return event.clientX < left || event.clientX >= right || event.clientY < top || event.clientY >= bottom;
}
let backdropPressed = false;
movieDialog.addEventListener("pointerdown", (event) => { backdropPressed = isMovieBackdrop(event); });
movieDialog.addEventListener("pointercancel", () => { backdropPressed = false; });
movieDialog.addEventListener("click", (event) => {
  if (backdropPressed && isMovieBackdrop(event)) closeModal();
  backdropPressed = false;
});

const siteMenu = $("#site-menu");
const siteMenuToggle = $("#site-menu-toggle");
const compactHeader = matchMedia("(max-width: 77rem)");
const headerNav = $(".main-nav");
const authBar = $("#auth-bar");

function layoutHeader() {
  const focused = document.activeElement;
  const focusWasInDrawer = siteMenu.open && siteMenu.contains(focused);
  const focusWasInHeader = $("#header-links").contains(focused);
  if (siteMenu.open) siteMenu.close();
  $(compactHeader.matches ? "#site-menu-links" : "#header-links").append(headerNav, authBar);
  if (compactHeader.matches && focusWasInHeader) siteMenuToggle.focus();
  if (!compactHeader.matches && focusWasInDrawer) headerNav.querySelector("[aria-current]")?.focus();
}

siteMenuToggle.onclick = () => {
  siteMenu.showModal();
  siteMenuToggle.setAttribute("aria-expanded", "true");
};
$("#site-menu-close").onclick = () => siteMenu.close();
siteMenu.addEventListener("close", () => {
  if (!siteMenu.open) siteMenuToggle.setAttribute("aria-expanded", "false");
});
let menuBackdropPressed = false;
siteMenu.addEventListener("pointerdown", (event) => { menuBackdropPressed = event.target === siteMenu; });
siteMenu.addEventListener("pointercancel", () => { menuBackdropPressed = false; });
siteMenu.addEventListener("click", (event) => {
  if (menuBackdropPressed && event.target === siteMenu) siteMenu.close();
  menuBackdropPressed = false;
});
compactHeader.addEventListener("change", layoutHeader);
layoutHeader();

function avatarHtml(user) {
  const url = user?.avatar_url || "";
  if (url && (/^https?:\/\//i.test(url) || url.startsWith("data:image/"))) {
    return `<img src="${esc(url)}" alt="" class="w-9 h-9 rounded-full object-cover border-2 border-primary/50" />`;
  }
  const ch = (user?.display_name || "U").trim().charAt(0).toUpperCase();
  return `<span class="w-9 h-9 rounded-full bg-gradient-to-br from-blue-600 to-indigo-500 text-white font-bold flex items-center justify-center text-sm border-2 border-white shadow">${esc(ch)}</span>`;
}

function renderAuthBar() {
  const bar = authBar;
  const request = '<button type="button" id="movie-request-open" class="header-movie-request" onclick="openMovieRequest()">Yêu cầu phim</button>';
  document.querySelectorAll("[data-admin-tab]").forEach((tab) => { tab.hidden = state.user?.role !== "admin"; });
  if (!state.user) {
    bar.innerHTML = `<div class="header-auth-links">${request}
      <a href="/login" class="btn-glow bg-primary text-white text-sm font-bold px-4 py-2 rounded-xl border border-primary">Đăng nhập</a>
      <a href="/register" class="btn-glow bg-white text-slate-800 hover:text-primary hover:border-primary text-sm font-bold px-4 py-2 rounded-xl border border-slate-300">Đăng ký</a>
    </div>`;
  } else {
    const admin = state.user.role === "admin" ? '<a href="/admin" class="watch-admin-link">Quản trị</a>' : "";
    bar.innerHTML = `<div class="header-auth-links">${admin}${request}<a href="/settings" title="Cài đặt tài khoản" class="btn-glow inline-flex items-center gap-2.5 bg-white border border-slate-300 hover:border-primary pl-1.5 pr-3.5 py-1 rounded-full text-sm font-bold text-slate-800">
      ${avatarHtml(state.user)}<span class="header-account-name">${esc(state.user.display_name)}</span></a></div>`;
  }
}

function observeHomeCards() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      delete entry.target.dataset.homeRevealPending;
      observer.unobserve(entry.target);
    }
  }, { threshold: .15 });
  for (const group of [".home-step", ".home-benefit"]) {
    document.querySelectorAll(group).forEach((card, index) => {
      card.dataset.homeRevealPending = "";
      card.style.setProperty("--home-reveal-delay", `${(index % 3) * 65}ms`);
      observer.observe(card);
    });
  }
}

function renderHomeStats(info) {
  const container = $("#stats");
  const format = new Intl.NumberFormat("vi-VN");
  const stats = [["Người dùng", info.users], ["Phim", info.movies], ["Lượt đánh giá", info.ratings]];
  container.innerHTML = stats.map(([label, total]) => `
    <div role="group" aria-label="${format.format(total)} ${esc(label)} trong dữ liệu" class="bg-white border border-slate-300 rounded-3xl p-5 shadow-xl shadow-black/5">
      <div class="home-stat-value text-3xl font-black text-primary" aria-hidden="true">0</div>
      <div class="text-sm text-slate-600">${esc(label)} trong dữ liệu</div>
    </div>`).join("");
  const numbers = container.querySelectorAll(".home-stat-value");
  const paint = (progress) => stats.forEach(([, total], index) => {
    numbers[index].textContent = format.format(Math.round(total * progress));
  });
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) {
    paint(1);
    return;
  }
  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    observer.disconnect();
    let started;
    const frame = (timestamp) => {
      started ??= timestamp;
      const progress = Math.min((timestamp - started) / 750, 1);
      paint(1 - (1 - progress) ** 3);
      if (progress < 1) requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }, { threshold: .25 });
  observer.observe(container);
}

async function init() {
  observeHomeCards();
  $("#home-step-start").onclick = async () => {
    if (await show("pick")) $("#pick-title").focus({ preventScroll: true });
  };
  try {
    const [info, me, cfg] = await Promise.all([api("/api/info"), initialSession, api("/api/auth/config")]);
    if (!me) throw new Error("Không kiểm tra được trạng thái đăng nhập.");
    state.info = info; state.authConfig = cfg;
    if (me.ratings) state.ratings = Object.fromEntries(Object.entries(me.ratings).map(([k, v]) => [+k, v]));
    renderAuthBar();
    $("#genre").insertAdjacentHTML("beforeend", state.info.genres.map((g) => `<option>${esc(g)}</option>`).join(""));
    if (state.user?.role === "admin") {
      $("#s-method").replaceChildren(...state.info.methods.map((method) => new Option(method, method)));
      $("#s-method").value = state.info.methods.includes("MF") ? "MF" : state.info.methods[0];
      $("#s-method").onchange = () => { $("#s-help").textContent = HELP[$("#s-method").value]; };
    }
    renderHomeStats(state.info);
  } catch (e) { $("#stats").innerHTML = `<p class="col-span-3 text-red-600">Không kết nối được máy chủ: ${esc(e.message)}</p>`; }
  let t;
  $("#q").oninput = () => {
    movieRequest?.abort();
    $("#more").disabled = true;
    clearTimeout(t);
    t = setTimeout(() => loadMovies(true), 300);
  };
  $("#genre").onchange = () => { clearTimeout(t); loadMovies(true); };
  $("#with-poster").onchange = () => {
    clearTimeout(t);
    loadMovies(true);
    if (!$("#recs-box").classList.contains("hidden")) getRecs(false);
  };
  const requestedTab = new URLSearchParams(location.search).get("view");
  updateCount();
  loadMovies(true);
  show(location.pathname === "/watch" ? "watch" : requestedTab === "saved" || adminTabs.has(requestedTab) ? requestedTab : "home");
}
document.addEventListener("DOMContentLoaded", init);
