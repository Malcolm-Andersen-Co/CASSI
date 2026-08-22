# CASSI — Progress Log

Read this file (and `ARCHITECTURE.md`) at the start of any new session before continuing work — together they contain everything needed to pick up without re-deriving context.

## Status: Planning complete, implementation not started

## Done
- Architecture fully planned and locked — see `ARCHITECTURE.md`.
- GitHub repo confirmed: `github.com/Malcolm-Andersen-Co/CASSI`, git/gh CLI authenticated locally.
- Hardware confirmed: ASUS Zephyrus G14 2024, Ryzen 9, RTX 4070 (8GB VRAM), 32GB RAM.

## In progress
- Nothing yet — next up is **M0 (repo scaffold)**.

## Next
- M0: add folder structure, `config.yaml`, `requirements.txt`/`package.json`, commit, push.
- Before M1: check actual free VRAM (`nvidia-smi`) to confirm the 7B model tier assumption.
- Before M3: decide the workspace root folder (the sandboxing security boundary) — not yet decided.

## Open decisions not yet made
- Workspace root folder path (needed before M3).
- Real names/personalities for the five agents (needed before M14; placeholders fine until then).
- Exact shell command allowlist (needed before M6).

## Milestone log
(Nothing completed yet — see M0 in ARCHITECTURE.md.)
