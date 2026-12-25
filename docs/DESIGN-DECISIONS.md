# Design decisions

Each one: what we chose, what else we could have done, why, and the price we pay.

## 1. Code checks claims first, the LLM judge second

- **Chose:** `claim_checks.py` runs plain rules first: the evidence id exists, every number is in the evidence, every tool is in the evidence. One LLM call then judges only the bullets that passed.
- **Instead:** let an LLM judge everything.
- **Why:** rules cannot be talked out of. They give the same answer every time and cost nothing. The LLM is only used for what rules can't see, like an inflated role.
- **Price:** the rules are narrow. They only see digits, and only tool names they know. The eval shows this: code alone caught 12 of 18 false claims.

## 2. LangGraph instead of a plain Python function

- **Chose:** a `StateGraph` with one node per step (`graph/build.py`).
- **Instead:** one function with a `for` loop and some `if`s.
- **Why:** we need three things a plain function makes hard. A loop back to `write_draft`. Two pauses that wait for a human, maybe for days. State saved after every step so a pause survives a restart. LangGraph gives all three: conditional edges, `interrupt()` and checkpointers.
- **Price:** a new library to learn. Its rules can surprise you, like "a node with `interrupt()` re-runs from the top on resume".

## 3. SQLite checkpointer

- **Chose:** `SqliteSaver` writing to `data/checkpoints.db` (`graph/checkpoint.py`).
- **Instead:** `InMemorySaver`, or Postgres.
- **Why:** memory is lost on restart, and the brief says a paused run must survive one. Postgres would need a server running. SQLite is one file with no setup.
- **Price:** one writer at a time, so it does not scale to many users. That is fine for one local user.

## 4. Embeddings rank, code accepts

- **Chose:** in `find_evidence.py`, the vector store ranks work items for each skill. Then code accepts a hit only if that work item really names the skill.
- **Instead:** take the top vector hit if its score is above some threshold.
- **Why:** "close in meaning" is not proof. An AWS work item can sit close to "Kubernetes" in vector space, but it does not prove Kubernetes. Requiring the name turns the missing skill into an honest gap.
- **Price:** synonyms are missed unless they are in `ALIASES` (for example `k8s`). A skill only described in other words is reported as a gap.

## 5. One `structured(schema, messages)` method for every model

- **Chose:** the real model (`llm.py`), the demo model (`demo_llm.py`) and the test fakes all have one method that returns a Pydantic object.
- **Instead:** call LangChain directly inside each node.
- **Why:** nodes don't care which model they get. Tests pass a fake through `Deps` and never touch the network.
- **Price:** an extra small layer. We also don't use LangChain features beyond structured output.

## 6. Structured output via function calling

- **Chose:** `with_structured_output(schema, method="function_calling")`.
- **Instead:** the default `json_schema` mode, or parsing free text.
- **Why:** free OpenRouter models support tool calling more widely than strict JSON schema. A parsed Pydantic object means no fragile text parsing.
- **Price:** if a model ignores the tool, we get `None`. We treat that as a failure and try the fallback model.

## 7. Timeout, one retry, then a fallback model

- **Chose:** `timeout=90`, `max_retries=1`, then the second model from `OPENROUTER_FALLBACK_MODEL` (`llm.py`).
- **Instead:** many retries on one model.
- **Why:** the free tier is about 50 requests a day. Many retries would burn the budget. A different model often works when the first is rate-limited. In testing, `glm-5.3` returned 429 and `nemotron` worked.
- **Price:** two models can word things a bit differently. If both fail, the run stops with an error.

## 8. Fail closed when the judge is unsure

- **Chose:** a bullet the judge gave no verdict for becomes a problem. If the judge call itself fails, the run stops with an error before `human_review` (`check_claims.py`).
- **Instead:** treat "no answer" as "fine".
- **Why:** the whole point is that unproven claims never reach you. Small free models sometimes return fewer verdicts than asked.
- **Price:** a flaky model can cause extra rewrites, or drop a true bullet after 3 tries.

## 9. Stop after 3 tries and drop unproven bullets

- **Chose:** `MAX_TRIES = 3` in `build.py`. After that, `drop_unproven.py` removes the failing bullets and lists them as "dropped".
- **Instead:** loop until clean, or fail the whole run.
- **Why:** an endless loop burns model calls. Failing the run throws away the good bullets. Dropping, and showing what was dropped, is honest and still useful.
- **Price:** you can end up with fewer than 4 bullets.

## 10. Server-Sent Events for live steps

- **Chose:** SSE (`GET /api/runs/{id}/events`), fed by LangGraph's `stream_mode="tasks"` in `runs.py`.
- **Instead:** WebSockets, or polling.
- **Why:** updates only flow one way, server to browser. SSE is plain HTTP and the browser has `EventSource` built in. Polling would feel laggy.
- **Price:** events are kept in memory. After a restart the timeline is empty, so the UI loads a snapshot from the checkpointer instead.

## 11. A demo model made of rules, not a recording

- **Chose:** `DemoLLM` reads the same prompts as the real model and answers with simple rules. For the "Northwind Analytics" sample, its first draft contains two scripted false claims.
- **Instead:** replay saved real responses.
- **Why:** it works for any pasted job description, not only the 3 samples. The false-claim demo always happens, so the loop can be shown offline.
- **Price:** it is not smart. The UI shows a "Demo mode" badge so nobody mistakes it for the real model.

## 12. Plain dicts in graph state

- **Chose:** state values are dicts and lists (`graph/state.py`). Pydantic models are used at the model boundary and turned into dicts with `model_dump()`.
- **Instead:** keep Pydantic objects in state.
- **Why:** checkpoints are then simple JSON-like data. They load back safely after a restart and after code changes.
- **Price:** inside nodes we sometimes rebuild the model, like `Draft(**state["draft"])`.
