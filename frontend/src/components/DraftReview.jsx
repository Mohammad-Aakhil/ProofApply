import { useState } from "react";
import { api } from "../api.js";

// Each bullet sits next to the work item it claims to come from.
export default function DraftReview({ values, workItems, status, reviewing, onDecide, runId }) {
  const [comment, setComment] = useState("");
  const { draft, dropped = [], check_history = [] } = values;
  const caught = check_history.flatMap((c) => c.problems.map((p) => ({ ...p, attempt: c.attempt })));

  return (
    <div className="card">
      <div className="row-between">
        <h2>Draft</h2>
        {status === "running" && <span className="muted small">updating...</span>}
      </div>
      <p className="summary">{draft.summary}</p>
      <div className="bullets">
        {draft.bullets.map((b, i) => {
          const item = workItems[b.evidence_id];
          return (
            <div key={i} className="bullet-row">
              <div className="bullet-text">{b.text}</div>
              <div className="evidence">
                <span className="ev-id">{b.evidence_id}</span>
                {item ? <><strong>{item.title}</strong> · {item.company}<br />{item.text}</> : <em>No such work item</em>}
              </div>
            </div>
          );
        })}
      </div>

      {caught.length > 0 && (
        <details className="caught" open>
          <summary>Caught by the claim check ({caught.length})</summary>
          <ul>{caught.map((p, i) => <li key={i}>Try {p.attempt}: {p.detail}</li>)}</ul>
        </details>
      )}
      {dropped.length > 0 && (
        <div className="alert alert-warn">
          <strong>Dropped after 3 tries (not proven):</strong>
          <ul>{dropped.map((d, i) => <li key={i}>{d.text} <span className="muted">({d.why.join("; ")})</span></li>)}</ul>
        </div>
      )}

      {reviewing && (
        <div className="review">
          <textarea className="comment" placeholder="Optional: what should change? (used when you send it back)"
            value={comment} onChange={(e) => setComment(e.target.value)} />
          <div className="actions">
            <button className="btn btn-primary" onClick={() => onDecide({ action: "approve" })}>Approve and save</button>
            <button className="btn btn-ghost" disabled={!comment.trim()}
              onClick={() => { onDecide({ action: "revise", comment }); setComment(""); }}>
              Send back with comment
            </button>
          </div>
        </div>
      )}
      {status === "saved" && values.saved && (
        <div className="alert alert-ok">
          Saved. Download: <a href={api.downloadUrl(runId, "md")}>Markdown</a> · <a href={api.downloadUrl(runId, "docx")}>Word (.docx)</a>
        </div>
      )}
    </div>
  );
}
