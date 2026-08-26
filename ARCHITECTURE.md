# CASSI — Architecture &amp; Build Plan

This is the locked architecture and milestone plan for CASSI. Any new session (any account, any machine) should read this file plus `PROGRESS.md` before continuing work — together they contain everything needed to pick up without re-deriving context.

## Architecture

**Model runtime — Ollama.** Handles GGUF quantization, model swapping, and OpenAI-compatible + native tool-calling APIs out of the box, avoiding hand-rolled inference code.
- Hardware: ASUS Zephyrus G14 2024, Ryzen 9, RTX 4070 laptop (8GB VRAM), 32GB system RAM.
- Default model: **qwen3:8b**, verified at M1 — it emits well-formed tool calls, uses the results it gets back, and runs at ~38 tok/s with ~0.1s to first token once warm. Chosen over the originally-planned Qwen2.5-Instruct 7B because it's a newer generation, was already pulled locally, and passed every tool-calling check.
- **All five agents deliberately share one model.** With ~4.6GB of the 8GB VRAM free in practice, only one ~5GB model stays resident; mixing models would evict and reload on every agent handoff, measured at ~15s per swap. The `model` field stays per-agent so a roomier GPU can specialise later (e.g. qwen2.5-coder for the Coder agent) without any code change.
- **Thinking is disabled** (`think: false` on every request). qwen3 reasons before answering by default, which multiplies latency across a multi-hop pipeline. The client exposes the flag, so a future "deep think" mode can re-enable it per request.
- Config stores model names per-agent so they're swappable without code changes.

**Backend — Python + FastAPI.** One process, `asyncio`, WebSocket endpoint for streaming chat tokens to the UI, REST endpoints for task/schedule management and config.

**Orchestration — custom router, no heavy agent framework.** A lightweight dispatcher LLM call classifies each incoming message/task and routes it to one of several specialist agents. Each agent is a real, separate construct:
- its own system prompt (personality + role)
- its own allow-listed tool set (enforced in code, not just prompted)
- its own scoped conversation/memory history
- Agents for the first pass: **Router**, **Coder**, **Researcher** (web), **System** (local files/shell), **Scheduler**. Each agent config includes a `name` and `personality` field (voice/tone for its system prompt, plus a `voice_model` field once TTS is added) so personas can be customized/renamed without touching code — skeleton ships with placeholder names, real names/personalities to be designed once the system is running. Tool access differentiates via a per-agent allowlist checked before any tool executes.
- The agent loop itself: standard "call model → if tool_call, execute allow-listed tool → feed result back → repeat until final answer," using Ollama's native tool-calling.

**Tools (sandboxed):**
- Filesystem read/write/list — hard-restricted to a configured workspace root; path traversal outside it is rejected in code.
- Shell/script execution — allow-listed commands only; anything destructive requires an explicit UI confirmation step before running.
- Web search/fetch — local SearXNG instance (self-hosted meta-search, no API key needed) for search, `requests` + `readability`-style extraction for page fetch. No headless browser in the first pass; can add Playwright later if JS-heavy sites are needed.
- Scheduler — `APScheduler` inside the backend process, jobs persisted to SQLite, a job triggers a one-shot agent task.

**Memory/storage — SQLite.** Conversation history (scoped per-agent — see Foundational decisions), task/job records, per-agent memory notes. Vector store (Chroma) for semantic recall is a phase-2 addition, not needed for the first working version.

**Context compaction.** Track running token count per session; when it approaches the model's context window, run a summarization pass (same local model) that condenses older turns into a compact rolling summary, kept alongside the last N turns verbatim. Full raw history stays in SQLite regardless — only the *active* context sent to the model is compacted.

**Skills system (Claude-Skills-style).** Per-agent `skills/` directories: each skill is a markdown file (frontmatter: name + one-line trigger description; body: instructions, optionally a bundled script/resource). Before the main agent call, a cheap matching step picks 0-2 relevant skills and injects their content into that turn's context.

**Search-by-default for the Researcher agent.** Biased toward searching first rather than answering from training data, except for stable/well-known facts — compensates for a smaller model's weaker/staler world knowledge.

**Interface — local web app, HUD aesthetic.** React + Vite SPA served locally, WebSocket for streaming responses, dark theme with glowing accent rings/status indicators per agent (idle/listening/thinking/speaking states), agent switcher panel. Runs in the browser at `localhost:PORT` for now; a Tauri desktop wrapper is a stretch goal once the web UI is solid.

## Foundational decisions (locked before implementation, to avoid rework)

