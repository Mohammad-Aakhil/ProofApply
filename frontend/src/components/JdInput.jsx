import { useState } from "react";

export default function JdInput({ samples, onStart, busy }) {
  const [text, setText] = useState("");
  return (
    <div className="card">
      <h2>Job description</h2>
      <div className="samples">
        {samples.map((s) => (
          <button key={s.id} className="btn btn-ghost" onClick={() => setText(s.text)} disabled={busy}>
            {s.label}
          </button>
        ))}
      </div>
      <textarea
        className="jd"
        placeholder="Paste the full job description here..."
        value={text}
        onChange={(e) => setText(e.target.value)}
        disabled={busy}
      />
      <div className="row-between">
        <span className="muted small">{text.length} characters</span>
        <button className="btn btn-primary" onClick={() => onStart(text)} disabled={busy || !text.trim()}>
          {busy ? "Working..." : "Check fit and draft"}
        </button>
      </div>
    </div>
  );
}
