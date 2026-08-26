# CASSI — Progress Log

Read this file (and `ARCHITECTURE.md`) at the start of any new session before continuing work — together they contain everything needed to pick up without re-deriving context.

## Status: M0 complete — scaffold in place, no working code yet

## Done
- Architecture fully planned and locked — see `ARCHITECTURE.md`.
- GitHub repo confirmed: `github.com/Malcolm-Andersen-Co/CASSI`, git/gh CLI authenticated locally.
- Hardware confirmed: ASUS Zephyrus G14 2024, Ryzen 9, RTX 4070 (8GB VRAM), 32GB RAM.
- **M0 — Repo scaffold.** Backend package layout (`agents/`, `tools/`, `llm/`, `memory/`, `skills/`, `tests/`) with placeholder modules naming the milestone that fills each one in; `backend/config.yaml` with all five agents defined (name, model, personality, `voice_model`, enforced tool allowlist); `backend/requirements.txt`; `.env.example`; `.gitignore`; `frontend/package.json`; skills format documented in `backend/skills/README.md`; README scope section filled in.

## Next
- **M1 — Ollama connectivity.** Implement `backend/llm/ollama_client.py` (chat/stream/tool-calling) and `backend/config.py`; pull `qwen2.5:7b-instruct-q4_K_M`; verify with a direct script call.

## Needed from Malcolm before M1
- Install Ollama if it isn't already (`ollama --version` to check).
- Run `nvidia-smi` and report free VRAM, to confirm the 7B Q4 tier is right in practice once Windows has its share.

## Open decisions not yet made
- **Workspace root folder path** — needed before M3. Currently defaulted to `./workspace` inside the repo; decide whether that's right or it should point somewhere real (e.g. a dedicated `C:\Users\cross\CASSI-workspace`).
- **Exact shell command allowlist** — needed before M6.
- **Real names/personalities for the five agents** — needed before M14; placeholders in `config.yaml` are fine until then.

## Milestone log
- **M0** — scaffold committed and pushed. Verified: structure exists, `git log` shows the commit, commit visible on GitHub.
