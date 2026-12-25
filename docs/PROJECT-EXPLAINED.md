# ProofApply, explained simply

## 1. The problem

When you tailor a resume with AI, it often "improves" things. 40% becomes 60%. A tool you never used shows up. "Helped with" becomes "led". It reads well, and then an interviewer asks about it and you are stuck.

So the question is: how do you let an AI write for you, but never let it lie for you?

## 2. The idea in one paragraph

The AI is allowed to **write**, but not to **decide**. Every bullet it writes must say which of your real work items it came from. Then plain code checks it: is that work item real? Are the numbers the same? Is every tool named in that work item? After that, one more AI call asks "does this evidence really support this sentence?". If anything fails, the draft goes back to the writer with the list of problems. You only see drafts that passed, and nothing is saved until you click Approve.

**Daily-life comparison:** think of a student writing an essay and a teacher with the textbook open. The student can phrase things however they like. But every fact gets checked against the page they cite. Wrong fact? The essay goes back: "page 12 says 40, not 60, fix it."

## 3. One example, all the way through

We follow the **"Backend (fit)" sample** in demo mode. This is real data from a real run. The candidate is the made-up "Asha Verma" in `sample_profile.json`.

### Step 0: you click "Check fit and draft"

- The browser calls `api.startRun()` in `frontend/src/api.js`, which sends `POST /api/runs` with the JD text.
- `start_run()` in `backend/app/main.py` calls `RunManager.start()` in `backend/app/runs.py`.
- `start()` makes a `run_id`, adds a row to the history table (`history.create_run`), and starts the graph in a background thread (`_drive`).
- The browser opens the live event stream: `watchRun()` → `GET /api/runs/{id}/events`.

### Step 1: `read_jd` reads the job (`graph/nodes/read_jd.py`)

In: the pasted text, wrapped as `<job_description>...</job_description>`.

Out (`job` in state):

```json
{"title": "Senior Backend Engineer", "company": "Northwind Analytics", "min_years": 4,
 "location": "Remote", "work_mode": "remote",
 "must_have": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
 "nice_to_have": ["AWS", "Kafka"]}
```

### Step 2: `check_rules` checks fit (`graph/nodes/check_rules.py`, `fit_reasons()`)

No AI here, just `if`s. Out:

```json
{"verdict": "fit", "reasons": [
  {"level": "fit", "text": "Asks for 4+ years; you have 5."},
  {"level": "fit", "text": "Job is remote, which you accept."}]}
```

The verdict is not `no-fit`, so the edge `after_rules()` in `graph/build.py` goes straight to `find_evidence`.

### Step 3: `find_evidence` looks for proof (`graph/nodes/find_evidence.py`)

For each skill, the vector store ranks the 10 work items. Then `best_evidence()` takes the first ranked item that really names the skill. Out (shortened):

| Skill | Evidence | Why |
|---|---|---|
| Python | W09 Caching layer | ranked high and its skills list has Python |
| FastAPI | W01 Order API rewrite | text says "FastAPI" |
| PostgreSQL | W04 Sales data pipeline | text says "PostgreSQL" |
| Redis | W09 | |
| Docker | W03 CI pipeline | |
| AWS | W06 AWS deployment | |
| Kafka | none | no work item names Kafka |

Kafka is only nice-to-have, so `gaps` is empty. A must-have with no proof would go into `gaps`.

### Step 4: `write_draft` writes (`graph/nodes/write_draft.py`)

The prompt holds the candidate, the job, and the evidence items as JSON. In demo mode, `DemoLLM` (`demo_llm.py`) is scripted to make two mistakes on the first try for this company. Out, try 1 (first two bullets):

```text
[W09] Added Redis caching to the product catalog API, and database load fell by 60%
      during sales while leading a team of 8 engineers.
[W01] Rewrote the order service from Django to FastAPI ... for 2 million requests a day using Kafka.
```

`attempts` becomes 1.

### Step 5: `check_claims` checks (`graph/nodes/check_claims.py` + `claim_checks.py`)

`code_check_draft()` runs the rules. Out:

```json
[{"bullet": 0, "kind": "number", "detail": "number 8 is not in W09"},
 {"bullet": 1, "kind": "tool",   "detail": "'Kafka' is not in W01"}]
```

Both bullets were already caught by code, so the LLM judge is only asked about the other 3.

### Step 6: the loop

