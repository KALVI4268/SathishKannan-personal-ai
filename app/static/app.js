const byId = (id) => document.getElementById(id);

const state = {
  settings: null,
  modelsData: null,
  hardware: null,
  messages: [],
  currentConversationId: null,
  streaming: false,
  abortController: null,
};

const viewDetails = {
  chat: ["Chat", "Offline local conversation"],
  history: ["History", "Locally saved conversations"],
  memory: ["Memory", "Owner-controlled long-term memory"],
  knowledge: ["Knowledge", "Local knowledge base and RAG retrieval"],
  files: ["Files", "Local document processing and batch jobs"],
  coding: ["Coding", "Restricted workspace, diffs, backups, and approved commands"],
  tasks: ["Tasks", "Approved task steps, checkpoints, and schedules"],
  research: ["Research", "Public web sources, verification, and citations"],
  media: ["Media", "Optional voice, OCR, and vision modules"],
  evaluation: ["Evaluation", "Metrics, feedback, and approval-based improvement"],
  backups: ["Backups", "Automated backups and local activity logs"],
  models: ["Models", "Install, recommend, and remove local models"],
  settings: ["Settings", "Identity, language, and inference preferences"],
  hardware: ["Hardware", "Detected resources and safe model choices"],
  dashboard: ["Dashboard", "Live local status and automatic snapshots"],
  math: ["Math", "LaTeX typing, rendering, and photo extraction"],
};

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function setStatus(id, message, isError = false) {
  const element = byId(id);
  element.textContent = message;
  element.classList.toggle("error", isError);
}

