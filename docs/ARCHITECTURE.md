# Architecture

## The whole system

```mermaid
flowchart LR
    UI["React UI<br/>(Vite, port 5190)"] -- "/api via Vite proxy" --> API["FastAPI<br/>main.py (port 8010)"]
    API --> RM["RunManager<br/>runs.py (thread + events)"]
    RM --> G["LangGraph graph<br/>graph/build.py"]
    G --> CP[("data/checkpoints.db<br/>SqliteSaver")]
    G --> LLM["llm.py: OpenRouter<br/>or demo_llm.py"]
    G --> EMB["embeddings.py<br/>fastembed bge-small"]
    G --> OUT["output/*.md, *.docx"]
    RM --> H[("data/history.db<br/>runs table")]
    API -- "SSE events" --> UI
```

## The graph

```mermaid
flowchart TD
    S((start)) --> read_jd --> check_rules
    check_rules -- "fit / stretch" --> find_evidence
    check_rules -- "no-fit" --> confirm_no_fit
    confirm_no_fit -- "continue" --> find_evidence
    confirm_no_fit -- "stop" --> E((end))
    find_evidence --> write_draft --> check_claims
    check_claims -- "problems, tries < 3" --> write_draft
    check_claims -- "problems, tries = 3" --> drop_unproven --> human_review
    check_claims -- "clean" --> human_review
    human_review -- "revise" --> write_draft
    human_review -- "approve" --> save --> E
```

`confirm_no_fit` and `human_review` call `interrupt()`. That pauses the run until the API resumes it.

## One request, step by step

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant R as RunManager
    participant G as Graph
    participant M as Model
    B->>A: POST /api/runs {jd_text}
    A->>R: start()
    R-->>A: run_id
    A-->>B: 201 {run_id}
    B->>A: GET /api/runs/{id}/events (SSE)
    R->>G: stream(input, stream_mode="tasks") in a thread
    G->>M: read_jd (1 call)
    G->>G: check_rules, find_evidence (no model)
    G->>M: write_draft (1 call)
    G->>M: check_claims judge (1 call)
    G-->>R: interrupt at human_review
    R-->>B: step events..., then "paused"
    B->>A: POST /api/runs/{id}/resume {action: approve}
    A->>R: resume() -> Command(resume=...)
    R->>G: continue from checkpoint
    G->>G: save -> output/ + history row
    R-->>B: "done" {saved}
