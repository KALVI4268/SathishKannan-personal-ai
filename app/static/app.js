const byId = (id) => document.getElementById(id);

const state = {
  settings: null,
  modelsData: null,
  hardware: null,
  messages: [],
  streaming: false,
  abortController: null,
};

const viewDetails = {
  chat: ["Chat", "Offline local conversation"],
  models: ["Models", "Install, recommend, and remove local models"],
  settings: ["Settings", "Identity, language, and inference preferences"],
  hardware: ["Hardware", "Detected resources and safe model choices"],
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
  byId("theme-toggle").textContent = theme === "dark" ? "Light mode" : "Dark mode";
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
}

function showWelcome() {
  const container = byId("messages");
  container.replaceChildren();
  const welcome = makeElement("div", "welcome");
  welcome.append(
    makeElement("h2", "", `Welcome, ${state.settings?.owner_name || "Sathish"}`),
    makeElement("p", "", "Start a private conversation with a model running on this computer."),
    makeElement("p", "", "Install Ollama and a small model from the Models page before sending a message."),
  );
  container.append(welcome);
}

async function loadHealth() {
  try {
    const response = await request("/api/health");
    const data = await response.json();
    const status = byId("ollama-status");
    status.textContent = data.ollama_connected ? "Ollama connected" : "Ollama not running";
    status.className = `status-dot ${data.ollama_connected ? "connected" : "disconnected"}`;
  } catch (error) {
    const status = byId("ollama-status");
    status.textContent = "Server unavailable";
    status.className = "status-dot disconnected";
    setStatus("chat-status", error.message, true);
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
    const title = makeElement("h4", "", model.name);
    card.append(title);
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
    chatSelect.append(makeElement("option", "", "Install a model first"));
    chatSelect.firstChild.value = "";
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
  byId("settings-context-length").value = String(state.settings.context_length);
  byId("settings-mode").value = state.settings.mode;
  byId("settings-response-length").value = state.settings.response_length;
  byId("settings-personality").value = state.settings.personality;
  byId("settings-system-instructions").value = state.settings.system_instructions;
  byId("mode-select").value = state.settings.mode;
  byId("brand-name").textContent = state.settings.ai_name;
  document.title = `${state.settings.ai_name} - Private local AI`;
}

function appendMessage(role, content) {
  const container = byId("messages");
  container.querySelector(".welcome")?.remove();
  const bubble = makeElement("div", `message ${role}`);
  const label = role === "user" ? "You" : state.settings?.ai_name || "AI";
  const text = makeElement("span", "message-content", content);
  bubble.append(makeElement("span", "message-label", label), text);
  container.append(bubble);
  container.scrollTop = container.scrollHeight;
  return { bubble, text };
}

async function sendMessage() {
  if (state.streaming) return;
  const input = byId("message-input");
  const content = input.value.trim();
  if (!content) return;
  const model = byId("model-select").value;
  if (!model) {
    setStatus("chat-status", "Install a model from the Models page first.", true);
    return;
  }
  const history = [...state.messages, { role: "user", content }];
  state.messages = history;
  input.value = "";
  appendMessage("user", content);
  const assistant = { role: "assistant", content: "" };
  state.messages.push(assistant);
  const assistantView = appendMessage("assistant", "");
  state.streaming = true;
  state.abortController = new AbortController();
  byId("send-button").disabled = true;
  byId("stop-button").hidden = false;
  setStatus("chat-status", "Waiting for the local model...");
  try {
    const response = await request("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        messages: history,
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
        assistantView.text.textContent = assistant.content;
        byId("messages").scrollTop = byId("messages").scrollHeight;
      }
    });
    if (!assistant.content) {
      state.messages = state.messages.filter((message) => message !== assistant);
      assistantView.bubble.remove();
      setStatus("chat-status", "The model returned an empty response.", true);
    } else {
      setStatus("chat-status", "Response complete.");
    }
  } catch (error) {
    if (!assistant.content) {
      state.messages = state.messages.filter((message) => message !== assistant);
      assistantView.bubble.remove();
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
    setStatus("model-status", `${model} download complete.`);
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
    setStatus("model-status", `${model} deleted.`);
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

function bindEvents() {
  document.querySelectorAll(".main-nav button").forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.view));
  });
  byId("new-chat").addEventListener("click", () => {
    if (state.streaming) state.abortController?.abort();
    state.messages = [];
    showWelcome();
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
}

async function init() {
  initTheme();
  bindEvents();
  try {
    await loadSettings();
  } catch (error) {
    setStatus("settings-status", error.message, true);
  }
  await Promise.all([loadHealth(), loadHardware(), loadModels()]);
}

init();