async function request(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let message = `Request failed: HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (data.detail) {
        message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
    }
    throw new Error(message);
  }
  return response;
}

async function readNdjson(response, onItem) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      if (line.trim()) onItem(JSON.parse(line));
    }
  }
  if (buffer.trim()) onItem(JSON.parse(buffer));
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const toggle = byId("theme-toggle");
  toggle.textContent = theme === "dark" ? "☀️" : "🌙";
  const label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
  toggle.setAttribute("aria-label", label);
  toggle.title = label;
}

function initTheme() {
  const saved = localStorage.getItem("theme");
  const theme = saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(theme);
}

function showView(name) {
  document.querySelectorAll(".view").forEach((view) => {
    view.classList.toggle("active", view.id === `view-${name}`);
  });
  document.querySelectorAll(".main-nav button").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === name);
  });
  byId("view-title").textContent = viewDetails[name][0];
  byId("view-subtitle").textContent = viewDetails[name][1];
  if (name === "math") renderMathPreview();
}

function showWelcome() {
  const container = byId("messages");
  container.replaceChildren();
  const welcome = makeElement("div", "welcome");
  welcome.append(
    makeElement("h2", "", `Welcome, ${state.settings?.owner_name || "Sathish"}`),
    makeElement("p", "", "Start a private conversation with a model running on this computer."),
    makeElement("p", "", "Chat commands: /image <prompt> to generate an image, /math <latex> to render a formula."),
    makeElement("p", "", "Install Ollama and a small model from the Models page before sending a message."),
  );
  container.append(welcome);
}

function escapeHtml(value) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderMath(tex, displayMode) {
  if (!window.katex) return null;
  return katex.renderToString(tex, { throwOnError: false, displayMode });
}

function renderMarkdown(value) {
  const codeBlocks = [];
  const inlineCodes = [];
  const mathBlocks = [];
  const source = value
    .replace(/```([^\n`]*)\n?([\s\S]*?)```/g, (match, language, code) => {
      const index = codeBlocks.push(`<pre><code>${escapeHtml(code)}</code></pre>`) - 1;
      return `\n@@CODEBLOCK${index}@@\n`;
    })
    .replace(/`([^`\n]+)`/g, (match, code) => {
      const index = inlineCodes.push(`<code>${escapeHtml(code)}</code>`) - 1;
      return `@@INLINECODE${index}@@`;
    })
    .replace(/\$\$([\s\S]+?)\$\$/g, (match, tex) => {
      const rendered = renderMath(tex, true);
      const index = mathBlocks.push(rendered ? { html: rendered } : { raw: match }) - 1;
      return `@@MATH${index}@@`;
    })
    .replace(/\$([^$\n]+?)\$/g, (match, tex) => {
      const rendered = renderMath(tex, false);
      const index = mathBlocks.push(rendered ? { html: rendered } : { raw: match }) - 1;
      return `@@MATH${index}@@`;
    });
  let html = escapeHtml(source);
  html = html.replace(/!\[([^\]]*)\](\/api\/[^\s)]+)\)/g, '<img alt="$1" src="$2" style="max-width:100%;border-radius:8px">');
  html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  html = html.replace(/\n/g, "<br>");
  html = html.replace(/@@MATH(\d+)@@/g, (match, index) => {
    const item = mathBlocks[Number(index)];
    return item ? item.html || escapeHtml(item.raw) : match;
  });
  html = html.replace(/@@INLINECODE(\d+)@@/g, (match, index) => inlineCodes[Number(index)] || match);
  html = html.replace(/@@CODEBLOCK(\d+)@@/g, (match, index) => codeBlocks[Number(index)] || match);
  return html;
}

function setMessageContent(element, role, content) {
  if (role === "assistant") {
    element.innerHTML = renderMarkdown(content);
  } else {
    element.textContent = content;
  }
}

function messageBubble(role, content) {
  const bubble = makeElement("div", `message ${role}`);
  const label = role === "user" ? "You" : state.settings?.ai_name || "AI";
  const text = makeElement("span", "message-content");
  setMessageContent(text, role, content);
  bubble.append(makeElement("span", "message-label", label), text);
  if (role === "assistant") {
    const copy = makeElement("button", "message-copy secondary", "Copy");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      const value = bubble.querySelector(".message-content").textContent;
      try {
        await navigator.clipboard.writeText(value);
        copy.textContent = "Copied";
      } catch {
        copy.textContent = "Copy failed";
      }
      setTimeout(() => {
        copy.textContent = "Copy";
      }, 1500);
    });
    bubble.append(copy);
  }
  return bubble;
}

function appendMessage(role, content) {
  const container = byId("messages");
  container.querySelector(".welcome")?.remove();
  const bubble = messageBubble(role, content);
  container.append(bubble);
  container.scrollTop = container.scrollHeight;
  return { bubble, text: bubble.querySelector(".message-content") };
}

function renderMessages() {
  if (!state.messages.length) {
    showWelcome();
    return;
  }
  const container = byId("messages");
  container.replaceChildren();
  for (const message of state.messages) container.append(messageBubble(message.role, message.content));
  container.scrollTop = container.scrollHeight;
}

async function loadHealth() {
  try {
    const response = await request("/api/health");
    const data = await response.json();
    const status = byId("ollama-status");
    status.textContent = data.ollama_connected ? "Ollama connected" : "Ollama not running";
    status.className = `status-dot ${data.ollama_connected ? "connected" : "disconnected"}`;
  } catch {
    const status = byId("ollama-status");
    status.textContent = "Server unavailable";
    status.className = "status-dot disconnected";
  }
}

function renderHardware() {
  const data = state.hardware;
  const container = byId("hardware-info");
  container.replaceChildren();
  if (!data) return;
  const items = [
    ["Memory", `${data.ram_total_gb} GB total · ${data.ram_available_gb} GB available`],
    ["Processor", `${data.processor} · ${data.cpu_count} logical CPUs`],
    ["GPU", data.gpus.length ? data.gpus.join(", ") : "No dedicated GPU detected"],
    ["Disk", `${data.disk_free_gb} GB free of ${data.disk_total_gb} GB`],
    ["Recommended model", data.recommended_model],
    ["Recommended context", `${data.recommended_context_length} tokens`],
    ["Platform", data.platform],
  ];
  for (const [label, value] of items) {
    const card = makeElement("div", "card");
    card.append(makeElement("h4", "", label), makeElement("p", "", value));
    container.append(card);
  }
}

async function loadHardware() {
  try {
    const response = await request("/api/hardware");
    state.hardware = await response.json();
    renderHardware();
  } catch (error) {
    setStatus("model-status", error.message, true);
  }
}

function installedNames() {
  const installed = state.modelsData?.installed || [];
  return new Set(installed.map((model) => model.name || model.model));
}

function formatBytes(bytes) {
  if (!bytes) return "";
  const gigabytes = bytes / (1024 ** 3);
  if (gigabytes >= 1) return `${gigabytes.toFixed(1)} GB`;
  return `${(bytes / (1024 ** 2)).toFixed(0)} MB`;
}

function renderModels() {
  const installedContainer = byId("installed-models");
  const catalogContainer = byId("catalog-models");
  installedContainer.replaceChildren();
  catalogContainer.replaceChildren();
  const data = state.modelsData;
  if (!data) return;
  const installed = data.installed || [];
  const names = installedNames();
  if (!installed.length) {
    const card = makeElement("div", "card");
    card.append(makeElement("h4", "", "No models installed"), makeElement("p", "", "Choose a small catalog model below."));
    installedContainer.append(card);
  }
  for (const model of installed) {
    const name = model.name || model.model;
    const card = makeElement("div", "card");
    card.append(makeElement("h4", "", name));
    if (model.size) card.append(makeElement("p", "", formatBytes(model.size)));
    const actions = makeElement("div", "card-actions");
    const remove = makeElement("button", "danger", "Delete");
    remove.addEventListener("click", () => deleteModel(name));
    actions.append(remove);
    card.append(actions);
    installedContainer.append(card);
  }
  for (const model of data.catalog || []) {
    const card = makeElement("div", "card");
    card.append(makeElement("h4", "", model.name));
    const badges = makeElement("div");
    badges.append(makeElement("span", "badge", `${model.parameters_b}B parameters`));
    badges.append(makeElement("span", "badge", model.license));
    if (model.id === data.recommended_model) badges.append(makeElement("span", "badge recommended", "Recommended"));
    if (names.has(model.id)) badges.append(makeElement("span", "badge", "Installed"));
    card.append(badges);
    card.append(makeElement("p", "", model.description));
    card.append(makeElement("p", "", `Languages: ${model.languages.join(", ")}`));
    if (!names.has(model.id)) {
      const actions = makeElement("div", "card-actions");
      const download = makeElement("button", "primary", "Download");
      download.addEventListener("click", () => pullModel(model.id));
      actions.append(download);
      card.append(actions);
    }
    catalogContainer.append(card);
  }
}

function populateModelSelects() {
  const data = state.modelsData;
  const chatSelect = byId("model-select");
  const defaultSelect = byId("settings-default-model");
  chatSelect.replaceChildren();
  defaultSelect.replaceChildren();
  if (!data) return;
  const installed = data.installed || [];
  if (!installed.length) {
    const option = makeElement("option", "", "Install a model first");
    option.value = "";
    chatSelect.append(option);
    chatSelect.disabled = true;
  } else {
    chatSelect.disabled = false;
    for (const model of installed) {
      const name = model.name || model.model;
      const option = makeElement("option", "", name);
      option.value = name;
      chatSelect.append(option);
    }
    const preferred = state.settings?.default_model;
    if (installedNames().has(preferred)) chatSelect.value = preferred;
  }
  const options = new Map();
  for (const model of data.catalog || []) options.set(model.id, model.name);
  for (const model of installed) {
    const name = model.name || model.model;
    if (!options.has(name)) options.set(name, name);
  }
  for (const [value, label] of options) {
    const option = makeElement("option", "", label);
    option.value = value;
    defaultSelect.append(option);
  }
  if (state.settings?.default_model && options.has(state.settings.default_model)) {
    defaultSelect.value = state.settings.default_model;
  }
}

async function loadModels() {
  try {
    const response = await request("/api/models");
    state.modelsData = await response.json();
    renderModels();
    populateModelSelects();
    setStatus(
      "model-status",
      state.modelsData.ollama_connected
        ? "Ollama connected. Model actions are local."
        : "Ollama is not running. Start Ollama to install models or chat.",
      !state.modelsData.ollama_connected,
    );
  } catch (error) {
    setStatus("model-status", error.message, true);
  }
}

async function loadSettings() {
  const response = await request("/api/settings");
  state.settings = await response.json();
  byId("settings-ai-name").value = state.settings.ai_name;
  byId("settings-owner-name").value = state.settings.owner_name;
  byId("settings-language").value = state.settings.language;
  const voiceLanguages = { tamil: "ta-IN", english: "en-IN", hindi: "hi-IN", auto: "ta-IN" };
  byId("voice-lang").value = voiceLanguages[state.settings.language] || "ta-IN";
  byId("settings-context-length").value = String(state.settings.context_length);
  byId("settings-mode").value = state.settings.mode;
  byId("settings-response-length").value = state.settings.response_length;
  byId("settings-personality").value = state.settings.personality;
  byId("settings-system-instructions").value = state.settings.system_instructions;
  byId("settings-image-external").checked = Boolean(state.settings.image_external_enabled);
  byId("mode-select").value = state.settings.mode;
  byId("brand-name").textContent = state.settings.ai_name;
  document.title = `${state.settings.ai_name} - Private local AI`;
}

async function loadConversations() {
  try {
    const response = await request("/api/conversations");
    const conversations = await response.json();
    const container = byId("conversation-list");
    container.replaceChildren();
    if (!conversations.length) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", "No saved conversations"), makeElement("p", "", "Start a chat to create one."));
      container.append(card);
    }
    for (const conversation of conversations) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", conversation.title));
      card.append(makeElement("p", "", new Date(conversation.updated_at).toLocaleString()));
      const actions = makeElement("div", "card-actions");
      const open = makeElement("button", "primary", "Open");
      open.addEventListener("click", () => openConversation(conversation.id));
      const remove = makeElement("button", "danger", "Delete");
      remove.addEventListener("click", () => deleteConversation(conversation.id));
      actions.append(open, remove);
      card.append(actions);
      container.append(card);
    }
    setStatus("history-status", `${conversations.length} conversation(s) saved locally.`);
  } catch (error) {
    setStatus("history-status", error.message, true);
  }
}

async function openConversation(conversationId) {
  try {
    const response = await request(`/api/conversations/${conversationId}/messages`);
    const messages = await response.json();
    state.currentConversationId = conversationId;
    state.messages = messages.map((message) => ({ role: message.role, content: message.content }));
    renderMessages();
    showView("chat");
  } catch (error) {
    setStatus("history-status", error.message, true);
  }
}

async function deleteConversation(conversationId) {
  if (!window.confirm("Delete this conversation and its messages?")) return;
  try {
    await request(`/api/conversations/${conversationId}`, { method: "DELETE" });
    if (state.currentConversationId === conversationId) {
      state.currentConversationId = null;
      state.messages = [];
      renderMessages();
    }
    await loadConversations();
  } catch (error) {
    setStatus("history-status", error.message, true);
  }
}

async function ensureConversation(content) {
  if (state.currentConversationId) return;
  const response = await request("/api/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: content.slice(0, 60) }),
  });
  const conversation = await response.json();
  state.currentConversationId = conversation.id;
  await loadConversations();
}

function parseChatCommand(content) {
  const match = content.match(/^\/(image|img|math)\s+([\s\S]+)$/);
  if (!match) return null;
  return { type: match[1] === "math" ? "math" : "image", argument: match[2].trim() };
}

async function appendConversationMessage(role, content) {
  if (!state.currentConversationId) return;
  await request(`/api/conversations/${state.currentConversationId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role, content }),
  });
}

async function runChatCommand(command) {
  if (state.streaming) return;
  const input = byId("message-input");
  let provider = "local";
  if (command.type === "image" && state.settings?.image_external_enabled) {
    provider = "external";
    if (!window.confirm("External AI image generation is enabled. The prompt will be sent to an external service. Allow this?")) {
      setStatus("chat-status", "Image generation cancelled.");
      return;
    }
  }
  state.streaming = true;
  byId("send-button").disabled = true;
  try {
    const userContent = `/${command.type} ${command.argument}`;
    await ensureConversation(userContent);
    state.messages.push({ role: "user", content: userContent });
    appendMessage("user", userContent);
    input.value = "";
    await appendConversationMessage("user", userContent);
    let assistantContent;
    if (command.type === "math") {
      assistantContent = `$$${command.argument}$$`;
      setStatus("chat-status", "LaTeX rendered in this chat.");
    } else {
      setStatus("chat-status", "Generating image...");
      const response = await request("/api/media/image/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: command.argument, provider, confirm: provider === "external" }),
      });
      const result = await response.json();
      assistantContent = `![${command.argument}](/api/media/images/${result.name})`;
      setStatus("chat-status", "Image generated and saved in this chat.");
    }
    state.messages.push({ role: "assistant", content: assistantContent });
    appendMessage("assistant", assistantContent);
    await appendConversationMessage("assistant", assistantContent);
  } catch (error) {
    setStatus("chat-status", error.message, true);
  } finally {
    state.streaming = false;
    byId("send-button").disabled = false;
    input.focus();
  }
}

