const BASE = "";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }
  if (!res.ok) {
    throw new Error(data?.detail || data?.error || `HTTP ${res.status}`);
  }
  return data;
}

export const api = {
  getState: () => request("/api/state"),
  switchMode: (mode) => request("/api/mode", { method: "POST", body: JSON.stringify({ mode }) }),
  setKillSwitch: (active) =>
    request("/api/kill-switch", { method: "POST", body: JSON.stringify({ active }) }),
  toggleWatcher: (enabled) =>
    request("/api/watcher/toggle", { method: "POST", body: JSON.stringify({ enabled }) }),
  triggerWatcher: () => request("/api/watcher/trigger", { method: "POST" }),
  injectEmail: (payload) =>
    request("/api/sandbox/inject-email", { method: "POST", body: JSON.stringify(payload) }),
  createSandboxEvent: (payload) =>
    request("/api/sandbox/create-event", { method: "POST", body: JSON.stringify(payload) }),
  deleteSandboxEvent: (eventId) =>
    request(`/api/sandbox/events/${encodeURIComponent(eventId)}`, { method: "DELETE" }),
  setSandboxEmailRead: (emailId, is_unread) =>
    request(`/api/sandbox/emails/${encodeURIComponent(emailId)}/read`, {
      method: "POST",
      body: JSON.stringify({ is_unread }),
    }),
  deleteSandboxEmail: (emailId) =>
    request(`/api/sandbox/emails/${encodeURIComponent(emailId)}`, { method: "DELETE" }),
  resetSandbox: (auto_process = true) =>
    request(`/api/sandbox/reset?auto_process=${auto_process}`, { method: "POST" }),
  resetWorkingMemory: () =>
    request("/api/persistence/reset-memory", { method: "POST" }),
  editHitl: (actionId, payload) =>
    request(`/api/hitl/${actionId}`, { method: "PUT", body: JSON.stringify({ payload }) }),
  decideHitl: (actionId, approval_status, action_type = null) =>
    request(`/api/hitl/${actionId}/decision`, {
      method: "POST",
      body: JSON.stringify({ approval_status, action_type }),
    }),
  getChatHistory: (thread_id) =>
    request(`/api/chat/history?thread_id=${encodeURIComponent(thread_id)}`),
  sendChat: (message, thread_id) =>
    request("/api/chat", { method: "POST", body: JSON.stringify({ message, thread_id }) }),
  streamChat: async (message, thread_id, onStep) => {
    const res = await fetch(`${BASE}/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, thread_id }),
    });
    if (!res.ok || !res.body) {
      throw new Error(`HTTP ${res.status}`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResult = null;
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const evt = JSON.parse(line);
        if (evt.type === "step" && onStep) {
          onStep(evt.run_trace);
        } else if (evt.type === "done") {
          finalResult = evt.result;
        } else if (evt.type === "error") {
          throw new Error(evt.error || "Stream failed");
        }
      }
    }
    if (buffer.trim()) {
      try {
        const evt = JSON.parse(buffer.trim());
        if (evt.type === "done") finalResult = evt.result;
      } catch {
        // ignore partial tail
      }
    }
    if (!finalResult) {
      return {
        reply: "⚠️ Something went wrong while processing your request. Please try again shortly.",
        error: true,
      };
    }
    return finalResult;
  },
  updateSettings: (settings) =>
    request("/api/settings", { method: "POST", body: JSON.stringify(settings) }),
  getGoogleOAuthStatus: () => request("/api/oauth/google/status"),
  startGoogleOAuth: () => request("/api/oauth/google/start"),
  exchangeGoogleOAuth: (payload) =>
    request("/api/oauth/google/exchange", { method: "POST", body: JSON.stringify(payload) }),
  disconnectGoogleOAuth: () =>
    request("/api/oauth/google/disconnect", { method: "POST" }),
  refreshLiveWorkspace: () => request("/api/live/refresh", { method: "POST" }),
  clearUpcomingEvents: (days = 4) =>
    request(`/api/calendar/clear-upcoming?days=${days}`, { method: "POST" }),
  clearAgentNotifications: () =>
    request("/api/notifications/clear", { method: "POST" }),
  getRagStatus: () => request("/api/rag/status"),
  clearRagData: () => request("/api/rag/clear", { method: "POST" }),
  fullResetWorkspace: () => request("/api/workspace/full-reset", { method: "POST" }),
  syncRagEmails: (limit = 20, email_addresses = []) =>
    request("/api/rag/sync", {
      method: "POST",
      body: JSON.stringify({ limit, email_addresses }),
    }),
  getMessagingStatus: (verify = false) =>
    request(`/api/integrations/messaging/status?verify_remote=${verify}`),
  setupTelegram: (payload) =>
    request("/api/integrations/telegram/setup", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  testTelegram: () => request("/api/integrations/telegram/test", { method: "POST" }),
  saveMessagingPreferences: (payload) =>
    request("/api/integrations/messaging/preferences", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  launchPhoenix: () => request("/api/telemetry/phoenix/launch", { method: "POST" }),
  exportTraces: () => request("/api/telemetry/export", { method: "POST" }),
  clearTraces: () => request("/api/telemetry/clear", { method: "POST" }),
  runTests: (suite) =>
    request("/api/tests/run", { method: "POST", body: JSON.stringify({ suite }) }),
  runTestsStream: async (suite, onEvent) => {
    const res = await fetch("/api/tests/run/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ suite }),
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const err = await res.json();
        detail = err?.detail || detail;
      } catch {
        // ignore parse failure
      }
      throw new Error(detail);
    }
    const reader = res.body?.getReader();
    if (!reader) return null;
    const decoder = new TextDecoder();
    let buffer = "";
    let finalEv = null;
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const raw of lines) {
        const trimmed = raw.trim();
        if (!trimmed) continue;
        const ev = JSON.parse(trimmed);
        if (onEvent) onEvent(ev);
        if (ev.type === "done") finalEv = ev;
      }
    }
    if (buffer.trim()) {
      const ev = JSON.parse(buffer.trim());
      if (onEvent) onEvent(ev);
      if (ev.type === "done") finalEv = ev;
    }
    return finalEv;
  },
};
