export default function HistoryList({ rows, currentId, onOpen }) {
  return (
    <div className="card">
      <h2>History</h2>
      {rows.length === 0 ? (
        <p className="muted small">No runs yet.</p>
      ) : (
        <ul className="history">
          {rows.map((r) => (
            <li key={r.run_id} className={r.run_id === currentId ? "current" : ""}>
              <button className="history-row" onClick={() => onOpen(r.run_id)}>
                <span className="history-title">{r.title || "Reading..."}{r.company ? ` · ${r.company}` : ""}</span>
                <span className="history-meta">
                  <span className={`badge badge-${r.status}`}>{r.status}</span>
                  <span className="muted small">{new Date(r.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
