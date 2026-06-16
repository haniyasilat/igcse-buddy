const STORAGE_KEY = "igcse-buddy-chats";

const $ = (sel) => document.querySelector(sel);
const chatList = $("#chat-list");
const messagesEl = $("#messages");
const welcomeEl = $("#welcome");
const composer = $("#composer");
const promptInput = $("#prompt-input");
const btnSend = $("#btn-send");
const btnNewChat = $("#btn-new-chat");
const modelSelect = $("#model-select");
const modelHint = $("#model-hint");
const statusLine = $("#status-line");
const studyInsightsEl = $("#study-insights");

let state = loadState();
let streaming = false;
let activeAbort = null;

function setComposerMode(isGenerating) {
  streaming = isGenerating;
  btnSend.disabled = false;
  btnSend.classList.toggle("btn-stop", isGenerating);
  btnSend.setAttribute("aria-label", isGenerating ? "Stop generating" : "Send");
  btnSend.innerHTML = isGenerating
    ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="1"/></svg>'
    : `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M12 19V5M5 12l7-7 7 7"/>
            </svg>`;
}

function stopGeneration() {
  if (activeAbort) activeAbort.abort();
}

const THINKING_PHRASES = [
  "Thinking",
  "Consulting the periodic table",
  "Balancing equations in my head",
  "Checking my revision notes",
  "Mixing the right reagents",
  "Counting electrons",
];

function createThinkingIndicator() {
  const wrap = document.createElement("div");
  wrap.className = "msg msg-assistant thinking-indicator";
  wrap.setAttribute("aria-live", "polite");
  wrap.setAttribute("aria-busy", "true");

  const bubble = document.createElement("div");
  bubble.className = "bubble thinking-bubble";

  const phraseEl = document.createElement("span");
  phraseEl.className = "thinking-phrase";
  phraseEl.textContent = THINKING_PHRASES[Math.floor(Math.random() * THINKING_PHRASES.length)];

  const dots = document.createElement("span");
  dots.className = "thinking-dots";
  dots.setAttribute("aria-hidden", "true");
  dots.innerHTML = "<span>.</span><span>.</span><span>.</span>";

  bubble.append(phraseEl, dots);
  wrap.appendChild(bubble);

  let idx = THINKING_PHRASES.indexOf(phraseEl.textContent);
  const timer = setInterval(() => {
    idx = (idx + 1) % THINKING_PHRASES.length;
    phraseEl.classList.add("is-fading");
    setTimeout(() => {
      phraseEl.textContent = THINKING_PHRASES[idx];
      phraseEl.classList.remove("is-fading");
    }, 280);
  }, 2800);

  wrap._stopThinking = () => clearInterval(timer);
  return wrap;
}

function removeThinkingIndicator(el) {
  if (el?._stopThinking) el._stopThinking();
  el?.remove();
}

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch (_) {}
  return {
    chats: [],
    activeId: null,
    modelId: null,
  };
}

function saveState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

function uid() {
  return crypto.randomUUID();
}

function activeChat() {
  return state.chats.find((c) => c.id === state.activeId) || null;
}

function chatTitle(chat) {
  const first = chat.messages.find((m) => m.role === "user");
  if (!first) return "New chat";
  const t = first.content.trim();
  return t.length > 36 ? t.slice(0, 36) + "…" : t;
}

function newChat() {
  const chat = { id: uid(), messages: [], createdAt: Date.now() };
  state.chats.unshift(chat);
  state.activeId = chat.id;
  saveState();
  render();
}

function selectChat(id) {
  state.activeId = id;
  saveState();
  render();
}

function renderSidebar() {
  chatList.innerHTML = "";
  state.chats.forEach((chat) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chat-item" + (chat.id === state.activeId ? " active" : "");
    btn.textContent = chatTitle(chat);
    btn.onclick = () => selectChat(chat.id);
    chatList.appendChild(btn);
  });
}

