# CASSI — Progress Log

Read this file (and `ARCHITECTURE.md`) at the start of any new session before continuing work — together they contain everything needed to pick up without re-deriving context.

## Status: M1 complete — Ollama connectivity proven, including tool calling

## Done
- Architecture planned and locked — see `ARCHITECTURE.md`.
- GitHub repo: `github.com/Malcolm-Andersen-Co/CASSI`, git/gh CLI authenticated locally.
- Hardware: ASUS Zephyrus G14 2024, Ryzen 9, RTX 4070 (8GB VRAM, ~4.6GB free in practice), 32GB RAM.
- **M0 — Repo scaffold.** Backend package layout with placeholder modules naming the milestone that fills each in; `backend/config.yaml` defining all five agents; `requirements.txt`; `.env.example`; `.gitignore`; `frontend/package.json`; skills format documented.
- **M1 — Ollama connectivity.** `backend/config.py` (typed config loader, env overrides, repo-root-relative paths) and `backend/llm/ollama_client.py` (async chat, streaming, tool calling, typed errors). Verified by `backend/scripts/check_ollama.py`.

## Environment (verified)
- Ollama 0.32.15, Python 3.14.7, Node v22.18.0 — all installed.
- Model in use: **qwen3:8b** (already pulled; no download needed).

## Decisions made during M1
- **Switched the default model from Qwen2.5-Instruct 7B to qwen3:8b.** Newer generation, already present locally, and passed every tool-calling check. Qwen2.5 remains a drop-in fallback via config.
- **All five agents share one model.** Only one ~5GB model fits in the free VRAM, so per-agent models would trigger a ~15s evict-and-reload on every handoff. The per-agent `model` field is kept for future hardware.
- **Thinking disabled** (`think: false`). qwen3 reasons before answering by default; that latency compounds across a multi-hop agent pipeline. The client still exposes the flag for a future "deep think" mode.

## Measured performance (qwen3:8b, warm)
- ~38 tok/s generation; ~0.1s to first streamed token; ~0.6s for a short reply.
- Cold start (first request after idle) costs ~15s to load the model into VRAM.

## Next
- **M2 — Backend skeleton.** FastAPI app, health endpoint, WebSocket echo using the locked message envelope. No LLM wired in yet.

## Needed from Malcolm before M3
- **Decide the workspace root folder** — the one directory the file and shell tools may touch. Currently `./workspace` inside the repo (safe default, gitignored). If real work should happen elsewhere (e.g. `C:\Users\cross\CASSI-workspace`), set `CASSI_WORKSPACE_ROOT` in `.env` or change `workspace.root` in `backend/config.yaml`.

## Open decisions not yet made
- Workspace root path (needed before M3 — see above).
- Exact shell command allowlist (needed before M6).
- Real names/personalities for the five agents (needed before M14; placeholders fine until then).

## Milestone log
- **M0** — scaffold committed and pushed. Verified: structure exists, commit visible on GitHub.
- **M1** — Ollama client and config loader. Verified by `python backend/scripts/check_ollama.py`: Ollama reachable, model pulled, chat returns text, streaming yields incremental chunks, model emits a well-formed tool call, and model uses the tool result it gets back. All six checks pass.
