const watchState = {
  request: null, offset: 0, total: 0, personalVersion: 0, personalRequest: null,
  savedKeys: null, pendingSaves: new Set(), historyQueue: Promise.resolve(),
};
const watchForm = $("#watch-filter");
const watchMenuQuery = $("#watch-menu-query");

function watchUrl(value, externalOnly = false) {
  try {
    const url = new URL(value);
    if (!["https:", "http:"].includes(url.protocol) || url.username || url.password || (externalOnly && url.origin === location.origin)) return "";
    return url.href;
  } catch {
    return "";
  }
}

function watchMeta(movie) {
  return [movie.type === "series" ? "Phim bộ" : movie.type === "single" ? "Phim lẻ" : "", movie.year, movie.language].filter(Boolean).join(" · ");
}

function watchImage(value, className, eager = false) {
  const url = watchUrl(value);
  if (!url) return null;
  const img = document.createElement("img");
  img.src = url;
  img.alt = "";
  if (className) img.className = className;
  img.loading = eager ? "eager" : "lazy";
  img.referrerPolicy = "no-referrer";
  img.addEventListener("error", () => img.remove(), { once: true });
  return img;
}

function watchCard(movie, resume = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "watch-card";
  button.dataset.movieKey = movie.key;
  const hue = [...movie.key].reduce((value, char) => (value * 31 + char.codePointAt(0)) % 360, 0);
  const meta = movie.id == null ? watchMeta(movie) : [movie.year, movie.genres.slice(0, 2).join(", ")].filter(Boolean).join(" · ");
  button.innerHTML = `<div class="watch-cover" style="--poster-hue:${hue}"><span class="watch-cover-art" aria-hidden="true"></span><small>${esc(
    resume ? movie.last_episode : movie.watchable ? movie.episode_label || "Có nguồn phát" : movie.has_trailer ? "Trailer" : "Thông tin"
  )}</small>${movie.watchable ? '<span class="watch-play" aria-hidden="true"></span>' : ""}</div><div class="watch-card-copy"><strong>${esc(movie.title)}</strong><span>${esc(meta)}</span></div>`;
  const image = watchImage(movie.poster);
  const cover = button.querySelector(".watch-cover");
  if (image) cover.querySelector("small").before(image);
  if (movie.quality) {
    const quality = document.createElement("span");
    quality.className = "watch-quality";
    quality.textContent = movie.quality;
    cover.append(quality);
  }
  button.onclick = (event) => {
    const playNow = Boolean(event.target.closest(".watch-play"));
    if (movie.id == null) openLibraryMovie(movie.key, resume ? movie : null, playNow);
    else openMovie(movie.id, playNow);
  };
  return button;
}