function renderSources(sources, confidence = "") {
  if (!sources?.length) return "";
  const pill = confidence
    ? `<div class="confidence-pill">confidence: ${escapeHtml(confidence)}</div>`
    : "";
  const items = sources
    .map((s) => {
      const when = [s.session, s.year].filter(Boolean).join(" ");
      const label = when ? `${s.file} (${when}) · p.${s.page}` : `${s.file} · p.${s.page}`;
      return `<li>${escapeHtml(label)}</li>`;
    })
    .join("");
  return `${pill}<details class="sources"><summary>Show sources</summary><ul>${items}</ul></details>`;
}

function plainTextAnswer(text) {
  if (!text) return "";
  let t = text.replace(/\\text\{([^}]*)\}/g, "$1");
  t = t.replace(/\$([^$]+)\$/g, "$1").replace(/\$/g, "");
  t = t.replace(/\\rightarrow/g, "→").replace(/\\leftarrow/g, "←");
  t = t.replace(/\^\{(\d+)([+-])\}/g, "$1$2");
  t = t.replace(/\\[a-zA-Z]+/g, "");
  t = t.replace(/[{}]/g, "");
  t = t.replace(/^\s*[\*•]\s+/gm, "- ");
  for (let i = 0; i < 5; i++) {
    t = t.replace(/\*\*([^*]+)\*\*/g, "$1");
    t = t.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, "$1");
    t = t.replace(/_([^_\n]+)_/g, "$1");
  }
  t = t.replace(/\*\*/g, "").replace(/\*/g, "");
  t = t.replace(/^#{1,6}\s+/gm, "");
  return t.replace(/\n{3,}/g, "\n\n").trim();
}

function escapeHtml(text) {
  const d = document.createElement("div");
  d.textContent = text;
  return d.innerHTML;
}

function renderMessages() {
  const chat = activeChat();
  messagesEl.innerHTML = "";

  if (!chat || !chat.messages.length) {
    messagesEl.appendChild(welcomeEl);
    welcomeEl.style.display = "block";
    return;
  }

  welcomeEl.style.display = "none";
  chat.messages.forEach((msg) => {
    const wrap = document.createElement("div");
    wrap.className = `msg msg-${msg.role}`;
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = plainTextAnswer(msg.content);
    wrap.appendChild(bubble);
    if (Array.isArray(msg.options) && msg.options.length) {
      const chips = document.createElement("div");
      chips.className = "option-chips";
      msg.options.forEach((opt) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "option-chip";
        chip.textContent = opt;
        chip.onclick = () => {
          const current = promptInput.value.trim();
          promptInput.value = current ? `${current} ${opt}` : opt;
          promptInput.focus();
        };
        chips.appendChild(chip);
      });
      wrap.appendChild(chips);
    }
    if (msg.sources?.length) {
      const src = document.createElement("div");
      src.innerHTML = renderSources(msg.sources, msg.confidence || "");
      while (src.firstChild) wrap.appendChild(src.firstChild);
    }
    messagesEl.appendChild(wrap);
  });
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function render() {
  renderSidebar();
  renderMessages();
  modelSelect.value = state.modelId;
  renderInsights();
}

function isQuestionRequest(text) {
  const low = (text || "").toLowerCase();
  return /\b(give|show|find|create|make)\b/.test(low) && /\bquestions?\b/.test(low);
}

function hasPaperOrMarkPrefs(text) {
  const low = (text || "").toLowerCase();
  return /\b(mcq|multiple choice|paper\s*[1246]|p[1246]|1[- ]?mark|3[- ]?mark|6[- ]?mark|easy|medium|hard|written)\b/.test(low);
}

function appendAssistantPrompt(chat, content, options = []) {
  chat.messages.push({ role: "assistant", content, options });
  saveState();
  renderMessages();
}

function detectTopics(text) {
  const topicKeywords = {
    "atomic structure": ["atom", "electron", "proton", "neutron", "isotope"],
    bonding: ["ionic", "covalent", "metallic", "bonding"],
    stoichiometry: ["mole", "molar", "equation", "reacting masses"],
    organic: ["alkane", "alkene", "alcohol", "carboxylic", "polymer"],
    acids: ["acid", "base", "alkali", "neutralisation", "ph"],
    electrolysis: ["electrolysis", "anode", "cathode", "electrolyte"],
  };
  const low = (text || "").toLowerCase();
  return Object.entries(topicKeywords)
    .filter(([, keys]) => keys.some((k) => low.includes(k)))
    .map(([topic]) => topic);
}

