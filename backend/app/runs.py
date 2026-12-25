"""Runs the graph in a background thread and keeps a list of events per run.

The API's SSE endpoint reads these lists to show live progress. The events
live in memory only; the real run state lives in the SQLite checkpointer,
so after a restart the UI asks for a snapshot (get_state) instead.
"""
import threading
import uuid

from langgraph.types import Command

from app import history

TERMINAL = {"paused", "done", "stopped", "error"}  # events that end one stretch of running


class RunManager:
    def __init__(self, graph, history_db):
        self.graph = graph
        self.db = history_db
        self.events: dict[str, list[dict]] = {}
        self.lock = threading.Lock()

    # ---- public -------------------------------------------------------
    def start(self, jd_text: str) -> str:
        run_id = uuid.uuid4().hex[:10]
        history.create_run(self.db, run_id)
        self._launch(run_id, {"run_id": run_id, "jd_text": jd_text})
        return run_id

    def resume(self, run_id: str, decision: dict) -> None:
        history.update_run(self.db, run_id, status="running")
        # Command(resume=...) hands `decision` to the interrupt() that paused the run.
        self._launch(run_id, Command(resume=decision))

    def events_since(self, run_id: str, after: int) -> list[dict]:
        with self.lock:
            return list(self.events.get(run_id, [])[after:])

    def snapshot(self, run_id: str) -> dict:
        """Current state from the checkpointer (works after a restart too)."""
        state = self.graph.get_state(self._config(run_id))
        pending = state.interrupts[0].value if state.interrupts else None
        return {"run": history.get_run(self.db, run_id), "values": state.values, "pending": pending}

    # ---- internals ----------------------------------------------------
    @staticmethod
    def _config(run_id: str) -> dict:
        return {"configurable": {"thread_id": run_id}}

    def _emit(self, run_id: str, event: dict) -> None:
        with self.lock:
            self.events.setdefault(run_id, []).append(event)

    def _launch(self, run_id: str, graph_input) -> None:
        threading.Thread(target=self._drive, args=(run_id, graph_input), daemon=True).start()

    def _drive(self, run_id: str, graph_input) -> None:
        try:
            # stream_mode="tasks" yields one event when a step starts and one when it ends.
            for _, ev in self.graph.stream(graph_input, self._config(run_id), stream_mode=["tasks"]):
                self._on_task(run_id, ev)
            state = self.graph.get_state(self._config(run_id))
            if state.interrupts:
                history.update_run(self.db, run_id, status="paused")
                self._emit(run_id, {"type": "paused", "payload": state.interrupts[0].value})
            elif state.values.get("saved"):
                self._emit(run_id, {"type": "done", "saved": state.values["saved"]})
            else:
                history.update_run(self.db, run_id, status="stopped")
                self._emit(run_id, {"type": "stopped"})
        except Exception as exc:
            history.update_run(self.db, run_id, status="error")
            self._emit(run_id, {"type": "error", "message": str(exc)[:300]})

    def _on_task(self, run_id: str, ev: dict) -> None:
        if "result" not in ev:
            self._emit(run_id, {"type": "step_start", "step": ev["name"]})
            return
        if ev["interrupts"]:
            return  # the pause is reported once the stream ends
        result = ev["result"] or {}
        self._emit(run_id, {"type": "step_end", "step": ev["name"], "result": result})
        if "job" in result:
            history.update_run(self.db, run_id, title=result["job"]["title"], company=result["job"]["company"])
        if "fit" in result:
            history.update_run(self.db, run_id, verdict=result["fit"]["verdict"])