function installRailArrows(rail) {
  const frame = document.createElement("div");
  frame.className = "watch-rail-frame";
  rail.before(frame);
  frame.append(rail);

  const makeArrow = (direction, label, sign) => {
    const arrow = document.createElement("button");
    arrow.type = "button";
    arrow.className = "watch-arrow";
    arrow.dataset.direction = direction;
    arrow.setAttribute("aria-label", label);
    arrow.setAttribute("aria-controls", rail.id);
    arrow.hidden = true;
    arrow.onclick = () => rail.scrollBy({
      left: sign * rail.clientWidth * .88,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
    frame.append(arrow);
    return arrow;
  };
  const prev = makeArrow("prev", "Cuộn về các phim trước", -1);
  const next = makeArrow("next", "Cuộn sang các phim sau", 1);
  const update = () => {
    const max = rail.scrollWidth - rail.clientWidth;
    const tolerance = 4;
    const scrollable = rail.clientWidth > 0 && max > tolerance;
    prev.hidden = !scrollable || rail.scrollLeft <= tolerance;
    next.hidden = !scrollable || max - rail.scrollLeft <= tolerance;
    const active = document.activeElement;
    if ((active === prev || active === next) && active.hidden) {
      const other = active === prev ? next : prev;
      if (!other.hidden) other.focus({ preventScroll: true });
    }
  };
  rail.addEventListener("scroll", update, { passive: true });
  new ResizeObserver(update).observe(rail);
  new MutationObserver(update).observe(rail, { childList: true });
}

const watchMoreOptions = {
  featured: ["Toàn bộ thư viện", () => browseWatchKind()],
  series: ["Danh sách phim bộ", () => browseWatchKind("series")],
  singles: ["Danh sách phim lẻ", () => browseWatchKind("single")],
  recent: ["Lịch sử xem", () => toggleWatchHistory(true)],
  saved: ["Phim bạn đã lưu", () => {
    show("saved");
    $("#saved-title").focus({ preventScroll: true });
  }],
};

function watchMoreCard(id) {
  const [subtitle, onClick] = watchMoreOptions[id];
  const button = document.createElement("button");
  button.type = "button";
  button.className = "watch-card watch-more-card";
  button.innerHTML = `<span class="watch-more-symbol" aria-hidden="true">+</span><strong>Xem thêm phim</strong><small>${esc(subtitle)}</small>`;
  button.onclick = onClick;
  if (id === "recent") {
    button.setAttribute("aria-controls", "watch-recent-all");
    button.setAttribute("aria-expanded", String(!$("#watch-recent-all").hidden));
  }
  return button;
}

function watchRail(id, movies, resume = false) {
  const section = $(`#watch-${id}-section`);
  if (id !== "saved") section.hidden = !movies.length;
  const cards = movies.map((movie) => watchCard(movie, resume));
  if (cards.length) cards.push(watchMoreCard(id));
  $(`#watch-${id}`).replaceChildren(...cards);
}

function toggleWatchHistory(open) {
  const panel = $("#watch-recent-all");
  const trigger = $("#watch-recent .watch-more-card");
  panel.hidden = !open;
  trigger?.setAttribute("aria-expanded", String(open));
  if (open) {
    $("#watch-history-title").focus({ preventScroll: true });
    panel.scrollIntoView({ block: "start" });
  } else {
    trigger?.focus();
  }
}

function watchOptions(name, values) {
  const select = watchForm.elements[name];
  const value = select.value;
  select.replaceChildren(new Option("Tất cả", ""), ...values.map((v) => new Option(v, v)));
  select.value = values.some((v) => String(v) === value) ? value : "";
}

function syncWatchMenu() {
  const { kind, genre, q } = watchForm.elements;
  if (watchMenuQuery.value !== q.value) watchMenuQuery.value = q.value;
  $("#watch-menu-genre").value = genre.value;
  const filtered = [...new FormData(watchForm)].some(([key, value]) => key === "sort" ? value !== "latest" : Boolean(value));
  document.querySelectorAll("[data-watch-menu-kind]").forEach((button) => {
    const value = button.dataset.watchMenuKind;
    button.setAttribute("aria-pressed", String(value ? value === kind.value : !filtered));
  });
  $("#watch-menu-quick").querySelectorAll("button").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.genre === genre.value));
  });
}

function applyWatchMenu(field, value) {
  clearTimeout(watchSearchTimer);
  if (field) watchForm.elements[field].value = value;
  else watchForm.reset();
  queryWatch();
  $("#watch-browse").scrollIntoView({ block: "start", behavior: "smooth" });
}

function browseWatchKind(kind) {
  if (kind) watchForm.reset();
  applyWatchMenu(kind ? "kind" : null, kind);
  $("#watch-browse-title").focus({ preventScroll: true });
}

let watchMenuGenres;
function updateWatchMenuGenres(genres) {
  const signature = JSON.stringify(genres);
  if (signature === watchMenuGenres) return;
  watchMenuGenres = signature;
  const genreMenu = $("#watch-menu-genre");
  genreMenu.replaceChildren(new Option("Thể loại ▾", ""), ...genres.map((genre) => new Option(genre, genre)));
  genreMenu.disabled = !genres.length;
  const preferred = ["Hành Động", "Tình Cảm", "Hài Hước", "Kinh Dị", "Hoạt Hình", "Viễn Tưởng"];
  const byName = new Map(genres.map((genre) => [genre.toLocaleLowerCase("vi"), genre]));
  const quickGenres = [...new Set([...preferred.map((genre) => byName.get(genre.toLocaleLowerCase("vi"))).filter(Boolean), ...genres])].slice(0, 6);
  $("#watch-menu-quick").replaceChildren(...quickGenres.map((genre) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.genre = genre;
    button.textContent = genre;
    button.onclick = () => applyWatchMenu("genre", watchForm.elements.genre.value === genre ? "" : genre);
    return button;
  }));
}