function buildStudentProfile(chat) {
  const weak = new Map();
  const strong = new Map();
  let markAttempts = 0;
  let markScore = 0;
  let markMax = 0;

  (chat?.messages || []).forEach((m) => {
    if (m.role !== "assistant") return;
    const text = m.content || "";
    const score = text.match(/score:\s*(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)/i);
    if (score) {
      markAttempts += 1;
      markScore += Number(score[1]);
      markMax += Number(score[2]);
      const pct = Number(score[1]) / Math.max(1, Number(score[2]));
      const topics = detectTopics(text);
      topics.forEach((t) => {
        const target = pct >= 0.65 ? strong : weak;
        target.set(t, (target.get(t) || 0) + 1);
      });
    }
  });

  const weakTopics = [...weak.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4)
    .map(([k]) => k);
  const strongTopics = [...strong.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([k]) => k);

  return {
    weak_topics: weakTopics,
    strong_topics: strongTopics,
    mark_attempts: markAttempts,
    mark_avg: markMax ? Math.round((markScore / markMax) * 100) : null,
  };
}

function renderInsights() {
  const chat = activeChat();
  if (!chat) {
    studyInsightsEl.textContent = "Study insights will appear here.";
    return;
  }
  const profile = buildStudentProfile(chat);
  const parts = [];
  if (profile.mark_attempts) {
    parts.push(`Mark attempts: ${profile.mark_attempts}`);
  }
  if (profile.mark_avg !== null) {
    parts.push(`Average score: ${profile.mark_avg}%`);
  }
  if (profile.weak_topics.length) {
    parts.push(`Focus next: ${profile.weak_topics.join(", ")}`);
  }
  if (profile.strong_topics.length) {
    parts.push(`Strong at: ${profile.strong_topics.join(", ")}`);
  }
  studyInsightsEl.textContent = parts.join(" · ") || "No marks data yet. Try 'Mark my answer' to build insights.";
}

async function loadModels() {
  try {
    const res = await fetch("/api/models");
    const data = await res.json();
    modelSelect.innerHTML = "";
    data.models.forEach((m) => {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.label + (m.installed ? "" : " (not installed)");
      modelSelect.appendChild(opt);
    });
    const recommended = data.default_model_id || "balanced";
    if (!state.modelId) {
      state.modelId = recommended;
      saveState();
    }
    modelSelect.value = state.modelId;
    updateModelHint(data.models);
  } catch (_) {
    modelHint.textContent = "Could not load models.";
  }
}

function updateModelHint(models) {
  const m = models.find((x) => x.id === state.modelId);
  let hint = m?.blurb || "";
  if (state.modelId === "fast") {
    hint += " Tip: switch to Quality for smarter explanations.";
  }
  modelHint.textContent = hint;
}

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    statusLine.textContent = data.index_ready
      ? `${data.pdf_count} PDFs · index ready`
      : "Index not built — run BUILD_INDEX.bat";
  } catch (_) {
    statusLine.textContent = "Server offline";
  }
}