`after_check()` in `graph/build.py` sees problems and `attempts = 1 < 3`, so it goes **back to `write_draft`**. This time the prompt also has `<feedback>[...the two problems...]</feedback>`. Try 2 comes back without "team of 8" and "Kafka". `check_claims` finds nothing: `check_history = [{attempt 1: 2 problems}, {attempt 2: 0 problems}]`. Now the edge goes to `human_review`.

In the UI, `StepTracker.jsx` shows "↺ 2 claim problems found -> back to write_draft", and the Write draft step gets a "try 2" tag (see `docs/screenshots/review-claim-caught.png`).

### Step 7: `human_review` pauses (`graph/nodes/human_review.py`)

`interrupt()` stops the graph. The state is saved in `data/checkpoints.db`. `_drive()` sees the pause, sets the history status to `paused`, and sends a `paused` event. The UI shows each bullet beside its work item, plus **Approve** and **Send back**.

### Step 8: you approve, and `save` writes (`graph/nodes/save.py`)

The browser sends `POST /api/runs/{id}/resume {"action": "approve"}`. `RunManager.resume()` runs the graph again with `Command(resume={"action": "approve"})`. `human_review` returns `decision = "approve"`, and `save` writes `output/<run_id>.md` and `.docx` and marks the history row `saved`. The UI shows download links.

## 4. The new concepts

### 4.1 LangChain structured output

**What it is:** you give the model a Pydantic class, and you get back a filled-in object of that class, not free text.

**Why we need it:** nodes need fields like `min_years` or `evidence_id`. Parsing those from prose would break all the time.

**Our code** (`backend/app/llm.py`):

```python
def structured(self, schema: type[BaseModel], messages: list) -> BaseModel:
    last_error = None
    for chat in self.models:
        try:
            self.calls += 1
            result = chat.with_structured_output(schema, method="function_calling").invoke(messages)
            if result is None:
                raise ValueError("model returned no structured answer")
            return result
        except Exception as exc:  # network, rate limit, bad JSON: try the next model
            log.warning("model %s failed: %s", chat.model_name, type(exc).__name__)
            last_error = exc
    raise RuntimeError(f"all models failed: {last_error}")
```

`method="function_calling"` means the model "calls a tool" whose arguments are our schema. `ChatOpenAI` works with OpenRouter because OpenRouter speaks the same API (`base_url="https://openrouter.ai/api/v1"`).

**Without it:** we would be writing regexes over model text, and a small wording change would crash a step.

### 4.2 LangGraph StateGraph

**What it is:** you list steps (nodes) and arrows (edges). LangGraph runs them in order and passes one shared dict (the state) along. Each node returns only the keys it changed.

**Why we need it:** our flow is not a straight line. It loops back, and it pauses twice.

**Our code** (`backend/app/graph/build.py`):

```python
def after_check(state: RunState) -> str:
    if not state["problems"]:
        return "human_review"
    if state["attempts"] < MAX_TRIES:
        return "write_draft"  # go back and rewrite, with the problems as feedback
    return "drop_unproven"
...
g.add_edge("write_draft", "check_claims")
g.add_conditional_edges("check_claims", after_check, ["human_review", "write_draft", "drop_unproven"])
```

A **conditional edge** is an arrow whose target is picked by a small function. That one function *is* the check-and-rewrite loop.

**Without it:** a hand-written loop with pause and restart logic mixed in. That is easy to get wrong and hard to explain.

### 4.3 interrupt() and resume

**What it is:** `interrupt(payload)` inside a node stops the graph and saves everything. Later, `graph.invoke(Command(resume=value), config)` continues, and `interrupt()` returns `value`.

**Our code** (`graph/nodes/human_review.py`):

```python
def human_review(state: RunState, deps: Deps) -> dict:
    answer = interrupt({"kind": "review", "draft": state["draft"], "dropped": state.get("dropped", [])})
    if answer.get("action") == "revise":
        return {"decision": "revise", "review_comment": answer.get("comment", ""), "attempts": 0, "problems": [], "dropped": []}
    return {"decision": "approve"}
```

**Watch out:** on resume, the node runs again **from the top**. So nothing before `interrupt()` may write files or call a model.

**Without it:** "nothing is saved until you approve" would need our own job queue and status flags.

### 4.4 Checkpointer (SqliteSaver)

**What it is:** after every step, LangGraph writes the state into a database, keyed by `thread_id`. We use the `run_id` as the `thread_id`.

**Our code** (`graph/checkpoint.py` and `runs.py`):

