const $ = (s) => document.querySelector(s);
const state = { ratings: {}, offset: 0, info: null, user: null, authConfig: { google_enabled: false, google_client_id: "" } };
const PAGE = 24;
const GRADS = ["from-blue-200 to-indigo-200", "from-sky-200 to-blue-300", "from-indigo-200 to-violet-200", "from-cyan-200 to-sky-200", "from-blue-100 to-slate-300"];

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = "Có lỗi xảy ra, vui lòng thử lại.";
    try { msg = (await r.json()).detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  return r.json();
}
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : "");

function show(tab) {
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + tab));
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (tab === "watch") loadWatch();
  if (tab === "compare") loadCompare();
}

function posterBox(m) {
  if (safeUrl(m.poster)) return `<img src="${esc(m.poster)}" alt="" loading="lazy" class="poster w-full object-cover rounded-2xl" onerror="this.outerHTML=placeholder(${m.id},'${esc(m.title).replace(/'/g, "")}')">`;
  return placeholder(m.id, esc(m.title));
}
function placeholder(id, title) {
  return `<div class="poster w-full rounded-2xl bg-gradient-to-br ${GRADS[id % GRADS.length]} flex items-center justify-center p-3 text-center font-bold text-slate-700 text-sm">${title}</div>`;
}

function stars(id) {
  const cur = state.ratings[id] || 0;
  return `<div class="flex justify-center" data-stars="${id}">` +
    [1, 2, 3, 4, 5].map((n) => `<span class="star material-symbols-outlined ${n <= cur ? "on" : ""}" style="font-variation-settings:'FILL' ${n <= cur ? 1 : 0}" onclick="rate(${id},${n})" title="${n} sao">star</span>`).join("") + `</div>`;
}

function pickCard(m) {
  return `<div class="bg-white border ${state.ratings[m.id] ? "border-primary" : "border-slate-300"} rounded-2xl p-2 shadow-lg shadow-black/5 flex flex-col" id="pc-${m.id}">
    <button onclick="openMovie(${m.id})" class="text-left">${posterBox(m)}
    <div class="font-bold text-sm mt-2 line-clamp-2 min-h-[2.5rem]">${esc(m.title)}</div>
    <div class="text-xs text-slate-500">${m.year ?? ""} · ${esc(m.genres.slice(0, 2).join(", "))}</div></button>
    ${stars(m.id)}</div>`;
}

function recCard(m, i) {
  const why = m.note || (m.score != null ? `Điểm dự đoán: ${m.score.toFixed(2)}` : "");
  return `<button onclick="openMovie(${m.id})" class="reveal text-left bg-white border border-slate-300 hover:border-primary rounded-2xl p-2 shadow-lg shadow-black/5 transition hover:-translate-y-1" style="animation-delay:${i * 50}ms">
    <div class="relative">${posterBox(m)}<span class="absolute top-2 left-2 bg-primary text-white text-xs font-bold px-2 py-1 rounded-full">#${i + 1}</span>
    ${m.watchable ? '<span class="absolute top-2 right-2 bg-white text-primary rounded-full p-1 material-symbols-outlined text-base">play_circle</span>' : ""}</div>
    <div class="font-bold text-sm mt-2 line-clamp-2 min-h-[2.5rem]">${esc(m.title)}</div>
    <div class="text-xs text-slate-500">${m.year ?? ""} · ${esc(m.genres.slice(0, 2).join(", "))}</div>
    <div class="text-xs font-semibold text-blue-700 mt-1">${esc(why)}</div></button>`;
}

function updateCount() {
  const n = Object.keys(state.ratings).length;
  $("#rated-count").textContent = n;
  $("#pick-hint").textContent = n === 0 ? "Hãy chấm điểm vài phim để nhận gợi ý riêng (chưa chấm sẽ hiện phim phổ biến)." : n < 5 ? `Bạn đã chấm ${n} phim. Chấm thêm ${5 - n} phim nữa để gợi ý chính xác hơn.` : `Tuyệt! Bạn đã chấm ${n} phim. Bấm "Gợi ý cho tôi".`;
}

