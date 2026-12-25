import { useCallback, useEffect, useRef, useState } from "react";
import { api, watchRun } from "./api.js";
import JdInput from "./components/JdInput.jsx";
import StepTracker from "./components/StepTracker.jsx";
import FitCard from "./components/FitCard.jsx";
import DraftReview from "./components/DraftReview.jsx";
import NoFitPrompt from "./components/NoFitPrompt.jsx";
import HistoryList from "./components/HistoryList.jsx";

const LAST_RUN_KEY = "jac:lastRun";

export default function App() {
  const [config, setConfig] = useState(null);
  const [samples, setSamples] = useState([]);
  const [workItems, setWorkItems] = useState({});
  const [history, setHistory] = useState([]);
  const [bootError, setBootError] = useState("");

  const [runId, setRunId] = useState(null);
  const [status, setStatus] = useState("idle"); // idle | running | paused | saved | stopped | error
  const [events, setEvents] = useState([]);     // live step events for the tracker
  const [values, setValues] = useState({});     // run state built up from step results
  const [pending, setPending] = useState(null); // what the paused run is asking
  const [error, setError] = useState("");
  const stopWatching = useRef(() => {});

  const refreshHistory = useCallback(() => api.history().then(setHistory).catch(() => {}), []);

  // Load a run's saved state (works after a server restart: it comes from the checkpointer).
  const openRun = useCallback(async (id) => {
    stopWatching.current();
    try {
      const snap = await api.snapshot(id);
      setRunId(id);
      setValues(snap.values || {});
      setPending(snap.pending);
      setStatus(snap.run.status);
      setEvents([]);
      setError(snap.run.status === "error" ? "This run stopped with an error. Start a new one." : "");
      localStorage.setItem(LAST_RUN_KEY, id);
      if (snap.run.status === "running") follow(id, 0);
    } catch (e) {
      setError(`Could not open run: ${e.message}`);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    Promise.all([api.config(), api.samples(), api.profile()])
      .then(([cfg, smp, prof]) => {
        setConfig(cfg);
        setSamples(smp);
        setWorkItems(Object.fromEntries(prof.work_items.map((w) => [w.id, w])));
      })
      .catch((e) => setBootError(`The backend is not reachable on port 8010 (${e.message}).`));
    refreshHistory();
    const last = localStorage.getItem(LAST_RUN_KEY);
    if (last) openRun(last);
  }, [openRun, refreshHistory]);

  function follow(id, after) {
    stopWatching.current = watchRun(id, after, (ev) => {
      if (ev.type === "connection_lost") {
        openRun(id); // fall back to the saved snapshot
        return;
      }
      setEvents((list) => [...list, ev]);
      if (ev.type === "step_end") setValues((v) => ({ ...v, ...ev.result }));
      if (ev.type === "paused") { setPending(ev.payload); setStatus("paused"); refreshHistory(); }
      if (ev.type === "done") { setValues((v) => ({ ...v, saved: ev.saved })); setPending(null); setStatus("saved"); refreshHistory(); }
      if (ev.type === "stopped") { setPending(null); setStatus("stopped"); refreshHistory(); }
      if (ev.type === "error") { setError(ev.message); setStatus("error"); refreshHistory(); }
    });
  }

  async function start(jdText) {
    stopWatching.current();
    setError(""); setEvents([]); setValues({}); setPending(null);
    try {
      const { run_id } = await api.startRun(jdText);
      setRunId(run_id);
      setStatus("running");
      localStorage.setItem(LAST_RUN_KEY, run_id);
      follow(run_id, 0);
      refreshHistory();
    } catch (e) {
      setError(e.message.startsWith("422") ? "Please paste a longer job description (30+ characters)." : e.message);
    }
  }

  async function decide(decision) {
    setError("");
    try {
      await api.resume(runId, decision);
      setPending(null);
      setStatus("running");
      follow(runId, events.length);
    } catch (e) {
      setError(e.message);
    }
  }

  const busy = status === "running";

  return (
    <div className="page">
      <header className="topbar">
        <div>
          <h1>ProofApply</h1>
          <p className="tagline">The AI writes. Your real work decides what is allowed.</p>
        </div>
        {config && (
          <div className="topbar-meta">
            {config.demo_mode && <span className="badge badge-demo">Demo mode · scripted model, offline</span>}
            <span className="muted small">Model: {config.model}</span>
            <span className="muted small">Profile: {config.candidate}</span>
          </div>
        )}
      </header>

      {bootError && <div className="alert alert-error">{bootError}</div>}

      <main className="layout">
        <section className="col-left">
          <JdInput samples={samples} onStart={start} busy={busy} />
          <HistoryList rows={history} currentId={runId} onOpen={openRun} />
        </section>

        <section className="col-right">
          {status === "idle" && !runId ? (
            <div className="card empty">
              <h2>How it works</h2>
              <ol className="how">
                <li>Paste a job description, or pick a sample.</li>
                <li>Plain code checks years, location and work mode.</li>
                <li>Your work items are searched for proof of each skill.</li>
                <li>The model drafts a summary and bullets, each tied to one work item.</li>
                <li>Every claim is checked. Unproven claims go back for a rewrite.</li>
                <li>You approve or send back. Only then is anything saved.</li>
              </ol>
            </div>
          ) : (
            <>
              <StepTracker events={events} values={values} status={status} />
              {error && <div className="alert alert-error">{error}</div>}
              {values.fit && <FitCard fit={values.fit} job={values.job} gaps={values.gaps} evidence={values.evidence} />}
              {pending?.kind === "no_fit" && <NoFitPrompt onDecide={decide} />}
              {values.draft && (
                <DraftReview
                  values={values} workItems={workItems} status={status}
                  reviewing={pending?.kind === "review"} onDecide={decide}
                  runId={runId}
                />
              )}
              {status === "stopped" && <div className="alert">Stopped. No draft was written, so no model calls were spent on it.</div>}
            </>
          )}
        </section>
      </main>
      <footer className="foot muted small">Local single-user app · no login · files are saved in the output/ folder</footer>
    </div>
  );
}
