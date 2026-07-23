# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

A minimal **Starter Agent** for Slack built with Bolt for Python and the **OpenAI Agents SDK**. It includes one example tool (emoji reactions) and optional Slack MCP Server integration.

All application code lives in `openai-agents-sdk/`. See `openai-agents-sdk/.claude/CLAUDE.md` for implementation-specific notes.

## Commands

All commands must be run from within `openai-agents-sdk/`.

```sh
# Run the app (requires .env with OPENAI_API_KEY; Slack tokens optional with CLI)
slack run          # via Slack CLI
python3 app.py     # directly

# Lint and format (CI runs these on push to main and all PRs)
ruff check .
ruff format --check .

# Run tests
pytest
```

## Structure

```
.github/              # CI workflows and dependabot config (scoped to openai-agents-sdk)
openai-agents-sdk/    # The app: entry points, listeners, agent, tests
```

CI runs ruff lint/format checks and pytest against `openai-agents-sdk/` via `.github/workflows/ruff.yml` and `tests.yml`. Dependabot monitors `requirements.txt` in both `/` and `/openai-agents-sdk`.

## Architecture

Three-layer design: **app.py** / **app_oauth.py** -> **listeners/** -> **agent/**

**Entry points**: `app.py` initializes Bolt with Socket Mode (single workspace, local dev) and calls `register_listeners(app)`. `app_oauth.py` runs an HTTP server with Slack's OAuth install flow (multi-workspace) and a `SLACK_BOT_TOKEN` fallback for pre-install use.

**Listeners** are organized by Slack platform feature:
- `listeners/events/` -- `app_home_opened`, `app_mentioned`, `message`
- `listeners/actions/` -- `feedback_buttons`
- `listeners/views/` -- Block Kit builders for the App Home view and feedback buttons (not handlers themselves)

Each sub-package has a `register(app)` function called from `listeners/__init__.py`.

**Agent (`agent/agent.py`)** is an `Agent[AgentDeps]` (OpenAI Agents SDK) with the model set directly on the agent (`model="gpt-4.1-mini"`). Tools are `@function_tool`-decorated async functions, each in its own file under `agent/tools/`. Execution uses `Runner.run_sync(agent, input=..., context=deps)`.

**AgentDeps** (`agent/deps.py`) is a dataclass carrying `client`, `user_id`, `channel_id`, `thread_ts`, `message_ts`, `user_token`. Constructed in each listener handler and passed to the agent at runtime.

**Conversation history** (`thread_context/store.py`) is a thread-safe in-memory dict keyed by `(channel_id, thread_ts)` with TTL-based cleanup. Stored as a generic `list` and combined with new user input before each `Runner.run_sync()` call: `input_items = history + [{"role": "user", "content": text}]`. After execution, `result.to_input_list()` is stored back.

**Handler flow** (DM, mention): get history from store -> run agent -> post response in thread with feedback blocks -> store updated messages.

**Feedback blocks** use the native `FeedbackButtonsElement` from `slack_sdk.models.blocks`. A single `feedback` action ID is registered.
