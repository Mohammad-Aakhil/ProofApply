export default function NoFitPrompt({ onDecide }) {
  return (
    <div className="card card-warn">
      <h2>This looks like a no-fit</h2>
      <p>The run is paused before any more model calls. Continue anyway?</p>
      <div className="actions">
        <button className="btn btn-primary" onClick={() => onDecide({ continue: true })}>Continue anyway</button>
        <button className="btn btn-ghost" onClick={() => onDecide({ continue: false })}>Stop here</button>
      </div>
    </div>
  );
}
