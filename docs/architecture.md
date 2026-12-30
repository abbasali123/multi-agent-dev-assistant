# Architecture

**One graph, two entry points.** `agents/graph.py` compiles a single LangGraph. `state.phase` picks the entry: `plan` → `planner → architect → END`; `build` → `develop_task* → review ⇄ fix → test ⇄ fix → END`. Between the two runs the process stops and waits for a human, so a checkpoint is just a row in `runs` with status `awaiting_plan_approval` / `awaiting_final_approval`.

**Shared state.** `RunState` (Pydantic) is both the graph's state schema and the JSON column on the run row. The service streams the graph and persists the state after every node, so the UI sees files, tasks and results appear live.

**Loops are bounded and decided in code.** `review` sets `fix_context` only while `review_rounds < MAX_REVIEW_ROUNDS`; `test` does the same with `test_fixes`. Routing functions read these fields. A human "request changes" resets the counters and re-enters at `fix`.

**Run lifecycle.** `queued → running → awaiting_plan_approval → running → awaiting_final_approval → completed`, plus `failed` (retryable) and `rejected`. Transitions are validated against the current status (409 otherwise). Runs execute on a thread pool; on startup, runs left `running` by a crash are marked failed so they can be retried.

**Sandbox.** `Sandbox` is a protocol with a subprocess and a docker implementation (see README, Security).

**Frontend.** React + Vite + TypeScript, no UI framework. It polls `GET /api/runs/{id}` and `/events?after=` every 1.5 s while a run is active. nginx serves the build and proxies `/api` in Docker; Vite proxies it in development.

**Offline stand-in model.** `demo.py` returns deterministic structured outputs for each agent. It plants one bug the Reviewer catches and one only the real pytest run catches, so both loops are exercised in tests, CI and the screenshots without an API key.
