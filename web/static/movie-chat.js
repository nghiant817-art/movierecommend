const chatLauncher = $("#movie-chat-launch");
const chatDialog = $("#movie-chat");
const chatForm = $("#movie-chat-form");
const chatInput = $("#movie-chat-input");
const chatStatus = $("#movie-chat-status");
const chatMessages = $("#movie-chat-messages");
const chatStream = $(".movie-chat-stream");
const chatSend = chatForm.querySelector("button");
const chatHistory = [];
const recentChatMovies = [];

function appendChatMessage(role, content) {
  const message = document.createElement("p");
  message.className = "movie-chat-message";
  message.dataset.role = role;
  message.textContent = content;
  chatMessages.append(message);
  return message;
}

function appendChatMovies(items) {
  if (!items.length) return;
  const list = document.createElement("div");
  list.className = "movie-chat-results";
  for (const film of items) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "movie-chat-result";
    const image = watchImage(film.poster);
    if (image) button.append(image);
    const copy = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = film.title;
    const year = document.createElement("small");
    year.textContent = [film.year, film.original_title !== film.title ? film.original_title : ""].filter(Boolean).join(" · ");
    copy.append(title, year);
    button.append(copy);
    button.onclick = () => {
      chatDialog.close();
      openLibraryMovie(film.key);
    };
    list.append(button);
  }
  chatMessages.append(list);
}

async function sendChatMessage(value) {
  const message = value.trim();
  if (!message || chatSend.disabled) return;
  const entry = appendChatMessage("user", message);
  $("#movie-chat-suggestions").hidden = true;
  chatInput.value = "";
  chatSend.disabled = true;
  chatStatus.textContent = "Đang tìm câu trả lời…";
  chatStream.scrollTop = chatStream.scrollHeight;
  try {
    const response = await api("/api/movie-chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: chatHistory.slice(-10), recent_keys: recentChatMovies.slice(-25) }),
    });
    appendChatMessage("assistant", response.reply);
    appendChatMovies(response.items);
    chatHistory.push({ role: "user", content: message });
    // Carry suggestions into the next turn without forwarding account ratings.
    if (["ask", "answer", "recommend"].includes(response.kind)) {
      const names = response.items.map(film => film.title).join(", ");
      const context = names ? `${response.reply.slice(0, 640)}\nPhim vừa gợi ý: ${names}` : response.reply;
      chatHistory.push({ role: "assistant", content: context.slice(0, 1100) });
      recentChatMovies.push(...response.items.map(film => film.key));
    }
    if (chatHistory.length > 10) chatHistory.splice(0, chatHistory.length - 10);
    if (recentChatMovies.length > 25) recentChatMovies.splice(0, recentChatMovies.length - 25);
    const status = [];
    if (response.grounded) status.push("Thông tin từ thư viện CineMatch");
    if (response.fallback) status.push("Chế độ dự phòng của CineMatch");
    if (response.method && response.items.length) status.push(response.method);
    chatStatus.textContent = status.join(" · ");
  } catch (error) {
    entry.remove();
    if (!chatInput.value) chatInput.value = message;
    if (error.status === 401) {
      chatDialog.close();
      handleSignInError(error, "chat");
    }
    chatStatus.textContent = error.message;
  } finally {
    chatSend.disabled = false;
    chatStream.scrollTop = chatStream.scrollHeight;
  }
}

chatLauncher.onclick = async () => {
  if (!(await requireSignedIn("chat")) || chatDialog.open) return;
  chatDialog.showModal();
  chatLauncher.setAttribute("aria-expanded", "true");
};
$("#movie-chat-close").onclick = () => chatDialog.close();
chatDialog.addEventListener("close", () => { chatLauncher.setAttribute("aria-expanded", "false"); });
chatForm.onsubmit = (event) => {
  event.preventDefault();
  sendChatMessage(chatInput.value);
};
for (const button of document.querySelectorAll("[data-chat-prompt]")) {
  button.onclick = () => sendChatMessage(button.dataset.chatPrompt);
}