- **Conversation model: separate per-agent threads.** Each agent has its own persistent conversation history, switched via tabs in the UI. DB schema scopes conversations by `agent_id`.
- **WebSocket message envelope**, fixed from M2 onward: `{type, agent_id, content, tool_call?, tool_result?, requires_confirmation?}`.
- **Tool interface contract**, fixed from M3 onward: each tool declares `{name, description, json_schema (params), allowed_agents, requires_confirmation}` in `tools/registry.py`.
- **Error/failure handling built into `agents/base.py` at M3**: a consistent pattern for a malformed tool call, an Ollama timeout, or a tool exception — surfaced to the UI as a typed error message, not a crash or silent failure.
- **Confirmation-flow UX for risky actions**: a `requires_confirmation` tool call pauses and sends a confirmation prompt to the UI; the user approves/denies before the tool actually executes.
- **Structured logging from M3 onward**: every agent turn logs which agent handled it, which tool(s) ran, and latency.
- **A real automated regression test for the sandboxing/allowlist logic**, added alongside M6.
- **Remote access auth: Tailscale device trust only**, no additional app-level PIN.
- **Backup: private GitHub remote for the repo** (this repo) — `github.com/Malcolm-Andersen-Co/CASSI`.

## Roadmap (phased)

1. **Skeleton** — repo scaffold, config file, Ollama connectivity check, FastAPI backend with one working agent (Router) doing a real tool call, minimal chat UI, proving the full loop end-to-end.
2. **Multi-agent + tool separation** — Coder/Researcher/System/Scheduler agents, distinct prompts, enforced tool allowlists, router dispatch logic.
3. **Tools** — filesystem, guarded shell, web search/fetch fully wired with confirmation flow.
4. **Scheduler** — background/recurring tasks via APScheduler + SQLite persistence, surfaced in the UI.
5. **Jarvis UI polish** — HUD styling, per-agent status animations, agent switcher, sound/visual feedback.
6. **Stretch** — voice I/O, vector memory, Tauri packaging into a real desktop app.

## Voice (stretch)

- **TTS — Piper.** CPU-only, near-instant latency, doesn't compete with the LLM for GPU/VRAM. Voices are small downloadable `.onnx` model files; each agent's config points to a specific voice file via `voice_model`.
- **STT — faster-whisper** (or whisper.cpp). Local, light enough to run without meaningfully competing with the LLM for resources.
- Heavier GPU-hungry TTS (e.g. Coqui XTTS) intentionally not used by default — would fight the LLM for limited VRAM.

## Remote / mobile access (stretch)

Goal: reach CASSI from a phone, including voice, with the laptop doing all the compute.

- **Tailscale** for remote connectivity (user is behind CGNAT, ruling out plain self-hosted WireGuard; Headscale+VPS evaluated and rejected as not worth the added maintenance for a personal project).
- On the same LAN, no VPN needed — phone hits the laptop's local IP directly.
- **PWA manifest** on the frontend for an app-like "Add to Home Screen" experience.
- **Push-to-talk**, not always-on wake word — mobile browsers don't allow background mic listening; true passive wake-word would require a native app (out of scope for now).

## Deployment (Docker)

- `docker-compose.yml` orchestrates: **Ollama** (official image, GPU passthrough via NVIDIA Container Toolkit), **SearXNG** (official image), **backend** (custom Dockerfile), **frontend** (custom Dockerfile, nginx).
- Named volumes for Ollama's model cache and the SQLite DB; a bind-mount of the real workspace folder on the host.
- `.env` file holds per-machine config (ports, model names, workspace path).
- Result: SSD upgrade/drive move = copy repo + volumes; new machine = install Docker Desktop + GPU drivers, clone repo, `docker compose up -d`.
- **`DEPLOY.md`** (to be written at M11) — literal, numbered, copy-pasteable runbook with verification checkpoints at each stage, precise enough for a fresh AI session with zero prior context to execute and self-verify. Flags GPU driver/WSL2 setup as the one step needing manual attention.

## Milestones (checkpoints for auto-approval pacing)

Each milestone is sized to roughly one sitting and ends with something concretely verifiable. Four **stop-and-review points** are marked.

1. **M0 — Repo scaffold**: clone this repo, add folder structure, `config.yaml`, `requirements.txt`/`package.json`, `PROGRESS.md`, commit, push. *Verify:* structure exists locally, commit visible on GitHub.
2. **M1 — Ollama connectivity**: `ollama_client.py` wrapper (chat/stream), model pulled. *Verify:* a direct script call gets a real model response.
3. **M2 — Backend skeleton**: FastAPI app, health endpoint, WebSocket echo. *Verify:* health check responds, WS echo works.
4. **M3 — First working agent**: base `Agent` class, Router agent wired to Ollama, one real tool (filesystem list). *Verify:* a WS message triggers a real tool call and streamed response.
5. **M4 — Minimal chat UI**: Vite/React app, WS client, unstyled chat pane. *Verify:* full loop works from an actual browser window.

   **→ Stop-and-review point 1: end-to-end skeleton provably working.**