```python
conn = sqlite3.connect(db_path, check_same_thread=False)
saver = SqliteSaver(conn)
saver.setup()
...
return g.compile(checkpointer=checkpointer)
...
def _config(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}}
```

**Proof:** `test_paused_run_survives_restart` in `tests/test_graph.py` builds a graph, pauses, throws the graph away, builds a new one on the same file, and approves. I also did this for real: I killed the server while a run was paused, started it again, and resumed the run. It went on to the review pause with gaps PyTorch, CUDA and Computer Vision.

**Without it:** a restart loses every paused run.

### 4.5 Embeddings and the vector store

**What it is:** an embedding turns text into a list of numbers, so similar meanings land close together. A vector store keeps those lists and finds the closest ones to a query. You know this from your own RAG project.

**Our code** (`graph/nodes/find_evidence.py`):

```python
def best_evidence(store, skill, deps):
    hits = store.similarity_search_with_score(f"experience with {skill}", k=TOP_K)
    for doc, score in hits:  # hits come back best-first
        item = work_item(deps.profile, doc.metadata["id"])
        if item_mentions(item, skill):
            return item, float(score)
    return None, 0.0
```

The embeddings come from `fastembed` with `BAAI/bge-small-en-v1.5`, a small ONNX model with no torch (`embeddings.py`). The store is LangChain's `InMemoryVectorStore`, which is enough for 10 work items.

**The twist:** search ranks, code accepts. A hit only counts if that work item names the skill.

**Without it:** we would only match exact words, with no sense of which work item is the most relevant.

### 4.6 Server-Sent Events (SSE)

**What it is:** one long HTTP response where the server keeps writing `data: {...}` lines. The browser's `EventSource` reads them as they arrive.

**Our code** (`main.py`):

```python
async def stream():
    seen = after
    while True:
        batch = runs().events_since(run_id, seen)
        for ev in batch:
            seen += 1
            yield f"data: {json.dumps({**ev, 'seq': seen})}\n\n"
        if batch and batch[-1]["type"] in TERMINAL:
            return
        await asyncio.sleep(0.2)
```

The events come from `graph.stream(..., stream_mode=["tasks"])` in `runs.py`. That mode gives one event when a step starts and one when it ends.

## 5. When things fail

- **Model rate-limited or down:** one retry, then the fallback model. If both fail, the run is marked `error` and the UI shows the message.
- **Judge skips a line:** that line counts as unproven. We fail closed.
- **Judge call fails:** the run stops at `check_claims`. It never reaches you looking "verified".
- **Still wrong after 3 tries:** `drop_unproven` removes those bullets and the UI lists them under "Dropped after 3 tries".
- **No-fit job:** the run pauses after only 1 model call and asks "Continue anyway?".
- **Prompt injection in the JD:** the JD is wrapped as data. Even if a model obeys it, the claim checks block invented claims. `test_prompt_injection_in_jd_cannot_get_a_false_claim_through` uses a writer that does obey the injection, and the false bullet still gets dropped.
- **Server restart:** paused runs continue. A run that was mid-step is marked `error`.

## 6. What we measured

All from real runs:

- **Tests:** 33 pytest tests pass offline. I also ran them in a fresh venv built only from `requirements.txt`: 33 passed.
- **Eval** (`eval/run_eval.py`, 32 hand-written synthetic sentences: 14 true, 18 false):
  - Code checks only: **12 of 18** false claims caught, **0 of 14** true claims wrongly blocked. Wrong numbers 4/4, unused tools 4/4, wrong evidence id 4/4, inflated role 0/4, numbers in words 0/2.
  - Code + LLM judge (`nvidia/nemotron-3.5-super-vl:free`, 1 call): **18 of 18** caught, **0 of 14** wrongly blocked.
- **One live run** (backend sample, real model): 3 model calls, about 22 seconds, all claims proven on try 1, saved.
- **Model choice:** `z-ai/glm-5.3:free` returned 429 (rate limit) on its first call. `nvidia/nemotron-3.5-super-vl:free` worked (3.4 s for read_jd), so it is the default.

## 7. What to improve next

1. Teach the number check about words: "five", "doubled", "halved".
2. A bigger eval with real (anonymised) resumes, not 32 hand-written lines.
3. Keep step events in SQLite too, so the timeline survives a restart.
4. Let the user add a missing skill's evidence from the UI, then re-run only `find_evidence` onward.
5. A cover letter step that goes through the same claim check.
