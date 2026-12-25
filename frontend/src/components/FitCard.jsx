export default function FitCard({ fit, job, gaps = [], evidence = [] }) {
  return (
    <div className="card">
      <div className="row-between">
        <h2>{job ? `${job.title} · ${job.company}` : "Fit"}</h2>
        <span className={`badge verdict-${fit.verdict}`}>{fit.verdict}</span>
      </div>
      <ul className="reasons">
        {fit.reasons.map((r, i) => (
          <li key={i} className={`reason reason-${r.level}`}>{r.text}</li>
        ))}
      </ul>
      {evidence.length > 0 && (
        <div className="skills">
          {evidence.map((e) => (
            <span key={e.skill} className={`chip ${e.evidence_id ? "chip-ok" : e.must ? "chip-gap" : "chip-none"}`}
              title={e.evidence_id ? `${e.evidence_id}: ${e.text}` : "No work item names this skill"}>
              {e.skill}{e.evidence_id ? ` · ${e.evidence_id}` : " · no evidence"}
            </span>
          ))}
        </div>
      )}
      {gaps.length > 0 && (
        <p className="gap-note">Honest gaps (must-have, no proof in your work): <strong>{gaps.join(", ")}</strong>. They are left out of the draft.</p>
      )}
    </div>
  );
}
