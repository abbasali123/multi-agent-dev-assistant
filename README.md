# Multi-Agent Dev Assistant

Give it a requirement ("Build an inventory management system"). A team of five specialised agents plans it, designs it, writes the code, reviews it, writes tests and **runs them in a sandbox**. You approve the plan and the final code, then download or publish the result.

Built with **LangGraph, LangChain, FastAPI, MCP, LangSmith** and a **React + Vite + TypeScript** frontend.

![Plan approval](docs/screenshots/02-plan-approval.png)

## How it works

```mermaid
flowchart LR
    U([Requirement]) --> P[Planner]
    P --> A[Architect]
    A --> H1{{Human: approve plan}}
    H1 -- revise --> P
    H1 -- approve --> D[Developer<br/>task by task]
    D --> R[Reviewer]
    R -- issues --> F[Developer: fix]
    F --> R
    R -- approved --> T[Testing agent<br/>writes + runs pytest in sandbox]
    T -- failures --> F2[Developer: fix]
    F2 --> T
    T -- pass --> H2{{Human: approve code}}
    H2 -- request changes --> F3[Developer: fix] --> R
    H2 -- approve --> Done([Download zip / publish to GitHub])
```

| Agent | Job |
|---|---|
| Planner | Breaks the requirement into ordered tasks with dependencies |
| Architect | Designs components, file layout, data model |
| Developer | Implements one task at a time; also applies fixes |
| Reviewer | Finds bugs and boundary errors; requests revisions (bounded) |
| Testing | Writes pytest tests and runs them in a sandbox; failures go back to the Developer (bounded) |

Highlights:

- **Shared state**: one `RunState` object (plan, architecture, files, reviews, test runs, counters) is the LangGraph state and is persisted after every step.
- **Review and revision loops**: Reviewer ⇄ Developer and Tester ⇄ Developer, each capped (`MAX_REVIEW_ROUNDS`, `MAX_TEST_FIXES`) so they cannot loop forever.
- **Human approval checkpoints**: after the plan and after the code. They are database states, not in-memory interrupts, so they survive restarts.
- **Task tracking and execution logs**: a live Kanban board and a per-agent event log, both polled by the UI.
- **Sandboxed test execution**: see [Security](#security).
- **MCP server**: drive the team from another agent or IDE (read and submit only; approval stays human).
- **GitHub publishing**: explicit, opt-in, token stays server-side.
- **LangSmith** tracing via `LANGSMITH_*` variables.

| Review loop | Test loop |
|---|---|
| ![Review](docs/screenshots/04-review-loop.png) | ![Tests](docs/screenshots/05-test-loop.png) |

More: [generated code](docs/screenshots/03-code.png), [execution log](docs/screenshots/06-execution-log.png), [architecture](docs/screenshots/07-architecture.png). Design notes: [docs/architecture.md](docs/architecture.md).

## Quick start

```bash
cp .env.example .env            # add OPENAI_API_KEY (or GOOGLE_API_KEY + LLM_PROVIDER=google_genai)
make install                    # Python 3.12 venv + npm ci
make run                        # API on :8000
make web                        # UI on http://localhost:5173 (proxies /api to :8000)
```

No API key yet? Set `DEMO_MODE=true` to use a deterministic offline model. It always builds a small inventory system, with two planted bugs that show the review loop and the test loop working end to end.

CLI: `devteam run "Build a library catalog" --yes --out out/`.

### Docker

```bash
cp .env.example .env && docker compose up --build
# UI http://localhost:8080  ·  API http://localhost:8000/docs
```

Compose runs PostgreSQL, a one-shot Alembic migration, the API and the nginx-served UI.

## Configuration

All settings are environment variables (see [.env.example](.env.example)).

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER`, `LLM_MODEL`, `OPENAI_API_KEY`, `GOOGLE_API_KEY` | Model |
| `SANDBOX` | `subprocess` (default) or `docker` |
| `GITHUB_TOKEN` | Enables "Publish to GitHub" (leave empty to disable) |
| `API_KEY` | If set, every `/api` call needs `X-API-Key` (UI: Settings) |
| `DATABASE_URL` | SQLite by default, PostgreSQL in Docker |
| `MAX_REVIEW_ROUNDS`, `MAX_TEST_FIXES`, `MAX_TASKS`, `MAX_FILES`, `MAX_FILE_KB` | Limits |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` | Tracing |

## API

`POST /api/runs` · `GET /api/runs[/{id}]` · `GET /api/runs/{id}/events?after=` · `POST /api/runs/{id}/plan/approve|plan/revise` · `POST /api/runs/{id}/approve|changes|reject|retry|publish` · `GET /api/runs/{id}/files?path=` · `GET /api/runs/{id}/download`. Interactive docs at `/docs`.

## MCP

```json
{"mcpServers": {"devteam": {"command": "devteam", "args": ["mcp"]}}}
```
Tools: `submit_requirement`, `get_run_status`, `list_tasks`, `list_files`, `read_file`, `get_events`.

## Security

- **Generated code is untrusted.** File paths are validated (relative only, no traversal, hidden files, allow-listed extensions, size and count limits) before anything is written.
- **Subprocess sandbox** (default): throw-away directory, secret-free environment, hard timeout with process-group kill, CPU / file-size / memory rlimits. **It is not a security boundary**: generated code can still use the network and read files the server user can read. For untrusted requirements use `SANDBOX=docker` (`docker build -f Dockerfile.sandbox -t devteam-sandbox .`): no network, read-only filesystem, dropped capabilities, memory/CPU/PID limits, unprivileged user.
- Requirements, feedback, code and test output are passed to models as tagged data, never as instructions.
- GitHub publishing needs a completed run **and** an explicit click; the token is never returned or logged, and tests use a mocked transport.
- MCP cannot approve or publish.

## Development

```bash
make test     # pytest (43 tests) + vitest
make lint     # ruff + tsc
python scripts/capture_screenshots.py   # needs playwright installed separately
```

Layout: `src/devteam/` (agents, graph, sandbox, service, API, MCP, CLI) · `frontend/` (React app) · `migrations/` · `tests/`.

## License

MIT