async function sendMessage() {
  if (state.streaming) return;
  const input = byId("message-input");
  const content = input.value.trim();
  if (!content) return;
  const command = parseChatCommand(content);
  if (command) {
    await runChatCommand(command);
    return;
  }
  const model = byId("model-select").value;
  if (!model) {
    setStatus("chat-status", "Install a model from the Models page first.", true);
    return;
  }
  state.streaming = true;
  byId("send-button").disabled = true;
  byId("stop-button").hidden = false;
  state.abortController = new AbortController();
  let assistant = null;
  let assistantView = null;
  setStatus("chat-status", "Saving conversation...");
  try {
    await ensureConversation(content);
    state.messages.push({ role: "user", content });
    input.value = "";
    appendMessage("user", content);
    assistant = { role: "assistant", content: "" };
    state.messages.push(assistant);
    assistantView = appendMessage("assistant", "");
    setStatus("chat-status", "Waiting for the local model...");
    const response = await request("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        conversation_id: state.currentConversationId,
        message: content,
        use_rag: byId("use-rag").checked,
        model,
        mode: byId("mode-select").value,
        context_length: Number(state.settings?.context_length || 2048),
      }),
      signal: state.abortController.signal,
    });
    await readNdjson(response, (item) => {
      if (item.error) throw new Error(item.error);
      const piece = item.message?.content || "";
      if (piece) {
        assistant.content += piece;
        setMessageContent(assistantView.text, "assistant", assistant.content);
        byId("messages").scrollTop = byId("messages").scrollHeight;
      }
    });
    if (!assistant.content) {
      state.messages = state.messages.filter((message) => message !== assistant);
      assistantView.bubble.remove();
      setStatus("chat-status", "The model returned an empty response.", true);
    } else {
      setStatus("chat-status", "Response complete and saved locally.");
    }
  } catch (error) {
    if (assistant && !assistant.content) {
      state.messages = state.messages.filter((message) => message !== assistant);
      assistantView?.bubble.remove();
    }
    setStatus("chat-status", error.name === "AbortError" ? "Generation stopped." : error.message, error.name !== "AbortError");
  } finally {
    state.streaming = false;
    state.abortController = null;
    byId("send-button").disabled = false;
    byId("stop-button").hidden = true;
    input.focus();
  }
}

async function renderMemories(items) {
  const container = byId("memory-list");
  container.replaceChildren();
  if (!items.length) {
    const card = makeElement("div", "card");
    card.append(makeElement("h4", "", "No memories found"), makeElement("p", "", "Add a memory or change the search."));
    container.append(card);
    return;
  }
  for (const item of items) {
    const card = makeElement("div", "card");
    card.append(makeElement("h4", "", item.kind));
    card.append(makeElement("p", "", item.content));
    if (Object.keys(item.metadata || {}).length) card.append(makeElement("p", "", JSON.stringify(item.metadata)));
    const actions = makeElement("div", "card-actions");
    const edit = makeElement("button", "secondary", "Edit");
    edit.addEventListener("click", async () => {
      const content = window.prompt("Edit memory", item.content);
      if (content === null || !content.trim()) return;
      try {
        await request(`/api/memories/${item.id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ content: content.trim() }),
        });
        await loadMemories(byId("memory-search").value);
      } catch (error) {
        setStatus("memory-status", error.message, true);
      }
    });
    const remove = makeElement("button", "danger", "Delete");
    remove.addEventListener("click", async () => {
      if (!window.confirm("Delete this memory?")) return;
      try {
        await request(`/api/memories/${item.id}`, { method: "DELETE" });
        await loadMemories(byId("memory-search").value);
      } catch (error) {
        setStatus("memory-status", error.message, true);
      }
    });
    actions.append(edit, remove);
    card.append(actions);
    container.append(card);
  }
}

async function loadMemories(query = "") {
  try {
    const response = await request(`/api/memories?q=${encodeURIComponent(query)}`);
    await renderMemories(await response.json());
  } catch (error) {
    setStatus("memory-status", error.message, true);
  }
}

async function addMemory(event) {
  event.preventDefault();
  try {
    await request("/api/memories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind: byId("memory-kind").value,
        content: byId("memory-content").value.trim(),
        metadata: {},
      }),
    });
    byId("memory-content").value = "";
    setStatus("memory-status", "Memory saved locally.");
    await loadMemories(byId("memory-search").value);
  } catch (error) {
    setStatus("memory-status", error.message, true);
  }
}

async function exportMemories() {
  try {
    const response = await request("/api/memories/export");
    const data = await response.json();
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "memory-backup.json";
    link.click();
    URL.revokeObjectURL(url);
    setStatus("memory-status", "Memory backup downloaded.");
  } catch (error) {
    setStatus("memory-status", error.message, true);
  }
}

async function loadKnowledge(query = "") {
  try {
    const response = await request(`/api/knowledge?q=${encodeURIComponent(query)}`);
    const items = await response.json();
    const container = byId("knowledge-list");
    container.replaceChildren();
    if (!items.length) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", "No knowledge found"), makeElement("p", "", "Add knowledge or change the search."));
      container.append(card);
      return;
    }
    for (const item of items) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", item.title));
      card.append(makeElement("p", "", item.content));
      if (item.source) card.append(makeElement("p", "", `Source: ${item.source}`));
      const actions = makeElement("div", "card-actions");
      const edit = makeElement("button", "secondary", "Edit content");
      edit.addEventListener("click", async () => {
        const content = window.prompt("Edit knowledge content", item.content);
        if (content === null || !content.trim()) return;
        try {
          await request(`/api/knowledge/${item.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content: content.trim() }),
          });
          await loadKnowledge(byId("knowledge-search").value);
        } catch (error) {
          setStatus("knowledge-status", error.message, true);
        }
      });
      const remove = makeElement("button", "danger", "Delete");
      remove.addEventListener("click", async () => {
        if (!window.confirm("Delete this knowledge item?")) return;
        try {
          await request(`/api/knowledge/${item.id}`, { method: "DELETE" });
          await loadKnowledge(byId("knowledge-search").value);
        } catch (error) {
          setStatus("knowledge-status", error.message, true);
        }
      });
      actions.append(edit, remove);
      card.append(actions);
      container.append(card);
    }
  } catch (error) {
    setStatus("knowledge-status", error.message, true);
  }
}

async function addKnowledge(event) {
  event.preventDefault();
  try {
    await request("/api/knowledge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: byId("knowledge-title").value.trim(),
        content: byId("knowledge-content").value.trim(),
        source: byId("knowledge-source").value.trim(),
      }),
    });
    byId("knowledge-form").reset();
    setStatus("knowledge-status", "Knowledge saved locally.");
    await loadKnowledge(byId("knowledge-search").value);
  } catch (error) {
    setStatus("knowledge-status", error.message, true);
  }
}

function renderQuestionTable(rows) {
  const container = byId("document-questions");
  container.replaceChildren();
  if (!rows.length) {
    container.append(makeElement("p", "", "No questions parsed."));
    return;
  }
  const table = makeElement("table", "question-table");
  const header = makeElement("tr", "");
  for (const title of ["#", "Question", "Option 1", "Option 2", "Option 3", "Option 4", "Answer"]) {
    header.append(makeElement("th", "", title));
  }
  table.append(header);
  rows.forEach((row, index) => {
    const line = makeElement("tr", "");
    line.append(makeElement("td", "", String(index + 1)));
    for (let column = 0; column < 5; column += 1) {
      line.append(makeElement("td", "", String(row[column] ?? "")));
    }
    line.append(makeElement("td", "answer-cell", String(row[5] ?? "")));
    table.append(line);
  });
  container.append(table);
}

function showDocumentResult(value) {
  byId("document-result").textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  if (value && Array.isArray(value.rows)) renderQuestionTable(value.rows);
}