function rate(id, n) {
  const removed = state.ratings[id] === n;
  if (removed) delete state.ratings[id]; else state.ratings[id] = n;
  const el = $("#pc-" + id);
  if (el) {
    el.classList.toggle("border-primary", !!state.ratings[id]);
    el.classList.toggle("border-slate-300", !state.ratings[id]);
    el.querySelector("[data-stars]").outerHTML = stars(id);
  }
  updateCount();
  if (state.user) api("/api/ratings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ movie_id: id, rating: removed ? null : n }) }).catch(() => {});
}
function clearRatings() {
  state.ratings = {}; loadMovies(true); updateCount();
  if (state.user) api("/api/ratings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ clear: true }) }).catch(() => {});
}

async function loadMovies(reset) {
  if (reset) { state.offset = 0; $("#movie-grid").innerHTML = ""; }
  const p = new URLSearchParams({ q: $("#q").value, genre: $("#genre").value, limit: PAGE, offset: state.offset });
  try {
    const d = await api("/api/movies?" + p);
    $("#movie-grid").insertAdjacentHTML("beforeend", d.items.map(pickCard).join(""));
    state.offset += d.items.length;
    $("#more").style.display = state.offset < d.total ? "" : "none";
    if (!d.total) $("#movie-grid").innerHTML = '<p class="col-span-full text-center text-slate-500 py-8">Không tìm thấy phim phù hợp. Hãy thử từ khóa khác.</p>';
  } catch (e) { $("#movie-grid").innerHTML = `<p class="col-span-full text-red-600">${esc(e.message)}</p>`; }
}

async function getRecs() {
  const box = $("#recs-box"); box.classList.remove("hidden");
  $("#recs").innerHTML = '<p class="col-span-full text-slate-500">Đang tìm phim hợp với bạn…</p>';
  try {
    const d = await api("/api/recommend", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ratings: state.ratings, k: +$("#k").value, genre: $("#genre").value }) });
    $("#recs-note").textContent = d.note + (d.rated && d.rated < 5 ? " (Chấm thêm phim để chính xác hơn.)" : "");
    $("#recs").innerHTML = d.items.length ? d.items.map(recCard).join("") : '<p class="col-span-full text-slate-500">Không còn phim phù hợp với bộ lọc.</p>';
    box.scrollIntoView({ behavior: "smooth" });
  } catch (e) { $("#recs").innerHTML = `<p class="col-span-full text-red-600">${esc(e.message)}</p>`; }
}

async function loadWatch(force) {
  if ($("#watch-grid").dataset.done && !force) return;
  const d = await api("/api/watchable");
  $("#watch-grid").innerHTML = d.items.length ? d.items.map(recCard).join("") : '<p class="col-span-full text-slate-500">Chưa có phim nào có nguồn phát.</p>';
  $("#watch-grid").dataset.done = 1;
}

async function triggerEnrich() {
  try {
    const s = await api("/api/enrich", { method: "POST" });
    showEnrichStatus(s);
    if (s.running) pollEnrich();
  } catch (e) { $("#enrich-status").textContent = e.message; $("#enrich-status").classList.remove("hidden"); }
}

function showEnrichStatus(s) {
  const el = $("#enrich-status");
  if (!s || (!s.running && !s.checked)) return;
  el.classList.remove("hidden");
  el.textContent = s.running
    ? `Đang tự động tìm & nhập poster, link xem phim từ VSMOV (${s.checked}/${s.total}, đã thêm ${s.saved} phim)…`
    : `Đã hoàn tất bổ sung: kiểm tra ${s.checked} phim phổ biến, thêm mới ${s.saved} phim.`;
}

async function pollEnrich() {
  const s = await api("/api/enrich/status");
  showEnrichStatus(s);
  if (s.running) setTimeout(pollEnrich, 2000);
  else { loadWatch(true); loadMovies(true); }
}

const HELP = {
  "Popularity": "Gợi ý phim được nhiều người thích nhất, giống nhau cho mọi người.",
  "Bias-only": "Dự đoán theo mức độ dễ/khó tính của người dùng và độ hay trung bình của phim.",
  "Item-CF": "Gợi ý phim tương tự những phim người này đã chấm cao.",
  "MF": "Matrix Factorization: học đặc trưng ẩn của người dùng và phim.",
};
async function sampleRecs() {
  $("#s-help").textContent = HELP[$("#s-method").value];
  try {
    const d = await api(`/api/user-recommend?user=${$("#s-user").value}&method=${encodeURIComponent($("#s-method").value)}&k=${$("#s-k").value}`);
    $("#s-stats").textContent = `Người dùng này đã chấm ${d.seen} phim, điểm trung bình ${d.avg_rating}/5.`;
    $("#s-recs").innerHTML = d.items.map(recCard).join("");
  } catch (e) { $("#s-recs").innerHTML = `<p class="col-span-full text-red-600">${esc(e.message)}</p>`; }
}