```

## Parts

| Part | Job | Input | Output | File |
|---|---|---|---|---|
| read_jd | Pull facts out of the JD | JD text (untrusted) | `job` (JobPosting) | `graph/nodes/read_jd.py` |
| check_rules | Fit by plain rules | job, profile | `fit` verdict + reasons | `graph/nodes/check_rules.py` |
| confirm_no_fit | Ask "continue anyway?" | fit | `continue_anyway` | `graph/nodes/confirm_no_fit.py` |
| find_evidence | Proof per skill | job skills, work items | `evidence`, `gaps` | `graph/nodes/find_evidence.py` |
| write_draft | Summary + bullets with evidence ids | evidence, feedback, comment | `draft`, `attempts` | `graph/nodes/write_draft.py` |
| check_claims | Code rules + 1 LLM judge | draft, profile | `problems`, `check_history` | `graph/nodes/check_claims.py`, `claim_checks.py` |
| drop_unproven | Remove what failed 3 times | draft, problems | trimmed `draft`, `dropped` | `graph/nodes/drop_unproven.py` |
| human_review | Approve or send back | draft | `decision`, `review_comment` | `graph/nodes/human_review.py` |
| save | Write files + history | approved state | `saved` file names | `graph/nodes/save.py`, `exporters.py` |
| Graph wiring | Edges, loop, max tries | | compiled graph | `graph/build.py` |
| Checkpointer | Save state after every step | | `data/checkpoints.db` | `graph/checkpoint.py` |
| RunManager | Run graph in a thread, keep events | API calls | events, snapshots | `runs.py` |
| API | HTTP + SSE | JSON | JSON / SSE / files | `main.py` |
| Real model | OpenRouter with timeout, retry, fallback | schema + messages | Pydantic object | `llm.py` |
| Demo model | Scripted offline answers | same | same | `demo_llm.py` |
| UI | Paste box, steps, fit, draft, review, history | | | `frontend/src/` |

## Data model

**Graph state** (`graph/state.py`, saved by the checkpointer for each `thread_id` = `run_id`):

| Key | What |
|---|---|
| `run_id`, `jd_text` | the input |
| `job` | `{title, company, min_years, location, work_mode, must_have[], nice_to_have[]}` |
| `fit` | `{verdict: fit\|stretch\|no-fit, reasons: [{level, text}]}` |
| `continue_anyway` | answer at the no-fit pause |
| `evidence` | `[{skill, must, score, evidence_id or null, title, text}]` |
| `gaps` | must-have skills with no evidence |
| `draft` | `{summary, bullets: [{text, evidence_id}]}` |
| `attempts` | drafts since the last human comment |
| `problems` | `[{bullet (-1 = summary), kind: missing_evidence\|number\|tool\|unsupported, detail}]` |
| `check_history` | `[{attempt, problems}]`, one per check |
| `dropped` | `[{text, why[]}]` |
| `review_comment`, `decision` | from human_review |
| `saved` | `{markdown, docx}` file names |

**History table** (`data/history.db`, `history.py`):

`runs(run_id PK, created_at, title, company, verdict, status, markdown, docx)`. `status` is one of `running | paused | saved | stopped | error`.

**Profile** (`sample_profile.json`): `name, headline, summary, years_experience, location, work_modes[], willing_to_relocate, skills[], work_items[{id, title, company, role, period, text, skills[]}]`.

## API

| Method | Path | What |
|---|---|---|
| GET | `/api/config` | demo mode on/off, model name, candidate name |
| GET | `/api/profile` | work items (the UI shows them beside bullets) |
| GET | `/api/samples` | the 3 sample JDs |
| POST | `/api/runs` | start a run. Body `{jd_text}` (30-20000 chars). Returns `{run_id}` |
| GET | `/api/runs/{id}` | snapshot: history row, state values, pending question |
| GET | `/api/runs/{id}/events?after=n` | SSE: `step_start`, `step_end`, then `paused`, `done`, `stopped` or `error` |
| POST | `/api/runs/{id}/resume` | no-fit pause: `{continue: bool}`. Review: `{action: approve\|revise, comment}` |
| GET | `/api/history` | all runs, newest first |
| GET | `/api/runs/{id}/download/{md\|docx}` | the saved file |

## Failure paths

| What fails | What happens | Where |
|---|---|---|
| Primary model errors or rate-limits | 1 retry, then the fallback model | `llm.py` `OpenRouterLLM.structured` |
| Both models fail | Exception, run status `error`, UI shows the message | `runs.py` `_drive` |
| Model returns no structured answer | Treated as failure, so the fallback is tried | `llm.py` |
| Judge skips a bullet | That bullet becomes an `unsupported` problem (fail closed) | `check_claims.py` `llm_judge` |
| Judge call fails | Run stops at `check_claims`, never reaches review | `check_claims.py`, test `test_judge_call_failure_stops_the_run_before_review` |
| Claims still wrong after 3 tries | Failing bullets dropped and listed | `drop_unproven.py` |
| Server restarts while paused | State is in SQLite. Snapshot and resume still work | `checkpoint.py`, test `test_paused_run_survives_restart` |
| Server restarts mid-step | Row marked `error` on startup | `main.py` lifespan |
| Embedding model can't load | Falls back to keyword embeddings, logs a warning | `embeddings.py` `get_embeddings` |
| JD contains injected instructions | JD is tagged as data. Output is only a JobPosting. Claims are still checked by code | `read_jd.py`, test `test_prompt_injection_in_jd_cannot_get_a_false_claim_through` |
| Resume a run that isn't paused | 409 | `main.py` `resume` |
| Wrong resume body | 422 | `main.py` `resume` |
| SSE connection drops | UI closes it and loads the snapshot | `frontend/src/api.js` `watchRun`, `App.jsx` |