async function extractPdfImages() {
  const path = byId("document-path").value.trim();
  if (!path) {
    setStatus("document-status", "Enter the PDF path first.", true);
    return;
  }
  try {
    setStatus("document-status", "Extracting images...");
    const response = await request("/api/documents/extract-images", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    });
    const data = await response.json();
    const container = byId("document-images");
    container.replaceChildren();
    for (const item of data.files) {
      const card = makeElement("div", "card");
      const image = makeElement("img", "", "");
      image.src = `/api/documents/extracted-image?path=${encodeURIComponent(item)}`;
      image.alt = item;
      image.style.maxWidth = "240px";
      card.append(image, makeElement("p", "", item));
      container.append(card);
    }
    if (!data.files.length) container.append(makeElement("p", "", "No embedded images found in this PDF."));
    setStatus("document-status", `Extracted ${data.files.length} image(s).`);
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

async function parsePdfQuestions() {
  const path = byId("document-path").value.trim();
  if (!path) {
    setStatus("document-status", "Enter the PDF path first.", true);
    return;
  }
  try {
    setStatus("document-status", "Extracting questions and answers from PDF...");
    const response = await request("/api/documents/parse-pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path, ocr: false }),
    });
    const data = await response.json();
    showDocumentResult(data);
    const blank = data.rows.filter((row) => !row[5]).length;
    setStatus(
      "document-status",
      `Extracted ${data.rows.length} question(s); ${data.skipped || 0} image-based question(s) skipped; ${blank} row(s) need answer review.`,
      blank > 0,
    );
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

function initQuickMenu() {
  const toggle = byId("quick-plus");
  const menu = byId("quick-menu");
  toggle.addEventListener("click", (event) => {
    event.stopPropagation();
    menu.hidden = !menu.hidden;
  });
  document.addEventListener("click", () => {
    menu.hidden = true;
  });
  menu.addEventListener("click", (event) => event.stopPropagation());
  menu.querySelectorAll("button").forEach((button) => {
    button.addEventListener("click", () => {
      menu.hidden = true;
      const action = button.dataset.action;
      if (action === "upload-pdf") {
        showView("files");
        byId("document-upload").click();
      } else if (action === "new-chat") {
        byId("new-chat").click();
      } else if (action === "math") {
        showView("math");
      } else if (action === "dashboard") {
        showView("dashboard");
      } else if (action === "media-image") {
        showView("media");
        byId("image-prompt").focus();
      } else if (action === "media-voice") {
        showView("media");
        byId("voice-command-text").focus();
      }
    });
  });
}

async function uploadDocument() {
  const file = byId("document-upload").files[0];
  if (!file) {
    setStatus("document-status", "Choose a PDF or image first.", true);
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    setStatus("document-status", "File exceeds the 10 MB upload limit.", true);
    return;
  }
  const form = new FormData();
  form.append("file", file);
  form.append("ocr", byId("document-ocr").checked);
  setStatus("document-status", "Uploading and processing...");
  try {
    const response = await request("/api/documents/upload", { method: "POST", body: form });
    const data = await response.json();
    showDocumentResult(data);
    if (data.text) byId("document-text").value = data.text;
    setStatus("document-status", "File uploaded and processed locally.");
    byId("document-upload").value = "";
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

async function processDocument(batch = false) {
  const path = byId("document-path").value.trim() || ".";
  const payload = batch
    ? { directory: path, ocr: byId("document-ocr").checked }
    : { path, ocr: byId("document-ocr").checked };
  try {
    const response = await request(batch ? "/api/documents/batch" : "/api/documents/process", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    showDocumentResult(data);
    if (data.text) byId("document-text").value = data.text;
    if (batch && data.files?.length) byId("document-text").value = data.files[0].text || "";
    setStatus("document-status", batch ? `Processed ${data.count} file(s).` : "Document processed locally.");
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

async function searchDocuments() {
  try {
    const query = byId("document-search").value.trim();
    const response = await request(`/api/documents/search?q=${encodeURIComponent(query)}`);
    showDocumentResult(await response.json());
    setStatus("document-status", "File search complete.");
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

async function summarizeDocument() {
  try {
    const response = await request("/api/documents/summarize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: byId("document-text").value }),
    });
    const data = await response.json();
    showDocumentResult(data.summary);
    setStatus("document-status", "Summary generated deterministically.");
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

async function parseDocumentQuestions() {
  try {
    const response = await request("/api/documents/parse-questions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: byId("document-text").value }),
    });
    showDocumentResult(await response.json());
    setStatus("document-status", "Questions parsed. Answer values are 1, 2, 3, or 4.");
  } catch (error) {
    setStatus("document-status", error.message, true);
  }
}

function showWorkspaceResult(value) {
  byId("workspace-result").textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function workspaceList() {
  try {
    showWorkspaceResult(await (await request("/api/workspace/files?directory=." )).json());
    setStatus("workspace-status", "Workspace files listed.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function workspaceRead() {
  try {
    const response = await request("/api/workspace/read", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: byId("workspace-path").value.trim() }),
    });
    const data = await response.json();
    byId("workspace-content").value = data.content;
    showWorkspaceResult(data.path);
    setStatus("workspace-status", "File loaded.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function workspacePreview() {
  try {
    const response = await request("/api/workspace/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        path: byId("workspace-path").value.trim(),
        content: byId("workspace-content").value,
      }),
    });
    const data = await response.json();
    showWorkspaceResult(data.diff || "No differences.");
    setStatus("workspace-status", "Diff preview ready.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function workspaceWrite() {
  if (!window.confirm("Write this file? A backup will be created before overwriting.")) return;
  try {
    const response = await request("/api/workspace/write", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        path: byId("workspace-path").value.trim(),
        content: byId("workspace-content").value,
        confirm: true,
        backup: true,
      }),
    });
    showWorkspaceResult(await response.json());
    setStatus("workspace-status", "File written with backup.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function workspaceDelete() {
  if (!window.confirm("Delete this file? A backup will be created first.")) return;
  try {
    const response = await request("/api/workspace/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        path: byId("workspace-path").value.trim(),
        confirm: true,
        backup: true,
      }),
    });
    showWorkspaceResult(await response.json());
    setStatus("workspace-status", "File deleted with backup.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function workspaceCommand() {
  if (!window.confirm("Run this approved command? Tests can execute project code.")) return;
  try {
    const response = await request("/api/workspace/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        command: byId("workspace-command").value.trim(),
        confirm: true,
      }),
    });
    showWorkspaceResult(await response.json());
    setStatus("workspace-status", "Command finished.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

function showGitResult(value) {
  byId("git-result").textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function gitAction(action) {
  try {
    const response = await request(`/api/git/${action}`);
    showGitResult(await response.json());
    setStatus("workspace-status", `Git ${action} loaded.`);
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function createGitBranch() {
  const name = byId("git-branch-name").value.trim();
  if (!window.confirm(`Create and switch to branch '${name}'?`)) return;
  try {
    const response = await request("/api/git/branch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, confirm: true }),
    });
    showGitResult(await response.json());
    setStatus("workspace-status", `Branch ${name} created.`);
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function commitGitFiles() {
  const message = byId("git-commit-message").value.trim();
  const paths = byId("git-commit-paths").value.split(",").map((item) => item.trim()).filter(Boolean);
  if (!window.confirm(`Commit these file(s) with message '${message}'?`)) return;
  try {
    const response = await request("/api/git/commit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, paths, confirm: true }),
    });
    showGitResult(await response.json());
    setStatus("workspace-status", "Commit created locally. Push stays manual.");
  } catch (error) {
    setStatus("workspace-status", error.message, true);
  }
}

async function loadTaskDashboard() {
  try {
    const [tasksResponse, schedulesResponse, logsResponse] = await Promise.all([
      request("/api/tasks"),
      request("/api/schedules"),
      request("/api/task-logs"),
    ]);
    const tasks = await tasksResponse.json();
    const schedules = await schedulesResponse.json();
    const logs = await logsResponse.json();
    const taskContainer = byId("task-list");
    taskContainer.replaceChildren();
    for (const task of tasks) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", task.title));
      card.append(makeElement("p", "", `${task.status} · step ${task.current_step + 1}/${task.steps.length}`));
      if (task.error) card.append(makeElement("p", "", task.error));
      const actions = makeElement("div", "card-actions");
      const run = makeElement("button", "primary", "Run next");
      run.addEventListener("click", async () => {
        if (!window.confirm("Approve the next task step?")) return;
        try {
          await request(`/api/tasks/${task.id}/run`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ confirm: true }),
          });
          await loadTaskDashboard();
        } catch (error) {
          setStatus("task-status", error.message, true);
        }
      });
      actions.append(run);
      for (const [action, label] of [["pause", "Pause"], ["resume", "Resume"], ["retry", "Retry"], ["cancel", "Cancel"]]) {
        const button = makeElement("button", action === "cancel" ? "danger" : "secondary", label);
        button.addEventListener("click", async () => {
          try {
            await request(`/api/tasks/${task.id}/${action}`, { method: "POST" });
            await loadTaskDashboard();
          } catch (error) {
            setStatus("task-status", error.message, true);
          }
        });
        actions.append(button);
      }
      card.append(actions);
      taskContainer.append(card);
    }
    const scheduleContainer = byId("schedule-list");
    scheduleContainer.replaceChildren();
    for (const schedule of schedules) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", schedule.name));
      card.append(makeElement("p", "", `${schedule.command} · every ${schedule.interval_seconds}s`));
      const remove = makeElement("button", "danger", "Delete");
      remove.addEventListener("click", async () => {
        await request(`/api/schedules/${schedule.id}`, { method: "DELETE" });
        await loadTaskDashboard();
      });
      card.append(remove);
      scheduleContainer.append(card);
    }
    byId("task-logs").textContent = JSON.stringify(logs, null, 2);
    setStatus("task-status", `${tasks.length} task(s), ${schedules.length} schedule(s).`);
  } catch (error) {
    setStatus("task-status", error.message, true);
  }
}

async function autoPlanTask(event) {
  event.preventDefault();
  try {
    await request("/api/tasks/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: byId("task-title").value.trim(),
        objective: byId("task-objective").value.trim(),
      }),
    });
    setStatus("task-status", "Task plan created. Each step still requires approval.");
    await loadTaskDashboard();
  } catch (error) {
    setStatus("task-status", error.message, true);
  }
}

async function createTask(event) {
  event.preventDefault();
  try {
    const steps = JSON.parse(byId("task-steps").value);
    await request("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: byId("task-title").value.trim(), steps }),
    });
    byId("task-form").reset();
    await loadTaskDashboard();
  } catch (error) {
    setStatus("task-status", error.message, true);
  }
}

async function createSchedule(event) {
  event.preventDefault();
  const autoApproved = byId("schedule-auto").checked;
  if (autoApproved && !window.confirm("Allow this command to run automatically on a schedule?")) return;
  try {
    await request("/api/schedules", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: byId("schedule-name").value.trim(),
        command: byId("schedule-command").value.trim(),
        interval_seconds: Number(byId("schedule-interval").value),
        auto_approved: autoApproved,
        confirm: autoApproved,
      }),
    });
    byId("schedule-form").reset();
    await loadTaskDashboard();
  } catch (error) {
    setStatus("task-status", error.message, true);
  }
}

