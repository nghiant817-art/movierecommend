const chatLauncher = $("#movie-chat-launch");
const chatDialog = $("#movie-chat");
const chatForm = $("#movie-chat-form");
const chatInput = $("#movie-chat-input");
const chatStatus = $("#movie-chat-status");
const chatMessages = $("#movie-chat-messages");
const chatStream = $(".movie-chat-stream");
const chatSend = chatForm.querySelector("button");
const chatHistory = [];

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
      body: JSON.stringify({ message, history: chatHistory.slice(-10) }),
    });
    appendChatMessage("assistant", response.reply);
    appendChatMovies(response.items);
    chatHistory.push({ role: "user", content: message });
    // Keep conversational context without sending private rating summaries back to Groq.
    if (["ask", "answer"].includes(response.kind)) {
      chatHistory.push({ role: "assistant", content: response.reply });
    }
    if (chatHistory.length > 10) chatHistory.splice(0, chatHistory.length - 10);
    chatStatus.textContent = response.kind === "synopsis" && response.items.length
      ? "Thông tin từ thư viện CineMatch"
      : response.source === "Groq" ? "" : "Trả lời từ CineMatch";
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
