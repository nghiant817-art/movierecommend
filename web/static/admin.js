const find = (id) => document.getElementById(id);
let films = [];
let adminLimit = 24;

async function adminApi(path, method = "GET", payload) {
  const response = await fetch(path, {
    method, ...(payload === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }),
  });
  if (response.status === 401) location.assign("/login");
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Không thực hiện được thao tác.");
  return data;
}

function adminCard(movie) {
  const item = document.createElement("li");
  item.innerHTML = '<div><strong></strong><small></small></div><div class="admin-toggles"><button type="button"></button><button type="button"></button></div>';
  item.querySelector("strong").textContent = movie.title;
  item.querySelector("small").textContent = [movie.original_title, movie.year,
    movie.movielens_id == null ? "Chưa liên kết MovieLens" : `MovieLens #${movie.movielens_id}`,
    movie.hidden ? "Đang ẩn" : "Đang hiển thị"].filter(Boolean).join(" · ");
  const [feature, visibility] = item.querySelectorAll("button");
  feature.textContent = movie.featured ? "Bỏ nổi bật" : "Đặt nổi bật";
  visibility.textContent = movie.hidden ? "Hiện phim" : "Ẩn phim";
  async function update(changes) {
    feature.disabled = visibility.disabled = true;
    try {
      await adminApi("/api/admin/catalog/" + encodeURIComponent(movie.key), "PUT", { featured: movie.featured, hidden: movie.hidden, ...changes });
      Object.assign(movie, changes);
      renderAdmin();
      find("admin-catalog-status").textContent = `Đã cập nhật ${movie.title}.`;
    } catch (error) {
      find("admin-catalog-status").textContent = error.message;
    } finally {
      feature.disabled = visibility.disabled = false;
    }
  }
  feature.onclick = () => update({ featured: !movie.featured });
  visibility.onclick = () => update({ hidden: !movie.hidden });
  return item;
}

function renderAdmin() {
  const q = find("admin-search").value.trim().toLocaleLowerCase("vi");
  const filtered = films.filter((m) => `${m.title} ${m.original_title || ""}`.toLocaleLowerCase("vi").includes(q));
  const visible = films.filter((m) => !m.hidden);
  find("admin-stats").textContent = `${visible.length} đang hiển thị · ${films.length - visible.length} đang ẩn · ${visible.filter((m) => m.featured).length} nổi bật`;
  find("admin-catalog").replaceChildren(...filtered.slice(0, adminLimit).map(adminCard));
  find("admin-more").hidden = filtered.length <= adminLimit;
}

async function loadAdmin() {
  const data = await adminApi("/api/admin/catalog");
  films = data.items;
  renderAdmin();
}

find("admin-search").oninput = () => { adminLimit = 24; renderAdmin(); };
find("admin-more").onclick = () => { adminLimit += 24; renderAdmin(); };
find("admin-import").onsubmit = async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  const status = find("admin-import-status");
  button.disabled = true;
  try {
    let payload;
    try { payload = JSON.parse(find("admin-payload").value); }
    catch { throw new Error("JSON chưa hợp lệ."); }
    const id = find("admin-movielens").value;
    const query = id ? "?" + new URLSearchParams({ movielens_id: id }) : "";
    const movie = await adminApi("/api/admin/catalog" + query, "POST", payload);
    find("admin-payload").value = "";
    find("admin-movielens").value = "";
    status.textContent = movie.movielens_id == null ? `Đã lưu ${movie.title}. Chưa ghép được với MovieLens.` :
      `Đã lưu ${movie.title} và liên kết MovieLens #${movie.movielens_id}.`;
    await loadAdmin();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
};

let syncTimer;
const syncStatus = find("admin-sync-status");
const syncLimit = find("admin-sync-limit");
const syncButton = find("admin-sync");
const syncRefresh = find("admin-sync-refresh");

async function monitorSync(data) {
  clearTimeout(syncTimer);
  syncRefresh.hidden = true;
  syncButton.disabled = syncLimit.disabled = data.running || !data.enabled;
  for (const key of ["checked", "skipped", "unmatched", "failed"]) {
    find(`admin-sync-${key}`).textContent = data[key];
  }
  const progress = find("admin-sync-progress");
  progress.max = data.requested || 1;
  progress.value = data.saved;
  find("admin-sync-target").textContent = data.requested ? `${data.saved} / ${data.requested} phim mới` : "—";

  const messages = {
    completed: "Đã thêm đủ số phim yêu cầu.",
    exhausted: "Đã hết ứng viên có thể kiểm tra trong lượt này.",
    errors: "Đã dừng do gặp nhiều lỗi. Bạn có thể thử lại sau.",
  };
  syncStatus.textContent = data.running ? (data.current ? `Đang tìm ${data.current}…` : "Đang tìm phim chưa liên kết…") :
    !data.enabled ? "Đồng bộ VSMOV đang tắt." : messages[data.stop_reason] || "Sẵn sàng đồng bộ.";
  if (data.running) syncTimer = setTimeout(refreshSync, 1800);
  else if (data.saved) await loadAdmin().catch((error) => { find("admin-catalog-status").textContent = error.message; });
}

function showSyncError(error) {
  syncStatus.textContent = error.message;
  syncRefresh.hidden = false;
}

async function refreshSync() {
  try { await monitorSync(await adminApi("/api/enrich/status")); }
  catch (error) { showSyncError(error); }
}

syncRefresh.onclick = refreshSync;
find("admin-sync-form").onsubmit = async (event) => {
  event.preventDefault();
  clearTimeout(syncTimer);
  syncButton.disabled = syncLimit.disabled = true;
  syncStatus.textContent = "Đang khởi động đồng bộ…";
  try {
    const query = new URLSearchParams({ limit: syncLimit.value });
    await monitorSync(await adminApi("/api/enrich?" + query, "POST"));
  } catch (error) {
    syncButton.disabled = syncLimit.disabled = false;
    showSyncError(error);
  }
};
refreshSync();
loadAdmin().catch((error) => { find("admin-catalog-status").textContent = error.message; });

async function loadFeedback(kind, emptyMessage, headingFor, subtitleFor) {
  const status = find(`admin-${kind}-status`);
  try {
    const { items } = await adminApi(`/api/admin/movie-${kind}s`);
    const format = new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short" });
    find(`admin-${kind}s-list`).replaceChildren(...items.map((entry) => {
      const row = document.createElement("li");
      const heading = document.createElement("strong");
      heading.textContent = headingFor(entry);
      const info = document.createElement("small");
      info.textContent = [subtitleFor(entry), format.format(entry.created * 1000)].filter(Boolean).join(" · ");
      row.append(heading, info);
      if (entry.details) {
        const details = document.createElement("p");
        details.textContent = entry.details;
        row.append(details);
      }
      return row;
    }));
    status.textContent = items.length ? "" : emptyMessage;
  } catch (error) {
    status.textContent = error.message;
  }
}
loadFeedback("report", "Chưa có báo lỗi.", (report) => report.movie_title || "Báo lỗi từ cuối trang", (report) => report.category);
loadFeedback("request", "Chưa có yêu cầu phim.", (request) => request.title, (request) => request.year);