async function automationAction(action) {
  try {
    if (action === "run-due") {
      showWorkspaceResult(await (await request("/api/automation/run-due", { method: "POST" })).json());
    } else {
      await request(`/api/automation/${action}`, { method: "POST" });
    }
    await loadTaskDashboard();
  } catch (error) {
    setStatus("task-status", error.message, true);
  }
}

function showResearchResult(value) {
  byId("research-result").textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function runResearch(fetchOnly = false) {
  const payload = fetchOnly
    ? { url: byId("research-url").value.trim() }
    : { query: byId("research-query").value.trim() };
  try {
    const response = await request(fetchOnly ? "/api/research/fetch" : "/api/research/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    showResearchResult(await response.json());
    setStatus("research-status", fetchOnly ? "Public page fetched." : "Research completed with citations.");
  } catch (error) {
    setStatus("research-status", error.message, true);
  }
}

async function loadResearchDashboard() {
  try {
    const [schedulesResponse, reportsResponse] = await Promise.all([
      request("/api/research/schedules"),
      request("/api/research/reports"),
    ]);
    const schedules = await schedulesResponse.json();
    const reports = await reportsResponse.json();
    const scheduleContainer = byId("research-schedule-list");
    scheduleContainer.replaceChildren();
    for (const schedule of schedules) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", schedule.name));
      card.append(makeElement("p", "", `${schedule.query} · every ${schedule.interval_seconds}s · last run: ${schedule.last_run || "never"}`));
      const actions = makeElement("div", "card-actions");
      const run = makeElement("button", "primary", "Run now");
      run.addEventListener("click", async () => {
        try {
          const response = await request(`/api/research/schedules/${schedule.id}/run`, { method: "POST" });
          const result = await response.json();
          setStatus("research-status", result.status === "completed" ? `Report saved: ${result.report}` : `Research failed: ${result.error}`, result.status !== "completed");
          await loadResearchDashboard();
        } catch (error) {
          setStatus("research-status", error.message, true);
        }
      });
      actions.append(run);
      const remove = makeElement("button", "danger", "Delete");
      remove.addEventListener("click", async () => {
        try {
          await request(`/api/research/schedules/${schedule.id}`, { method: "DELETE" });
          await loadResearchDashboard();
        } catch (error) {
          setStatus("research-status", error.message, true);
        }
      });
      actions.append(remove);
      card.append(actions);
      scheduleContainer.append(card);
    }
    const reportContainer = byId("research-report-list");
    reportContainer.replaceChildren();
    for (const report of reports) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", report.name));
      const view = makeElement("button", "secondary", "View report");
      view.addEventListener("click", async () => {
        try {
          const response = await request(`/api/research/reports/${report.name}`);
          showResearchResult(await response.text());
          setStatus("research-status", "Report loaded from local storage.");
        } catch (error) {
          setStatus("research-status", error.message, true);
        }
      });
      card.append(view);
      reportContainer.append(card);
    }
    if (!schedules.length) {
      scheduleContainer.append(makeElement("p", "", "No scheduled research yet."));
    }
    if (!reports.length) {
      reportContainer.append(makeElement("p", "", "No saved reports yet. Reports appear here after a research run."));
    }
  } catch (error) {
    setStatus("research-status", error.message, true);
  }
}

async function createResearchSchedule(event) {
  event.preventDefault();
  if (!window.confirm("Allow this research query to run automatically on a schedule? Only public web pages are fetched and reports stay local.")) return;
  try {
    await request("/api/research/schedules", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: byId("research-schedule-name").value.trim(),
        query: byId("research-schedule-query").value.trim(),
        interval_seconds: Number(byId("research-schedule-interval").value),
        confirm: true,
      }),
    });
    byId("research-schedule-form").reset();
    setStatus("research-status", "Scheduled research created.");
    await loadResearchDashboard();
  } catch (error) {
    setStatus("research-status", error.message, true);
  }
}

function showMediaResult(value) {
  byId("media-result").textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function loadMediaStatus() {
  try {
    const response = await request("/api/media/status");
    setStatus("media-status", JSON.stringify(await response.json()));
  } catch (error) {
    setStatus("media-status", error.message, true);
  }
}

function encodeWav(chunks, sampleRate) {
  const length = chunks.reduce((total, chunk) => total + chunk.length, 0);
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);
  const writeString = (offset, value) => {
    for (let index = 0; index < value.length; index += 1) view.setUint8(offset + index, value.charCodeAt(index));
  };
  writeString(0, "RIFF");
  view.setUint32(4, 36 + length * 2, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, length * 2, true);
  let offset = 44;
  for (const chunk of chunks) {
    for (const sample of chunk) {
      const clamped = Math.max(-1, Math.min(1, sample));
      view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
      offset += 2;
    }
  }
  return new Blob([view], { type: "audio/wav" });
}

async function runVoiceCommand() {
  const text = byId("voice-command-text").value.trim();
  if (!text) {
    setStatus("media-status", "Enter or transcribe a voice command first.", true);
    return;
  }
  const send = (confirm) => request("/api/voice/command", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, confirm }),
  });
  try {
    let response;
    try {
      response = await send(false);
    } catch (error) {
      if (!error.message.toLowerCase().includes("confirmation")) throw error;
      if (!window.confirm(`${text}\n\nAllow this action?`)) return;
      response = await send(true);
    }
    const result = await response.json();
    byId("voice-command-result").textContent = JSON.stringify(result, null, 2);
    if (result.status === "ui" && result.ui) {
      if (result.ui.type === "navigate") showView(result.ui.view);
      if (result.ui.type === "theme") {
        applyTheme(result.ui.theme);
        localStorage.setItem("theme", result.ui.theme);
      }
      if (result.ui.type === "new_chat") byId("new-chat").click();
    }
    setStatus("media-status", result.message || "Voice command finished.");
  } catch (error) {
    setStatus("media-status", error.message, true);
  }
}

