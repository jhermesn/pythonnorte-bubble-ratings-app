(() => {
  "use strict";

  const NAME_STORAGE_KEY = "pythonnorte_commenter_name";
  const RECONNECT_BASE_DELAY_MS = 1000;
  const RECONNECT_MAX_DELAY_MS = 15000;

  const httpApiUrl = window.APP_CONFIG.HTTP_API_URL.replace(/\/$/, "");
  const wsApiUrl = window.APP_CONFIG.WS_API_URL;

  const commentsList = document.getElementById("comments-list");
  const emptyState = document.getElementById("comments-empty-state");
  const loadingState = document.getElementById("comments-loading-state");

  const modalOverlay = document.getElementById("modal-overlay");
  const openModalBtn = document.getElementById("open-modal-btn");
  const closeModalBtn = document.getElementById("close-modal-btn");
  const cancelModalBtn = document.getElementById("cancel-modal-btn");
  const commentForm = document.getElementById("comment-form");
  const nameInput = document.getElementById("name-input");
  const textInput = document.getElementById("text-input");
  const starButtons = Array.from(document.querySelectorAll(".star"));
  const submitBtn = document.getElementById("submit-btn");
  const nameError = document.getElementById("name-error");
  const starsError = document.getElementById("stars-error");
  const textError = document.getElementById("text-error");
  const formError = document.getElementById("form-error");

  const renderedCommentIds = new Set();
  let selectedStars = 0;

  function formatTime(isoTimestamp) {
    try {
      const date = new Date(isoTimestamp);
      return date.toLocaleString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return "";
    }
  }

  function buildBubble(comment) {
    const li = document.createElement("li");
    li.className = "comment-bubble";
    li.dataset.commentId = comment.comment_id;

    const header = document.createElement("div");
    header.className = "comment-bubble-header";

    const name = document.createElement("span");
    name.className = "comment-bubble-name";
    name.textContent = comment.name;

    const stars = document.createElement("span");
    stars.className = "comment-bubble-stars";
    stars.textContent = "★".repeat(comment.stars) + "☆".repeat(5 - comment.stars);

    header.appendChild(name);
    header.appendChild(stars);

    const text = document.createElement("p");
    text.className = "comment-bubble-text";
    text.textContent = comment.text;

    const time = document.createElement("time");
    time.className = "comment-bubble-time";
    time.textContent = formatTime(comment.created_at);

    li.appendChild(header);
    li.appendChild(text);
    li.appendChild(time);

    return li;
  }

  function appendComment(comment) {
    if (renderedCommentIds.has(comment.comment_id)) {
      return;
    }
    renderedCommentIds.add(comment.comment_id);
    commentsList.appendChild(buildBubble(comment));
  }

  function updateEmptyState() {
    emptyState.hidden = commentsList.children.length > 0;
  }

  async function loadComments() {
    try {
      const response = await fetch(`${httpApiUrl}/comments`);
      if (!response.ok) {
        throw new Error(`unexpected status ${response.status}`);
      }
      const data = await response.json();
      for (const comment of data.comments || []) {
        appendComment(comment);
      }
    } catch {
      emptyState.textContent = "Não foi possível carregar os comentários. Tente recarregar a página.";
      emptyState.hidden = false;
    } finally {
      loadingState.hidden = true;
      updateEmptyState();
    }
  }

  let reconnectDelayMs = RECONNECT_BASE_DELAY_MS;
  let socket = null;

  function connectWebSocket() {
    socket = new WebSocket(wsApiUrl);

    socket.addEventListener("open", () => {
      reconnectDelayMs = RECONNECT_BASE_DELAY_MS;
    });

    socket.addEventListener("message", (event) => {
      try {
        const message = JSON.parse(event.data);
        if (message.type === "comment_created" && message.comment) {
          appendComment(message.comment);
          updateEmptyState();
        }
      } catch {
        // Ignore malformed messages instead of crashing the whole page.
      }
    });

    socket.addEventListener("close", scheduleReconnect);
    socket.addEventListener("error", () => socket.close());
  }

  function scheduleReconnect() {
    setTimeout(connectWebSocket, reconnectDelayMs);
    reconnectDelayMs = Math.min(reconnectDelayMs * 2, RECONNECT_MAX_DELAY_MS);
  }

  function openModal() {
    nameInput.value = localStorage.getItem(NAME_STORAGE_KEY) || "";
    modalOverlay.hidden = false;
    (nameInput.value ? textInput : nameInput).focus();
  }

  function closeModal() {
    modalOverlay.hidden = true;
    resetForm();
  }

  function resetForm() {
    commentForm.reset();
    setSelectedStars(0);
    clearErrors();
  }

  function clearErrors() {
    for (const el of [nameError, starsError, textError, formError]) {
      el.hidden = true;
      el.textContent = "";
    }
  }

  function showError(el, message) {
    el.textContent = message;
    el.hidden = false;
  }

  function validateRequiredField(value, maxLength, el, requiredMsg, maxLengthMsg) {
    if (!value.trim()) {
      showError(el, requiredMsg);
      return false;
    }
    if (value.length > maxLength) {
      showError(el, maxLengthMsg);
      return false;
    }
    return true;
  }

  function setSelectedStars(value) {
    selectedStars = value;
    starButtons.forEach((btn) => {
      const isFilled = Number(btn.dataset.value) <= value;
      btn.classList.toggle("is-filled", isFilled);
      btn.setAttribute("aria-checked", String(Number(btn.dataset.value) === value));
    });
  }

  starButtons.forEach((btn) => {
    btn.addEventListener("click", () => setSelectedStars(Number(btn.dataset.value)));
  });

  openModalBtn.addEventListener("click", openModal);
  closeModalBtn.addEventListener("click", closeModal);
  cancelModalBtn.addEventListener("click", closeModal);
  modalOverlay.addEventListener("click", (event) => {
    if (event.target === modalOverlay) {
      closeModal();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !modalOverlay.hidden) {
      closeModal();
    }
  });

  function validateClientSide(name, stars, text) {
    clearErrors();

    const nameValid = validateRequiredField(
      name,
      80,
      nameError,
      "Nome é obrigatório.",
      "Nome deve ter no máximo 80 caracteres."
    );

    const starsValid = stars >= 1 && stars <= 5;
    if (!starsValid) {
      showError(starsError, "Escolha de 1 a 5 estrelas.");
    }

    const textValid = validateRequiredField(
      text,
      500,
      textError,
      "Escreva um comentário.",
      "Comentário deve ter no máximo 500 caracteres."
    );

    return nameValid && starsValid && textValid;
  }

  commentForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const name = nameInput.value;
    const text = textInput.value;

    if (!validateClientSide(name, selectedStars, text)) {
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Enviando…";

    try {
      const response = await fetch(`${httpApiUrl}/comments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.trim(), stars: selectedStars, text: text.trim() }),
      });

      if (!response.ok) {
        const problem = await response.json().catch(() => ({}));
        showError(
          formError,
          (problem.errors && problem.errors.join(" ")) ||
            "Não foi possível enviar seu comentário. Tente novamente."
        );
        return;
      }

      const createdComment = await response.json();
      localStorage.setItem(NAME_STORAGE_KEY, name.trim());
      appendComment(createdComment);
      updateEmptyState();
      closeModal();
    } catch {
      showError(formError, "Falha de conexão. Verifique sua internet e tente novamente.");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Enviar";
    }
  });

  loadComments();
  connectWebSocket();
})();