6. **M5 — Multi-agent separation**: Coder/Researcher/System/Scheduler agents, distinct prompts, allowlists enforced, router dispatch. *Verify:* targeted requests reach the right agent; an out-of-allowlist tool call is rejected.
7. **M6 — Full tool set**: filesystem read/write, guarded shell with confirmation flow, SearXNG search + page fetch. *Verify:* each tool works; sandboxing negative tests pass.
8. **M7 — Scheduler**: APScheduler + SQLite-persisted jobs, basic REST surface. *Verify:* a scheduled test job actually fires.

   **→ Stop-and-review point 2: core functionality complete.**

9. **M8 — Compaction + skills system**: summarization pass, per-agent `skills/` directory + matching step. *Verify:* long conversation stays coherent past compaction threshold; a test skill gets correctly picked up.
10. **M9 — HUD UI polish**: styling, agent switcher, per-agent status indicators. *Verify:* visual check in browser.

    **→ Stop-and-review point 3: usable, personalized product.**

11. **M10 — Docker packaging**: Dockerfiles + `docker-compose.yml`, volumes, `.env`. *Verify:* `docker compose up -d` brings the full stack up from a clean checkout.
12. **M11 — Deployment docs**: `DEPLOY.md` finalized, `PROGRESS.md` discipline confirmed across a simulated fresh session.

    **→ Stop-and-review point 4: portable/deployable.**

13. **M12 (stretch) — Voice**: Piper TTS + faster-whisper STT wired per-agent.
14. **M13 (stretch) — Remote/mobile access**: Tailscale setup, PWA manifest, push-to-talk flow.
15. **M14 (stretch) — Personas**: real agent names/personalities/voices designed and applied.
16. **M15 (stretch) — Tauri packaging** into a standalone desktop app.

## Per-milestone workflow

**Before starting each milestone:**
1. Quick web-research pass on current best practices for that milestone's specific component, rather than reinventing patterns from scratch.
2. Surface the specific decisions that milestone needs from the user (not a generic check-in) — the milestone shouldn't start until they're answered.

**At the end of every milestone:**
1. Report what was built and the result of the *Verify* step (actually run, not assumed).
2. Recommend whether the next milestone needs a stronger model/higher effort (M3, M5, M6, M10, M13 are the likely candidates) or the current level is fine.
3. Flag anything needed from the user before continuing.

**What the user needs to do, to keep this bump-free:**
- Before M1 — check actual free VRAM (`nvidia-smi`).
- Before M3 — decide the workspace root folder (the sandboxing security boundary).
- At every stop-and-review point — actually run the Verify step personally.
- Before M6 — personally try to break the sandboxing (out-of-workspace path, non-allow-listed command).
- Before M10 — confirm Docker Desktop + WSL2 + NVIDIA Container Toolkit installed.
- Before M13 — confirm Tailscale installed/logged in on both laptop and phone.
- Before M14 — have agent names/personalities decided.
- Across sessions/accounts — read `PROGRESS.md` and recent `git log` before continuing.

## First implementation pass — concrete files

```
cassi/
  backend/
    main.py              # FastAPI app, WebSocket + REST routes
    config.py             # loads config.yaml (model name, workspace root, ports)
    agents/
      base.py             # Agent class: system prompt, tool allowlist, run loop
      router.py           # classifies intent, dispatches to specialist agent
      coder.py
      researcher.py
      system_agent.py
      scheduler_agent.py
    tools/
      registry.py         # tool definitions + per-agent allowlist enforcement
      files.py             # sandboxed read/write/list
      shell.py              # allow-listed exec + confirmation flow
      web.py                # SearXNG search + page fetch
    llm/
      ollama_client.py     # thin wrapper: chat(), stream(), tool-calling
    memory/
      db.py                 # SQLite schema + helpers (conversations, jobs)
    config.yaml
  frontend/
    (Vite + React app: chat pane, agent switcher, WebSocket client)
  README.md
  ARCHITECTURE.md          # this file
  PROGRESS.md              # living status log for cross-session/cross-account continuity
```

## Verification

- `ollama pull <model>` + a direct `ollama run` sanity check that the model responds and supports tool calling.
- Backend: run FastAPI locally, hit REST health endpoint, open a WebSocket session and confirm streamed tokens arrive.
- End-to-end: from the UI, ask the Router agent something that requires one real tool call and confirm the tool executes and the result is reflected in the response.
- Confirm the filesystem/shell sandboxing actually rejects an out-of-workspace path / non-allow-listed command as a negative test.