async function loadCompare() {
  if ($("#metrics-table").dataset.done) return;
  const d = await api("/api/metrics");
  const f = (v, n = 3) => (v == null || v === "" || Number.isNaN(+v) ? "–" : (+v).toFixed(n));
  const cols = [["rmse_warm", "RMSE"], ["precision@5", "P@5"], ["recall@5", "R@5"], ["precision@10", "P@10"], ["recall@10", "R@10"], ["precision@20", "P@20"], ["recall@20", "R@20"]];
  const best = {}; cols.forEach(([k]) => { const v = d.metrics.map((m) => m[k]).filter((x) => x != null && !Number.isNaN(+x)); best[k] = k === "rmse_warm" ? Math.min(...v) : Math.max(...v); });
  $("#metrics-table").innerHTML = `<thead><tr class="text-slate-500 border-b"><th class="py-2 pr-4">Mô hình</th>${cols.map(([, l]) => `<th class="py-2 px-2">${l}</th>`).join("")}</tr></thead><tbody>` +
    d.metrics.map((m) => `<tr class="border-b last:border-0"><td class="py-3 pr-4 font-bold">${esc(m.model)}</td>${cols.map(([k]) => `<td class="px-2 ${m[k] != null && +m[k] === best[k] ? "font-bold text-primary" : ""}">${f(m[k])}</td>`).join("")}</tr>`).join("") + "</tbody>";
  const bars = (key, el) => { const max = Math.max(...d.metrics.map((m) => +m[key] || 0)); $(el).innerHTML = d.metrics.map((m) => `<div class="mb-3"><div class="flex justify-between text-sm"><span class="font-semibold">${esc(m.model)}</span><span>${f(m[key])}</span></div><div class="h-2 bg-slate-100 rounded-full overflow-hidden"><div class="h-full bg-gradient-to-r from-primary to-sky-300" style="width:${max ? (100 * (+m[key] || 0)) / max : 0}%"></div></div></div>`).join(""); };
  bars("precision@10", "#bars-p"); bars("recall@10", "#bars-r");
  $("#metrics-table").dataset.done = 1;
}

async function openMovie(id) {
  const body = $("#modal-body"); $("#modal").classList.remove("hidden"); $("#modal").classList.add("flex");
  body.innerHTML = '<p class="p-8 text-center text-slate-500">Đang tải…</p>';
  try {
    const m = await api("/api/movie/" + id); const d = m.detail;
    const eps = d && d.episodes.length ? `<div class="mt-4"><h4 class="font-bold mb-2">Xem phim</h4>
      <select id="srv" class="py-2 px-3 rounded-xl border border-slate-300 mr-2">${d.episodes.map((g, i) => `<option value="${i}">${esc(g.server)}</option>`).join("")}</select>
      <select id="ep" class="py-2 px-3 rounded-xl border border-slate-300"></select>
      <button id="play" class="ml-2 bg-primary text-white font-bold py-2 px-5 rounded-xl">Phát</button>
      <div id="player" class="mt-3"></div>
      <p class="text-xs text-slate-500 mt-2">Nguồn phát do bên thứ ba cung cấp, có thể không hoạt động.</p></div>` : '<p class="mt-4 p-4 rounded-2xl bg-slate-100 text-sm text-slate-600">Phim này chưa có nguồn phát trên CineMatch. Bạn có thể tìm phim ở dịch vụ xem phim bạn thường dùng.</p>';
    const trailer = d && safeUrl(d.trailer) ? `<a href="${esc(d.trailer)}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 mt-3 text-primary font-bold"><span class="material-symbols-outlined">smart_display</span> Xem trailer</a>` : "";
    body.innerHTML = `<button onclick="closeModal()" class="absolute top-4 right-4 material-symbols-outlined text-slate-500 hover:text-slate-900" aria-label="Đóng">close</button>
      <div class="grid sm:grid-cols-[200px_1fr] gap-6"><div>${posterBox(m)}</div><div>
      <h3 class="text-2xl font-black">${esc(d?.name || m.title)}</h3>
      <p class="text-slate-500 text-sm">${esc(d?.origin_name || "")} ${m.year ? "· " + m.year : ""} ${d?.time ? "· " + esc(d.time) : ""}</p>
      <div class="flex flex-wrap gap-2 mt-3">${m.genres.map((g) => `<span class="px-3 py-1 rounded-full bg-blue-50 text-blue-700 text-xs font-bold">${esc(g)}</span>`).join("")}</div>
      <p class="mt-3 text-sm text-slate-700">${esc(d?.content || "Chưa có mô tả cho phim này.")}</p>
      ${d?.actor?.length ? `<p class="mt-2 text-sm"><b>Diễn viên:</b> ${esc(d.actor.slice(0, 6).join(", "))}</p>` : ""}
      <p class="mt-2 text-xs text-slate-500">${m.ratings} người trong dữ liệu đã đánh giá phim này.</p>${trailer}</div></div>${eps}`;
    if (d && d.episodes.length) {
      const fill = () => { const g = d.episodes[+$("#srv").value]; $("#ep").innerHTML = g.items.map((e, i) => `<option value="${i}">${e.name.toLowerCase() === "full" ? "Full" : "Tập " + esc(e.name)}</option>`).join(""); };
      fill(); $("#srv").onchange = fill;
      $("#play").onclick = () => { const url = safeUrl(d.episodes[+$("#srv").value].items[+$("#ep").value].embed); $("#player").innerHTML = url ? `<iframe src="${esc(url)}" class="w-full rounded-2xl" style="height:340px" allowfullscreen referrerpolicy="no-referrer" sandbox="allow-scripts allow-same-origin allow-presentation"></iframe><a class="text-primary text-sm font-bold" href="${esc(url)}" target="_blank" rel="noopener noreferrer">Mở ở tab mới</a>` : "Nguồn phát không hợp lệ."; };
    }
  } catch (e) { body.innerHTML = `<p class="text-red-600 p-6">${esc(e.message)}</p>`; }
}
function closeModal() { $("#modal").classList.add("hidden"); $("#modal").classList.remove("flex"); $("#modal-body").innerHTML = ""; }
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