async function recordVoiceCommand() {
  const modelPath = byId("media-model-path").value.trim();
  if (!modelPath) {
    setStatus("media-status", "Vosk model path is required for transcription.", true);
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || typeof AudioContext === "undefined") {
    setStatus("media-status", "This browser does not support microphone recording.", true);
    return;
  }
  if (recordVoiceCommand.recording) {
    recordVoiceCommand.recording.stop();
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const audioContext = new AudioContext();
    const sampleRate = audioContext.sampleRate;
    const source = audioContext.createMediaStreamSource(stream);
    const processor = audioContext.createScriptProcessor(4096, 1, 1);
    const chunks = [];
    processor.onaudioprocess = (event) => chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
    source.connect(processor);
    processor.connect(audioContext.destination);
    const timer = setTimeout(() => recordVoiceCommand.recording?.stop(), 30000);
    recordVoiceCommand.recording = {
      stop: () => {
        clearTimeout(timer);
        processor.onaudioprocess = null;
        stream.getTracks().forEach((track) => track.stop());
        audioContext.close();
        recordVoiceCommand.recording = null;
        void (async () => {
          try {
            setStatus("media-status", "Transcribing audio locally...");
            const form = new FormData();
            form.append("file", encodeWav(chunks, sampleRate), "voice.wav");
            form.append("model_path", modelPath);
            const response = await request("/api/media/stt-upload", { method: "POST", body: form });
            const result = await response.json();
            byId("voice-command-text").value = result.text;
            setStatus("media-status", "Transcription complete. Review the command, then run it.");
          } catch (error) {
            setStatus("media-status", error.message, true);
          }
        })();
      },
    };
    setStatus("media-status", "Recording... press Record and transcribe again to stop (30 second limit).");
  } catch (error) {
    setStatus("media-status", error.message, true);
  }
}

async function generateImage() {
  const provider = byId("image-provider").value;
  const payload = {
    prompt: byId("image-prompt").value.trim(),
    style: byId("image-style").value,
    provider,
    confirm: false,
  };
  if (!payload.prompt) {
    setStatus("media-status", "Enter an image prompt first.", true);
    return;
  }
  if (provider === "external") {
    if (!window.confirm("The prompt will be sent to an external image service. Allow this?")) return;
    payload.confirm = true;
  }
  try {
    setStatus("media-status", "Generating image...");
    const response = await request("/api/media/image/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    setStatus("media-status", `Image saved: ${result.path}`);
    await loadImages();
  } catch (error) {
    setStatus("media-status", error.message, true);
  }
}

async function loadImages() {
  try {
    const response = await request("/api/media/images");
    const images = await response.json();
    const container = byId("image-list");
    container.replaceChildren();
    for (const image of images) {
      const card = makeElement("div", "card");
      const element = makeElement("img", "", "");
      element.src = `/api/media/images/${image.name}`;
      element.alt = image.name;
      element.style.maxWidth = "240px";
      card.append(element, makeElement("p", "", image.name));
      container.append(card);
    }
    if (!images.length) container.append(makeElement("p", "", "No generated images yet."));
  } catch (error) {
    setStatus("media-status", error.message, true);
  }
}

async function mediaAction(action) {
  if (["tts", "analyze"].includes(action) && !window.confirm("Approve this media action?")) return;
  const path = byId("media-path").value.trim();
  const configurations = {
    tts: ["/api/media/tts", { text: byId("media-text").value, confirm: true }],
    stt: ["/api/media/stt", { path, model_path: byId("media-model-path").value.trim() }],
    ocr: ["/api/media/ocr", { path }],
    analyze: [
      "/api/media/analyze",
      {
        path,
        prompt: byId("media-prompt").value,
        model: byId("media-vision-model").value.trim(),
        confirm: true,
      },
    ],
  };
  const [endpoint, payload] = configurations[action];
  try {
    const response = await request(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    showMediaResult(await response.json());
    setStatus("media-status", "Media action completed.");
  } catch (error) {
    setStatus("media-status", error.message, true);
  }
}

function showEvaluationResult(value) {
  byId("evaluation-result").textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function runEvaluation() {
  try {
    const response = await request("/api/evaluation/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: byId("evaluation-model").value.trim(),
        examples: JSON.parse(byId("evaluation-examples").value),
        responses: JSON.parse(byId("evaluation-responses").value),
      }),
    });
    showEvaluationResult(await response.json());
    setStatus("evaluation-status", "Evaluation saved.");
  } catch (error) {
    setStatus("evaluation-status", error.message, true);
  }
}

async function loadProposals() {
  try {
    const response = await request("/api/evaluation/proposals");
    const proposals = await response.json();
    const container = byId("evaluation-proposals");
    container.replaceChildren();
    for (const proposal of proposals) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", `${proposal.kind}: ${proposal.status}`));
      card.append(makeElement("p", "", proposal.content));
      if (proposal.status === "pending") {
        const approve = makeElement("button", "primary", "Approve");
        approve.addEventListener("click", async () => {
          if (!window.confirm("Apply this improvement? Code/model proposals will only be marked for manual review.")) return;
          try {
            const result = await request(`/api/evaluation/proposals/${proposal.id}/approve`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ confirm: true }),
            });
            showEvaluationResult(await result.json());
            await loadProposals();
          } catch (error) {
            setStatus("evaluation-status", error.message, true);
          }
        });
        card.append(approve);
      }
      container.append(card);
    }
  } catch (error) {
    setStatus("evaluation-status", error.message, true);
  }
}

async function createProposal() {
  try {
    await request("/api/evaluation/proposals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind: byId("proposal-kind").value,
        content: byId("proposal-content").value.trim(),
        rationale: byId("proposal-rationale").value.trim(),
      }),
    });
    byId("proposal-content").value = "";
    byId("proposal-rationale").value = "";
    await loadProposals();
  } catch (error) {
    setStatus("evaluation-status", error.message, true);
  }
}

async function checkEvaluationResources() {
  try {
    showEvaluationResult(await (await request("/api/evaluation/resources")).json());
  } catch (error) {
    setStatus("evaluation-status", error.message, true);
  }
}

async function loadImprovementStatus() {
  try {
    const response = await request("/api/evaluation/improvement-loop/status");
    byId("improvement-status").textContent = JSON.stringify(await response.json(), null, 2);
  } catch (error) {
    byId("improvement-status").textContent = error.message;
  }
}

async function runImprovementLoop() {
  try {
    const response = await request("/api/evaluation/improvement-loop/run", { method: "POST" });
    const result = await response.json();
    showEvaluationResult(result);
    setStatus("evaluation-status", `Improvement loop: ${result.proposals_created} proposal draft(s), ${result.insights_logged} insight(s). Nothing applied without approval.`);
    await Promise.all([loadProposals(), loadImprovementStatus()]);
  } catch (error) {
    setStatus("evaluation-status", error.message, true);
  }
}