function renderWatchDiscovery(data) {
  for (const [name, source] of [["genre", "genres"], ["country", "countries"], ["year", "years"]]) {
    watchOptions(name, data[source]);
  }
  updateWatchMenuGenres(data.genres);
  syncWatchMenu();
  $("#watch-library-count").textContent = `${data.library_count.toLocaleString("vi-VN")} phim trong thư viện`;
  for (const rail of ["featured", "series", "singles"]) watchRail(rail, data[rail]);
  const film = data.featured[0];
  const hero = $("#watch-hero");
  hero.querySelector("img")?.remove();
  $("#watch-title").textContent = film?.title || "Khám phá phim";
  $("#watch-intro").textContent = film ? watchMeta(film) : "Tìm phim lẻ, phim bộ và trailer trong thư viện.";
  const open = $("#watch-hero-open");
  open.hidden = !film;
  if (film) {
    open.textContent = film.watchable ? "Mở phim" : "Xem chi tiết";
    open.onclick = () => openLibraryMovie(film.key);
    const image = watchImage(film.backdrop, "", true);
    if (image) hero.prepend(image);
  }
  $("#watch-popular-section").hidden = !data.popular.length;
  $("#watch-popular").replaceChildren(...data.popular.map((movie, index) => {
    const li = document.createElement("li");
    li.innerHTML = `<button type="button" class="watch-rank-button"><b>${index + 1}</b>
      <span><strong>${esc(movie.title)}</strong><small>${movie.tmdb_votes.toLocaleString("vi-VN")} lượt chấm</small></span></button>`;
    li.firstElementChild.onclick = () => openLibraryMovie(movie.key);
    return li;
  }));
}

async function queryWatch(append = false) {
  if (append && watchState.request) return;
  syncWatchMenu();
  watchState.request?.abort();
  const request = new AbortController();
  watchState.request = request;
  const grid = $("#watch-grid");
  const more = $("#watch-more");
  const offset = append ? watchState.offset : 0;
  const query = new URLSearchParams(new FormData(watchForm));
  for (const [key, value] of [...query]) if (!value || key === "available") query.delete(key);
  if (watchForm.elements.available.checked) query.set("available", "true");
  query.set("offset", offset);
  query.set("with_poster", "true");
  more.disabled = true;
  if (!append) {
    delete grid.dataset.done;
    grid.replaceChildren();
    more.hidden = true;
  }
  showLoadStatus("#watch-status", "Đang tải thư viện…");
  try {
    const data = await api("/api/watchable?" + query, { signal: request.signal });
    if (request.signal.aborted) return;
    if (!append) renderWatchDiscovery(data);
    grid.append(...data.items.map((m) => watchCard(m)));
    watchState.offset = offset + data.items.length;
    watchState.total = data.total;
    more.hidden = watchState.offset >= data.total;
    grid.dataset.done = "1";
    $("#watch-result-count").textContent = `${data.total.toLocaleString("vi-VN")} phim`;
    showLoadStatus("#watch-status", data.total ? "" : "Không có phim phù hợp. Hãy thử bỏ bớt bộ lọc.");
  } catch (error) {
    if (!request.signal.aborted) showLoadStatus("#watch-status", `Không tải được thư viện. ${error.message}`, () => queryWatch(append));
  } finally {
    if (watchState.request === request) {
      watchState.request = null;
      more.disabled = false;
    }
  }
}

function refreshWatchPersonal(force = false) {
  $("#watch-saved-section").hidden = !state.user;
  $("#saved-login").hidden = Boolean(state.user);
  if (!state.user) {
    $("#saved-status").textContent = "Danh sách được lưu theo tài khoản CineMatch.";
    return;
  }
  if (!force && watchState.personalRequest) return watchState.personalRequest;
  const version = ++watchState.personalVersion;
  if (!watchState.savedKeys) $("#saved-status").textContent = "Đang tải phim đã lưu…";
  watchState.personalRequest = fetchWatchPersonal(version);
  return watchState.personalRequest;
}

