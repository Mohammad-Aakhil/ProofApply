# ProofApply

Paste a job description. The app checks if you fit, finds proof in your past work, and writes a tailored resume summary and bullets.
Then it **checks every claim against your real work**. If a claim is not proven, the draft goes back for a rewrite. Nothing is saved until you approve it.

![Draft review: two false claims were caught on try 1 and fixed on try 2](docs/screenshots/review-claim-caught.png)

*Demo mode run. The first draft had two false claims ("team of 8", "Kafka"). The check caught both, and the loop sent the draft back for a rewrite.*

**What makes it different:** the AI only writes. Plain code and your own evidence decide what is allowed through.

## How to run (Windows PowerShell)

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and Node.js 20+.

One-time setup, from the project folder:

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
cd frontend; npm install; cd ..
```

**Terminal 1: backend** (port 8010). Pick one:

```powershell
# Offline demo: scripted fake model, no key, no internet
cd backend; $env:DEMO_MODE="1"; ..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8010

# Real model: put your OPENROUTER_API_KEY in .env first
cd backend; $env:DEMO_MODE="0"; ..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8010
```

**Terminal 2: frontend** (port 5190):

```powershell
cd frontend; npm run dev
```

Open http://localhost:5190. Click a sample button, then **Check fit and draft**.

**First run:** the backend downloads the small embedding model (bge-small, about 65 MB) into `data/models/`. After that it works offline. If the download fails, the app falls back to a simple keyword embedder and logs a warning.

**Your own profile:** copy `sample_profile.json` to `my_profile.json` and edit it. The app uses `my_profile.json` when it exists. It is in `.gitignore`.

## How to test

```powershell
cd backend; ..\.venv\Scripts\python.exe -m pytest -q
```

33 tests. They need no internet and no key. They use a fake model and a keyword embedder.

Claim checker eval (code checks only, no model call):

```powershell
.venv\Scripts\python.exe eval\run_eval.py
```

Add `--judge` to also ask the real model (one call). Results go to `eval/RESULTS.md`.

## Results

| What | Result | How |
|---|---|---|
| Code checks on planted false claims | caught **12 of 18** | `eval/run_eval.py`, 32 hand-written sentences (synthetic) |
| Code checks on planted true claims | wrongly blocked **0 of 14** | same run |
| Code checks + LLM judge | caught **18 of 18**, blocked **0 of 14** | same 32 sentences, 1 call to `nvidia/nemotron-3.5-super-vl:free` |
| One live run, backend sample | 3 model calls, about 22 s, all claims proven on try 1 | API run with the real model |

The code checks miss inflated roles ("tech lead") and numbers written as words ("halved"). The LLM judge caught those. 32 sentences is a small set, so treat these numbers as a smoke test, not a benchmark.

## Folder map

```
backend/app/
  main.py            FastAPI endpoints
  runs.py            runs the graph in a thread, keeps live events
  graph/build.py     the LangGraph wiring (steps + loop + pauses)
  graph/nodes/       one file per step (read_jd, check_rules, ... save)
  graph/state.py     the data every step shares
  graph/checkpoint.py  SQLite checkpointer (pause survives restart)
  claim_checks.py    plain-code claim rules
  llm.py             real model (OpenRouter via LangChain)
  demo_llm.py        scripted offline model for DEMO_MODE=1
  embeddings.py      fastembed + offline keyword stand-in
  history.py         SQLite run history
  exporters.py       Markdown + .docx output
backend/tests/       pytest, all offline
frontend/src/        React UI (App.jsx + components/)
eval/                planted claims + eval script + RESULTS.md
samples/             3 sample job descriptions
sample_profile.json  a made-up candidate with 10 work items
docs/                explanations, architecture, decisions, screenshots
```

## Honest limits

- One local user. No login, no accounts.
- The number check only sees digits. "Five" or "doubled" pass the code check, so only the LLM judge can catch them.
- The tool check only knows names in `tech_terms.py`, the profile skills and the job's skills. A tool outside that list is not checked by code.
- Live step events are kept in memory. After a restart, the run's state is still there (from the checkpointer), but the step timeline starts empty.
- A run that was in the middle of a step when the server died is marked `error`. Only runs that were paused can be resumed.
- Free models are slow and rate-limited. `z-ai/glm-5.3:free` was rate-limited (429) in testing. `nemotron` worked and is the default.
- In demo mode the model is scripted rules, not AI. A "send back" comment there only shortens the draft to 4 bullets.
- The eval is 32 synthetic sentences about one made-up profile.
- Not built yet: company research, cover letter, PDF export, dark theme.

## Docs

- [docs/PROJECT-EXPLAINED.md](docs/PROJECT-EXPLAINED.md): the whole idea in simple words, with one example traced through the code
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): diagrams, parts, data model, API, failure paths
- [docs/DESIGN-DECISIONS.md](docs/DESIGN-DECISIONS.md): what we chose, and why