async function improvementLoopAction(action) {
  try {
    if (action === "start") {
      if (!window.confirm("Start the automatic improvement loop? It only drafts proposals and insights; it never applies changes without your approval.")) return;
    }
    const response = await request(`/api/evaluation/improvement-loop/${action}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirm: action === "start" }),
    });
    setStatus("evaluation-status", `Automatic improvement loop status: ${(await response.json()).status}`);
    await loadImprovementStatus();
  } catch (error) {
    setStatus("evaluation-status", error.message, true);
  }
}

function applyMathScale() {
  const percent = Number(localStorage.getItem("math-scale") || 100);
  document.documentElement.style.setProperty("--math-scale", String(percent / 100));
  byId("math-scale-value").textContent = `${percent}%`;
}

function initMathScale() {
  const slider = byId("math-scale");
  slider.value = localStorage.getItem("math-scale") || 100;
  applyMathScale();
  slider.addEventListener("input", () => {
    localStorage.setItem("math-scale", slider.value);
    applyMathScale();
  });
}

function renderMathPreview() {
  const preview = byId("math-preview");
  if (!window.katex) {
    preview.textContent = "KaTeX failed to load.";
    return;
  }
  try {
    preview.innerHTML = katex.renderToString(byId("math-tex").value, {
      throwOnError: false,
      displayMode: byId("math-display").checked,
    });
  } catch (error) {
    preview.textContent = error.message;
  }
}

async function copyLatex() {
  try {
    await navigator.clipboard.writeText(byId("math-tex").value);
    setStatus("math-status-line", "LaTeX copied to clipboard.");
  } catch (error) {
    setStatus("math-status-line", error.message, true);
  }
}

async function extractMathFromPhoto() {
  const input = byId("math-image");
  if (!input.files.length) {
    setStatus("math-status-line", "Choose a formula photo first.", true);
    return;
  }
  const form = new FormData();
  form.append("file", input.files[0]);
  try {
    setStatus("math-status-line", "Extracting formula... this can take a while on CPU.");
    const response = await request("/api/math/from-image", { method: "POST", body: form });
    const result = await response.json();
    byId("math-tex").value = result.latex;
    renderMathPreview();
    setStatus("math-status-line", "Formula extracted. Review the LaTeX above.");
  } catch (error) {
    const disabled = error.message.toLowerCase().includes("math ocr is disabled");
    setStatus("math-status-line", disabled ? `Info: ${error.message}` : error.message, !disabled);
  }
}

async function mathOcrStatus() {
  try {
    const response = await request("/api/math/status");
    setStatus("math-status-line", JSON.stringify(await response.json()));
  } catch (error) {
    setStatus("math-status-line", error.message, true);
  }
}

function dashboardCard(title, lines) {
  const card = makeElement("div", "card");
  card.append(makeElement("h4", "", title));
  for (const line of lines) card.append(makeElement("p", "", line));
  return card;
}

async function loadDashboard() {
  try {
    const [liveResponse, snapshotsResponse] = await Promise.all([
      request("/api/dashboard"),
      request("/api/dashboard/snapshots"),
    ]);
    const data = await liveResponse.json();
    const snapshots = await snapshotsResponse.json();
    const container = byId("dashboard-cards");
    container.replaceChildren();
    container.append(dashboardCard("System", [
      `Status: ${data.system.status}`,
      `Ollama connected: ${data.system.ollama_connected}`,
      `Generated at: ${data.generated_at}`,
    ]));
    container.append(dashboardCard("Hardware", [
      `RAM: ${data.hardware.ram_total_gb} GB total, ${data.hardware.ram_available_gb} GB available`,
      `Recommended model: ${data.hardware.recommended_model}`,
      `Context length: ${data.hardware.recommended_context_length}`,
    ]));
    container.append(dashboardCard("Tasks and research", [
      `Active tasks: ${data.tasks.active}`,
      `Command schedules: ${data.tasks.schedules}`,
      `Scheduled research: ${data.research.schedules}`,
      `Saved reports: ${data.research.reports}`,
    ]));
    container.append(dashboardCard("Backups and activity", [
      `Available backups: ${data.backups.count}`,
      `Recent activity entries: ${data.activity.entries}`,
    ]));
    container.append(dashboardCard("Improvement", [
      `Pending proposals: ${data.improvement.pending_proposals}`,
      `Accuracy trend: ${data.improvement.accuracy_trend}`,
    ]));
    const snapshotContainer = byId("dashboard-snapshot-list");
    snapshotContainer.replaceChildren();
    for (const snapshot of snapshots) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", snapshot.name));
      const view = makeElement("button", "secondary", "View snapshot");
      view.addEventListener("click", async () => {
        try {
          const response = await request(`/api/dashboard/snapshots/${snapshot.name}`);
          byId("dashboard-result").textContent = await response.text();
        } catch (error) {
          setStatus("dashboard-status", error.message, true);
        }
      });
      card.append(view);
      snapshotContainer.append(card);
    }
    if (!snapshots.length) snapshotContainer.append(makeElement("p", "", "No snapshots saved yet."));
    setStatus("dashboard-status", "Dashboard updated.");
  } catch (error) {
    setStatus("dashboard-status", error.message, true);
  }
}

async function saveDashboardSnapshot() {
  try {
    const response = await request("/api/dashboard/snapshot", { method: "POST" });
    const result = await response.json();
    setStatus("dashboard-status", `Snapshot saved: ${result.name}`);
    await loadDashboard();
  } catch (error) {
    setStatus("dashboard-status", error.message, true);
  }
}

async function loadBackups() {
  try {
    const [backupsResponse, activityResponse] = await Promise.all([
      request("/api/backups"),
      request("/api/activity"),
    ]);
    const backups = await backupsResponse.json();
    const activity = await activityResponse.json();
    const container = byId("backup-list");
    container.replaceChildren();
    if (!backups.length) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", "No backups yet"), makeElement("p", "", "Create a backup or wait for the daily schedule."));
      container.append(card);
    }
    for (const backup of backups) {
      const card = makeElement("div", "card");
      card.append(makeElement("h4", "", backup.name));
      card.append(makeElement("p", "", `${formatBytes(backup.size)} · ${new Date(backup.created_at).toLocaleString()}`));
      const restore = makeElement("button", "secondary", "Restore");
      restore.addEventListener("click", () => restoreBackup(backup.name));
      card.append(restore);
      container.append(card);
    }
    byId("activity-log").textContent = JSON.stringify(activity, null, 2);
    setStatus("backup-status", `${backups.length} backup(s) and ${activity.length} activity entries.`);
  } catch (error) {
    setStatus("backup-status", error.message, true);
  }
}

async function createBackup() {
  try {
    await request("/api/backups/create", { method: "POST" });
    setStatus("backup-status", "Backup created locally.");
    await loadBackups();
  } catch (error) {
    setStatus("backup-status", error.message, true);
  }
}

async function restoreBackup(filename) {
  if (!window.confirm(`Restore ${filename}? Current data will be overwritten.`)) return;
  try {
    await request(`/api/backups/${encodeURIComponent(filename)}/restore`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, confirm: true }),
    });
    setStatus("backup-status", "Backup restored.");
    await loadBackups();
  } catch (error) {
    setStatus("backup-status", error.message, true);
  }
}

async function pullModel(model) {
  if (!window.confirm(`Download ${model}? This uses internet and disk space. Continue only if you approve.`)) return;
  setStatus("model-status", `Downloading ${model}...`);
  try {
    const response = await request("/api/models/pull", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model, confirm: true }),
    });
    await readNdjson(response, (item) => {
      if (item.error) throw new Error(item.error);
      if (item.status) setStatus("model-status", `${model}: ${item.status}`);
    });
    await loadModels();
  } catch (error) {
    setStatus("model-status", error.message, true);
  }
}

async function deleteModel(model) {
  if (!window.confirm(`Delete ${model} from this computer? This cannot be undone without downloading it again.`)) return;
  try {
    await request("/api/models/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model, confirm: true }),
    });
    await loadModels();
  } catch (error) {
    setStatus("model-status", error.message, true);
  }
}

async function saveSettings(event) {
  event.preventDefault();
  const payload = {
    ai_name: byId("settings-ai-name").value.trim(),
    owner_name: byId("settings-owner-name").value.trim(),
    language: byId("settings-language").value,
    default_model: byId("settings-default-model").value,
    context_length: Number(byId("settings-context-length").value),
    mode: byId("settings-mode").value,
    response_length: byId("settings-response-length").value,
    personality: byId("settings-personality").value.trim(),
    system_instructions: byId("settings-system-instructions").value.trim(),
    image_external_enabled: byId("settings-image-external").checked,
  };
  try {
    const response = await request("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.settings = await response.json();
    byId("brand-name").textContent = state.settings.ai_name;
    document.title = `${state.settings.ai_name} - Private local AI`;
    setStatus("settings-status", "Settings saved locally.");
  } catch (error) {
    setStatus("settings-status", error.message, true);
  }
}

const voiceState = { recognition: null, listening: false };

function setVoiceListening(listening) {
  voiceState.listening = listening;
  const button = byId("voice-input-button");
  button.classList.toggle("recording", listening);
  button.textContent = listening ? "⏹" : "🎤";
  const label = listening ? "Stop voice typing" : "Start voice typing";
  button.setAttribute("aria-label", label);
  button.title = label;
}

function initVoiceInput() {
  const button = byId("voice-input-button");
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    button.addEventListener("click", () => {
      setStatus(
        "chat-status",
        "This browser does not support voice typing. Use Chrome/Edge, or the Media panel Vosk transcription for offline use.",
        true,
      );
    });
    return;
  }
  button.addEventListener("click", () => {
    if (voiceState.listening) {
      voiceState.recognition?.stop();
      return;
    }
    const recognition = new SpeechRecognition();
    voiceState.recognition = recognition;
    recognition.lang = byId("voice-lang").value;
    recognition.interimResults = true;
    recognition.continuous = false;
    let finalText = "";
    recognition.onstart = () => {
      setVoiceListening(true);
      const language = byId("voice-lang").selectedOptions[0].textContent;
      setStatus("chat-status", `Listening in ${language}... speak now. Your browser's speech service may process the audio.`);
    };
    recognition.onresult = (event) => {
      let interim = "";
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const transcript = event.results[index][0].transcript;
        if (event.results[index].isFinal) finalText += transcript;
        else interim += transcript;
      }
      byId("message-input").value = (finalText || interim).trim();
    };
    recognition.onerror = (event) => {
      setVoiceListening(false);
      setStatus("chat-status", `Voice error: ${event.error}. Check microphone permission and try again.`, true);
    };
    recognition.onend = () => {
      setVoiceListening(false);
      if (finalText) {
        const input = byId("message-input");
        input.value = finalText.trim();
        setStatus("chat-status", "Speech converted to text. Press Enter to send, or edit first.");
        input.focus();
      }
    };
    try {
      recognition.start();
    } catch (error) {
      setStatus("chat-status", error.message, true);
    }
  });
}