async function fetchWatchPersonal(version) {
  try {
    const personal = await api("/api/my-library");
    if (version !== watchState.personalVersion) return;
    watchState.savedKeys = new Set(personal.saved.map(savedMovieKey));
    paintSaveButtons();
    watchRail("recent", personal.recent.slice(0, 8), true);
    $("#watch-history-grid").replaceChildren(...personal.recent.map((movie) => watchCard(movie, true)));
    watchRail("saved", personal.saved.slice(0, 8));
    $("#saved-grid").replaceChildren(...personal.saved.map((movie) => watchCard(movie)));
    const message = personal.saved.length ? "" : "Phim bạn lưu sẽ xuất hiện ở đây.";
    for (const id of ["#watch-saved-status", "#saved-status"]) showLoadStatus(id, message);
  } catch (error) {
    if (version !== watchState.personalVersion) return;
    for (const id of ["#watch-saved-status", "#saved-status"]) {
      showLoadStatus(id, error.message, () => refreshWatchPersonal());
    }
  } finally {
    if (version === watchState.personalVersion) watchState.personalRequest = null;
  }
}

function loadWatch(force = false) {
  if (force || (!$("#watch-grid").dataset.done && !watchState.request)) queryWatch();
  refreshWatchPersonal();
}

async function openLibraryMovie(key, resume, playNow = false) {
  if (!(await requireSignedIn("movie"))) return;
  const request = beginMovieDetail();
  try {
    const movie = await api("/api/library/" + encodeURIComponent(key));
    if (request !== detailRequest) return;
    const player = movie.servers.length ? `<div class="movie-detail-controls"><label>Nguồn phát<select id="watch-server"></select></label></div>
      <div id="watch-episodes" class="movie-detail-episodes" role="group" aria-label="Tập phim"></div>
      <div id="watch-screen" class="movie-detail-screen"></div><p class="movie-detail-status">Video do nguồn bên ngoài cung cấp.</p>` :
      "<p>Phim này chưa có nguồn phát.</p>";
    renderMovieDetail({
      title: movie.title, original: movie.original_title, poster: movie.poster, trailer: movie.trailer,
      meta: [watchMeta(movie), movie.duration, movie.quality].filter(Boolean).join(" · "),
      genres: movie.genres, content: movie.content,
      facts: [["Diễn viên", movie.cast.slice(0, 6).join(", ")], ["Quốc gia", movie.countries.join(", ")]],
      actions: saveMovieControl(savedMovieKey(movie), "movie-detail-action", "watch-save"),
      report: { catalog_key: movie.key },
      playback: `${player}<p id="watch-detail-status" class="movie-detail-status" role="status"></p>`,
    });
    if (movie.servers.length) bindEpisodes(movie, resume, request, playNow);
  } catch (error) {
    if (request === detailRequest && !handleSignInError(error, "movie")) renderMovieMessage("Không mở được phim", error.message);
  }
}

function savedMovieKey(movie) {
  return movie.movielens_id == null ? movie.key : `movielens:${movie.movielens_id}`;
}

function saveMovieControl(key, className, id) {
  if (!state.user) return `<a href="/login" class="${className}">Đăng nhập để lưu phim</a>`;
  const saved = watchState.savedKeys?.has(key) || false;
  return `<button type="button"${id ? ` id="${id}"` : ""} class="${className}" data-save-key="${esc(key)}"
    aria-pressed="${saved}"${watchState.pendingSaves.has(key) ? " disabled" : ""}>${saved ? "Bỏ lưu phim" : "Lưu phim"}</button>`;
}

function paintSaveButtons() {
  for (const button of document.querySelectorAll("[data-save-key]")) {
    const key = button.dataset.saveKey;
    const saved = watchState.savedKeys?.has(key) || false;
    button.textContent = saved ? "Bỏ lưu phim" : "Lưu phim";
    button.setAttribute("aria-pressed", String(saved));
    button.disabled = watchState.pendingSaves.has(key);
  }
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-save-key]");
  if (!button) return;
  const key = button.dataset.saveKey;
  if (watchState.pendingSaves.has(key)) return;
  const status = $(button.closest("#modal") ? "#watch-detail-status" : "#save-status");
  status.textContent = "";
  watchState.pendingSaves.add(key);
  paintSaveButtons();
  try {
    if (!watchState.savedKeys) await refreshWatchPersonal();
    if (!watchState.savedKeys) throw new Error("Chưa tải được danh sách phim đã lưu. Hãy thử lại.");
    const path = key.startsWith("movielens:") ? `movies/${key.slice("movielens:".length)}` : encodeURIComponent(key);
    const data = await api(`/api/my-library/${path}/saved`, {
      method: "PUT", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ saved: !watchState.savedKeys.has(key) }),
    });
    if (data.saved) watchState.savedKeys.add(key);
    else watchState.savedKeys.delete(key);
    paintSaveButtons();
    await refreshWatchPersonal(true);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    watchState.pendingSaves.delete(key);
    paintSaveButtons();
  }
});