function avatarHtml(user) {
  const url = user?.avatar_url || "";
  if (url && (/^https?:\/\//i.test(url) || url.startsWith("data:image/"))) {
    return `<img src="${esc(url)}" alt="" class="w-9 h-9 rounded-full object-cover border-2 border-primary/50" />`;
  }
  const ch = (user?.display_name || "U").trim().charAt(0).toUpperCase();
  return `<span class="w-9 h-9 rounded-full bg-gradient-to-br from-blue-600 to-indigo-500 text-white font-bold flex items-center justify-center text-sm border-2 border-white shadow">${esc(ch)}</span>`;
}

function renderAuthBar() {
  const bar = $("#auth-bar");
  const enrichBtn = $("#btn-enrich");
  if (enrichBtn) enrichBtn.classList.toggle("hidden", state.user?.role !== "admin");
  if (!state.user) {
    bar.innerHTML = `<div class="flex items-center gap-2">
      <a href="/login" class="btn-glow bg-primary text-white text-sm font-bold px-4 py-2 rounded-xl border border-primary">Đăng nhập</a>
      <a href="/register" class="btn-glow bg-white text-slate-800 hover:text-primary hover:border-primary text-sm font-bold px-4 py-2 rounded-xl border border-slate-300">Đăng ký</a>
    </div>`;
  } else {
    bar.innerHTML = `<a href="/settings" title="Cài đặt tài khoản" class="btn-glow inline-flex items-center gap-2.5 bg-white border border-slate-300 hover:border-primary pl-1.5 pr-3.5 py-1 rounded-full text-sm font-bold text-slate-800">
      ${avatarHtml(state.user)}<span class="max-w-[130px] truncate">${esc(state.user.display_name)}</span></a>`;
  }
}

async function init() {
  try {
    const [info, me, cfg] = await Promise.all([api("/api/info"), api("/api/auth/me"), api("/api/auth/config")]);
    state.info = info; state.user = me.user; state.authConfig = cfg;
    if (me.ratings) state.ratings = Object.fromEntries(Object.entries(me.ratings).map(([k, v]) => [+k, v]));
    renderAuthBar();
    $("#genre").insertAdjacentHTML("beforeend", state.info.genres.map((g) => `<option>${esc(g)}</option>`).join(""));
    $("#s-method").innerHTML = state.info.methods.map((m) => `<option>${m}</option>`).join("");
    $("#s-method").value = state.info.methods.includes("MF") ? "MF" : state.info.methods[0];
    $("#stats").innerHTML = [["Người dùng", state.info.users], ["Phim", state.info.movies], ["Lượt đánh giá", state.info.ratings.toLocaleString("vi-VN")]]
      .map(([l, v]) => `<div class="bg-white border border-slate-300 rounded-3xl p-5 shadow-xl shadow-black/5"><div class="text-3xl font-black text-primary">${v}</div><div class="text-sm text-slate-600">${l} trong dữ liệu</div></div>`).join("");
    const u = await api("/api/users");
    $("#s-user").innerHTML = u.users.map((x) => `<option>${x}</option>`).join("");
    $("#s-help").textContent = HELP[$("#s-method").value];
    $("#s-method").onchange = () => ($("#s-help").textContent = HELP[$("#s-method").value]);
  } catch (e) { $("#stats").innerHTML = `<p class="col-span-3 text-red-600">Không kết nối được máy chủ: ${esc(e.message)}</p>`; }
  let t; $("#q").oninput = () => { clearTimeout(t); t = setTimeout(() => loadMovies(true), 300); };
  $("#genre").onchange = () => loadMovies(true);
  updateCount(); loadMovies(true); show("home");
}
init();