async function sendMessage(text) {
  if (!text.trim() || streaming) return;

  if (!activeChat()) newChat();
  const chat = activeChat();

  chat.messages.push({ role: "user", content: text.trim() });
  saveState();
  renderMessages();

  if (isQuestionRequest(text) && !hasPaperOrMarkPrefs(text)) {
    appendAssistantPrompt(
      chat,
      "Nice — before I generate, pick your style so I tailor it properly:",
      [
        "written only (no MCQ)",
        "paper 2",
        "paper 4",
        "paper 6",
        "3-mark style",
        "6-mark style",
        "hard difficulty",
      ]
    );
    return;
  }

  streaming = true;
  setComposerMode(true);
  promptInput.value = "";

  const thinking = createThinkingIndicator();
  messagesEl.appendChild(thinking);
  messagesEl.scrollTop = messagesEl.scrollHeight;

  const history = chat.messages.slice(0, -1);
  const profile = buildStudentProfile(chat);
  let assistantWrap = null;
  let bubble = null;
  let stopped = false;
  activeAbort = new AbortController();

  function showAssistantBubble() {
    if (assistantWrap) return;
    removeThinkingIndicator(thinking);
    assistantWrap = document.createElement("div");
    assistantWrap.className = "msg msg-assistant";
    bubble = document.createElement("div");
    bubble.className = "bubble";
    assistantWrap.appendChild(bubble);
    messagesEl.appendChild(assistantWrap);
  }

  let assistantText = "";
  let sources = [];
  let confidence = "";

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: activeAbort.signal,
      body: JSON.stringify({
        message: text.trim(),
        history,
        model_id: state.modelId,
        student_profile: profile,
      }),
    });

    if (!res.ok) {
      throw new Error(`Request failed (${res.status})`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const payload = JSON.parse(line.slice(6));
        if (payload.type === "chunk") {
          showAssistantBubble();
          assistantText = plainTextAnswer(payload.content);
          bubble.textContent = assistantText;
          messagesEl.scrollTop = messagesEl.scrollHeight;
        } else if (payload.type === "preview") {
          // Keep the quirky thinking indicator visible until real tokens arrive.
          // Ignore preview text so the UI does not switch too early.
          continue;
        } else if (payload.type === "done") {
          showAssistantBubble();
          assistantText = plainTextAnswer(payload.content);
          sources = payload.sources || [];
          confidence = payload.confidence || "";
          bubble.textContent = assistantText;
        } else if (payload.type === "error") {
          throw new Error(payload.message);
        }
      }
    }

    if (sources.length) {
      const src = document.createElement("div");
      src.innerHTML = renderSources(sources, confidence);
      while (src.firstChild) assistantWrap.appendChild(src.firstChild);
    }

    chat.messages.push({
      role: "assistant",
      content: plainTextAnswer(assistantText),
      sources,
      confidence,
    });
    saveState();
    renderSidebar();
    renderInsights();
  } catch (err) {
    if (err.name === "AbortError") {
      stopped = true;
      removeThinkingIndicator(thinking);
      if (assistantText.trim()) {
        if (!assistantWrap) showAssistantBubble();
        const partial = `${plainTextAnswer(assistantText)}\n\n(Stopped)`;
        bubble.textContent = partial;
        chat.messages.push({
          role: "assistant",
          content: partial,
          sources,
          confidence,
        });
        saveState();
        renderSidebar();
      }
    } else {
      removeThinkingIndicator(thinking);
      const errEl = document.createElement("div");
      errEl.className = "msg msg-assistant";
      errEl.innerHTML = `<div class="bubble bubble-error">Error: ${escapeHtml(err.message)}</div>`;
      messagesEl.appendChild(errEl);
    }
  } finally {
    activeAbort = null;
    setComposerMode(false);
    if (!stopped) promptInput.focus();
  }
}

btnNewChat.addEventListener("click", newChat);

modelSelect.addEventListener("change", () => {
  state.modelId = modelSelect.value;
  saveState();
  fetch("/api/models")
    .then((r) => r.json())
    .then((d) => updateModelHint(d.models));
});

composer.addEventListener("submit", (e) => {
  e.preventDefault();
  if (streaming) {
    stopGeneration();
    return;
  }
  sendMessage(promptInput.value);
});

btnSend.addEventListener("click", (e) => {
  if (!streaming) return;
  e.preventDefault();
  stopGeneration();
});

promptInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    composer.requestSubmit();
  }
});

promptInput.addEventListener("input", () => {
  promptInput.style.height = "auto";
  promptInput.style.height = Math.min(promptInput.scrollHeight, 160) + "px";
});

document.querySelectorAll(".suggestion-card").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (!activeChat()) newChat();
    sendMessage(btn.dataset.prompt);
  });
});

if (!state.chats.length) {
  newChat();
} else if (!state.activeId) {
  state.activeId = state.chats[0].id;
}

render();
loadModels();
loadStatus();
