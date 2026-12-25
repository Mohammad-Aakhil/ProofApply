// Small wrappers around the FastAPI endpoints. Vite proxies /api to port 8010.
async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* not JSON */ }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

export const api = {
  config: () => request("/api/config"),
  samples: () => request("/api/samples"),
  profile: () => request("/api/profile"),
  history: () => request("/api/history"),
  startRun: (jd_text) => request("/api/runs", { method: "POST", body: JSON.stringify({ jd_text }) }),
  snapshot: (id) => request(`/api/runs/${id}`),
  resume: (id, decision) => request(`/api/runs/${id}/resume`, { method: "POST", body: JSON.stringify(decision) }),
  downloadUrl: (id, fmt) => `/api/runs/${id}/download/${fmt}`,
};

// Live step events (Server-Sent Events). The server ends the stream when the
// run pauses or finishes; we close first so the browser does not auto-reconnect.
export function watchRun(id, after, onEvent) {
  const source = new EventSource(`/api/runs/${id}/events?after=${after}`);
  const terminal = new Set(["paused", "done", "stopped", "error"]);
  source.onmessage = (msg) => {
    const event = JSON.parse(msg.data);
    if (terminal.has(event.type)) source.close();
    onEvent(event);
  };
  source.onerror = () => {
    source.close();
    onEvent({ type: "connection_lost" });
  };
  return () => source.close();
}