function initNavSearch() {
  const input = byId("nav-search");
  input.addEventListener("input", () => {
    const query = input.value.trim().toLowerCase();
    document.querySelectorAll(".main-nav button").forEach((button) => {
      button.hidden = query !== "" && !button.textContent.toLowerCase().includes(query);
    });
    document.querySelectorAll(".nav-group").forEach((group) => {
      let hasVisible = false;
      let sibling = group.nextElementSibling;
      while (sibling && !sibling.classList.contains("nav-group")) {
        if (sibling.tagName === "BUTTON" && !sibling.hidden) hasVisible = true;
        sibling = sibling.nextElementSibling;
      }
      group.hidden = query !== "" && !hasVisible;
    });
  });
}

function bindEvents() {
  document.querySelectorAll(".main-nav button").forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.view));
  });
  byId("new-chat").addEventListener("click", () => {
    if (state.streaming) state.abortController?.abort();
    state.currentConversationId = null;
    state.messages = [];
    renderMessages();
    setStatus("chat-status", "New conversation started.");
    byId("message-input").focus();
  });
  byId("send-button").addEventListener("click", sendMessage);
  byId("stop-button").addEventListener("click", () => state.abortController?.abort());
  byId("message-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage();
    }
  });
  byId("theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    localStorage.setItem("theme", next);
  });
  byId("sidebar-toggle").addEventListener("click", () => document.body.classList.add("sidebar-hidden"));
  byId("menu-toggle").addEventListener("click", () => document.body.classList.toggle("sidebar-hidden"));
  byId("settings-form").addEventListener("submit", saveSettings);
  byId("refresh-models").addEventListener("click", loadModels);
  byId("refresh-hardware").addEventListener("click", loadHardware);
  byId("refresh-history").addEventListener("click", loadConversations);
  byId("memory-form").addEventListener("submit", addMemory);
  byId("memory-search-button").addEventListener("click", () => loadMemories(byId("memory-search").value));
  byId("memory-export").addEventListener("click", exportMemories);
  byId("knowledge-form").addEventListener("submit", addKnowledge);
  byId("knowledge-search-button").addEventListener("click", () => loadKnowledge(byId("knowledge-search").value));
  byId("document-upload-button").addEventListener("click", uploadDocument);
  byId("document-process").addEventListener("click", () => processDocument(false));
  byId("document-batch").addEventListener("click", () => processDocument(true));
  byId("document-search-button").addEventListener("click", searchDocuments);
  byId("document-summarize").addEventListener("click", summarizeDocument);
  byId("document-parse").addEventListener("click", parseDocumentQuestions);
  byId("document-parse-pdf").addEventListener("click", parsePdfQuestions);
  byId("document-extract-images").addEventListener("click", extractPdfImages);
  initQuickMenu();
  byId("workspace-list").addEventListener("click", workspaceList);
  byId("workspace-load").addEventListener("click", workspaceRead);
  byId("workspace-preview").addEventListener("click", workspacePreview);
  byId("workspace-write").addEventListener("click", workspaceWrite);
  byId("workspace-delete").addEventListener("click", workspaceDelete);
  byId("workspace-run").addEventListener("click", workspaceCommand);
  byId("git-status").addEventListener("click", () => gitAction("status"));
  byId("git-diff").addEventListener("click", () => gitAction("diff"));
  byId("git-log").addEventListener("click", () => gitAction("log"));
  byId("git-branch-create").addEventListener("click", createGitBranch);
  byId("git-commit").addEventListener("click", commitGitFiles);
  byId("task-refresh").addEventListener("click", loadTaskDashboard);
  byId("task-form").addEventListener("submit", createTask);
  byId("task-autoplan").addEventListener("click", autoPlanTask);
  byId("schedule-form").addEventListener("submit", createSchedule);
  byId("automation-due").addEventListener("click", () => automationAction("run-due"));
  byId("automation-start").addEventListener("click", () => automationAction("start"));
  byId("automation-stop").addEventListener("click", () => automationAction("stop"));
  byId("research-run").addEventListener("click", () => runResearch(false));
  byId("research-fetch").addEventListener("click", () => runResearch(true));
  byId("research-schedule-form").addEventListener("submit", createResearchSchedule);
  byId("research-schedules-refresh").addEventListener("click", loadResearchDashboard);
  byId("backup-create").addEventListener("click", createBackup);
  byId("backup-refresh").addEventListener("click", loadBackups);
  byId("media-tts").addEventListener("click", () => mediaAction("tts"));
  byId("media-stt").addEventListener("click", () => mediaAction("stt"));
  byId("media-ocr").addEventListener("click", () => mediaAction("ocr"));
  byId("media-analyze").addEventListener("click", () => mediaAction("analyze"));
  byId("voice-command-run").addEventListener("click", runVoiceCommand);
  byId("voice-command-record").addEventListener("click", recordVoiceCommand);
  byId("image-generate").addEventListener("click", generateImage);
  byId("images-refresh").addEventListener("click", loadImages);
  byId("dashboard-snapshot").addEventListener("click", saveDashboardSnapshot);
  byId("dashboard-refresh").addEventListener("click", loadDashboard);
  byId("math-render").addEventListener("click", renderMathPreview);
  byId("math-copy").addEventListener("click", copyLatex);
  byId("math-extract").addEventListener("click", extractMathFromPhoto);
  byId("math-status").addEventListener("click", mathOcrStatus);
  byId("math-tex").addEventListener("input", renderMathPreview);
  byId("math-display").addEventListener("change", renderMathPreview);
  initMathScale();
  initNavSearch();
  initVoiceInput();
  byId("evaluation-run").addEventListener("click", runEvaluation);
  byId("proposal-create").addEventListener("click", createProposal);
  byId("evaluation-resources").addEventListener("click", checkEvaluationResources);
  byId("improvement-run").addEventListener("click", runImprovementLoop);
  byId("improvement-start").addEventListener("click", () => improvementLoopAction("start"));
  byId("improvement-stop").addEventListener("click", () => improvementLoopAction("stop"));
  byId("improvement-refresh").addEventListener("click", loadImprovementStatus);
}

async function init() {
  initTheme();
  bindEvents();
  try {
    await loadSettings();
  } catch (error) {
    setStatus("settings-status", error.message, true);
  }
  await Promise.all([
    loadHealth(),
    loadHardware(),
    loadModels(),
    loadConversations(),
    loadMemories(),
    loadKnowledge(),
    loadTaskDashboard(),
    loadResearchDashboard(),
    loadMediaStatus(),
    loadProposals(),
    loadImprovementStatus(),
    loadBackups(),
    loadImages(),
    loadDashboard(),
  ]);
  setInterval(() => {
    if (byId("view-dashboard").classList.contains("active")) loadDashboard();
  }, 30000);
}

init();
