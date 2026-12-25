// Shows the graph's steps and a timeline of what really happened, including
// the loop back from check_claims to write_draft when a claim fails.
const STEPS = [
  ["read_jd", "Read job"],
  ["check_rules", "Fit rules"],
  ["find_evidence", "Find evidence"],
  ["write_draft", "Write draft"],
  ["check_claims", "Check claims"],
  ["human_review", "Your review"],
  ["save", "Save"],
];

function stepState(name, events, values, status) {
  const ended = events.some((e) => e.type === "step_end" && e.step === name);
  const lastStart = [...events].reverse().find((e) => e.type === "step_start");
  if (status === "running" && lastStart?.step === name) return "active";
  if (name === "human_review" && status === "paused" && values.draft) return "waiting";
  if (name === "save" && values.saved) return "done";
  if (ended) return "done";
  // After a reload we have no events, so fall back to the saved values.
  const fromValues = { read_jd: "job", check_rules: "fit", find_evidence: "evidence", write_draft: "draft", check_claims: "check_history" };
  if (values[fromValues[name]]) return "done";
  if (name === "human_review" && values.decision) return "done";
  return "todo";
}

function timeline(events) {
  const rows = [];
  let attempt = 0;
  for (const e of events) {
    if (e.type !== "step_end") continue;
    if (e.step === "write_draft") {
      attempt = e.result.attempts;
      rows.push({ kind: "ok", text: `Draft written (try ${attempt})` });
    } else if (e.step === "check_claims") {
      const n = e.result.problems.length;
      rows.push(n
        ? { kind: "loop", text: `${n} claim problem${n > 1 ? "s" : ""} found -> back to write_draft`, details: e.result.problems.map((p) => p.detail) }
        : { kind: "ok", text: "All claims proven" });
    } else if (e.step === "drop_unproven") {
      rows.push({ kind: "warn", text: `Still failing after 3 tries: dropped ${e.result.dropped.length} unproven item(s)` });
    } else if (e.step === "human_review" && e.result.decision === "revise") {
      rows.push({ kind: "loop", text: "You sent it back -> rewriting with your comment" });
    } else if (e.step === "read_jd") {
      rows.push({ kind: "ok", text: `Read: ${e.result.job.title} at ${e.result.job.company}` });
    } else if (e.step === "check_rules") {
      rows.push({ kind: "ok", text: `Fit rules: ${e.result.fit.verdict}` });
    } else if (e.step === "find_evidence") {
      rows.push({ kind: "ok", text: `Evidence found for ${e.result.evidence.filter((x) => x.evidence_id).length} skill(s), ${e.result.gaps.length} gap(s)` });
    } else if (e.step === "save") {
      rows.push({ kind: "ok", text: "Saved to output/ and history" });
    }
  }
  return rows;
}

export default function StepTracker({ events, values, status }) {
  const rows = timeline(events);
  const looped = rows.some((r) => r.kind === "loop");
  const label = { running: "Running", paused: "Waiting for you", saved: "Saved", stopped: "Stopped", error: "Error" }[status] || "";
  return (
    <div className="card">
      <div className="row-between">
        <h2>Steps</h2>
        <span className={`badge badge-${status}`}>{status === "running" && <span className="spinner" />}{label}</span>
      </div>
      <ol className="steps">
        {STEPS.map(([name, title]) => {
          const state = stepState(name, events, values, status);
          return (
            <li key={name} className={`step step-${state}`}>
              <span className="dot" />
              <span>{title}</span>
              {name === "write_draft" && values.attempts > 1 && <span className="tries">try {values.attempts}</span>}
            </li>
          );
        })}
      </ol>
      {looped && <p className="loop-note">The claim check sent a draft back. That loop is the point: unproven claims never reach you.</p>}
      {rows.length > 0 && (
        <ul className="timeline">
          {rows.map((r, i) => (
            <li key={i} className={`tl tl-${r.kind}`}>
              <span className="tl-icon">{r.kind === "loop" ? "↺" : r.kind === "warn" ? "!" : "✓"}</span>
              <div>
                <div>{r.text}</div>
                {r.details && <ul className="tl-details">{r.details.map((d, j) => <li key={j}>{d}</li>)}</ul>}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