function bindEpisodes(movie, resume, request, playNow) {
  const select = $("#watch-server");
  select.replaceChildren(...movie.servers.map((group, i) => new Option(group.server_name, i)));
  const previous = movie.servers.findIndex((group) => group.server_name === resume?.last_server);
  if (previous >= 0) select.value = String(previous);
  const list = $("#watch-episodes");
  const screen = $("#watch-screen");
  const status = $("#watch-detail-status");
  const play = async (server, episode, button) => {
    if (!setMovieSource(screen, episode.link_embed, `${movie.title} — ${episode.name}`)) return;
    status.textContent = "";
    list.querySelectorAll("button").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
    if (!state.user) return;
    const save = () => api(`/api/my-library/${encodeURIComponent(movie.key)}/episode`, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ server: server.server_name, episode: episode.name }),
    });
    const pending = watchState.historyQueue.then(save);
    watchState.historyQueue = pending.catch(() => {});
    try {
      await pending;
      refreshWatchPersonal(true);
    } catch (error) {
      if (request === detailRequest) status.textContent = `Chưa lưu được tập đã mở. ${error.message}`;
    }
  };
  const fill = () => {
    const server = movie.servers[Number(select.value)];
    list.replaceChildren(...server.server_data.map((episode) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = episode.name;
      if (previous >= 0 && server.server_name === resume?.last_server && episode.name === resume?.last_episode) button.textContent += " (đã mở)";
      button.setAttribute("aria-pressed", "false");
      button.onclick = () => play(server, episode, button);
      return button;
    }));
  };
  select.onchange = () => { screen.replaceChildren(); fill(); };
  fill();
  if (playNow) {
    const episodes = [...list.querySelectorAll("button")];
    const server = movie.servers[Number(select.value)];
    const index = previous >= 0 ? server.server_data.findIndex((episode) => episode.name === resume.last_episode) : -1;
    (episodes[index] || episodes[0])?.click();
  }
}

document.querySelectorAll(".watch-rail").forEach(installRailArrows);
watchForm.onsubmit = (event) => {
  event.preventDefault();
  clearTimeout(watchSearchTimer);
  queryWatch();
};
$("#watch-menu-search").onsubmit = (event) => {
  event.preventDefault();
  applyWatchMenu("q", watchMenuQuery.value);
};
let watchSearchTimer;
function scheduleWatchSearch(value) {
  watchForm.elements.q.value = value;
  syncWatchMenu();
  watchState.request?.abort();
  $("#watch-more").disabled = true;
  clearTimeout(watchSearchTimer);
  watchSearchTimer = setTimeout(() => queryWatch(), 250);
}
watchForm.elements.q.oninput = (event) => scheduleWatchSearch(event.target.value);
watchMenuQuery.oninput = (event) => scheduleWatchSearch(event.target.value);
watchForm.onchange = (event) => {
  if (event.target.name === "q") return;
  clearTimeout(watchSearchTimer);
  queryWatch();
};
$("#watch-more").onclick = () => queryWatch(true);
$("#watch-history-close").onclick = () => toggleWatchHistory(false);
$("#watch-menu-genre").onchange = (event) => applyWatchMenu("genre", event.target.value);
document.querySelectorAll("[data-watch-menu-kind]").forEach((button) => {
  button.onclick = () => {
    const kind = button.dataset.watchMenuKind;
    applyWatchMenu(kind ? "kind" : null, kind);
  };
});
document.querySelectorAll("[data-watch-kind]").forEach((button) => {
  button.onclick = () => browseWatchKind(button.dataset.watchKind);
});
