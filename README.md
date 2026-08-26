# CASSI
CASSI (Can AI Subscriptions Suck It) is my attempt to be as least dependent at AI Cloud Services as possible; capturing 80-85% capability of Claude/ChatGPT, with only the ClaudeCode/Codex missing from CASSI

## Preface
Everyday, I use Claude and ChatGPT more and more; for general brain storming, project feasibility, coding projects, and more. Each month, I pay the same $22.40 to keep my conversations alive. And with every payment, my dependency towards the AI cloud service grows stronger. And as an avid AI hater, who worries about how much water is being consumed and how much "faux pax" value there is in the AI stock market, using these AI services KILLS ME. 

And so the answer to my anguish is **CASSI - Can AI Subscriptions Suck It**. Inspired by Tony Stark's Jarvis and EDITH (Even Dead, I'm The Hero), CASSI is my answer to the truly and completely localized AI for personal use. CASSI will help reduce my dependency on AI Subscriptions, have it run on my laptop (Zephyrus G14 2024, R9, RTX 4070 - 8GB VRAM, 32GB), and capture 80-85% capability of the current Claude/ChatGPT model (as of 08.22.2026), obviously excluding the Claude Code / Codex capabilities. 

## Scope of Functionality
CASSI Can:

- **Run entirely on my own hardware** — Qwen2.5 7B via Ollama, no API keys, no per-message cost, no data leaving the laptop.
- **Split work across specialist agents** — Router, Coder, Researcher, System, and Scheduler, each with its own personality, its own conversation thread, and its own enforced set of tools. Not one assistant wearing different hats; genuinely separate agents.
- **Search and read the web** — via a self-hosted SearXNG instance, searching first rather than guessing from stale training data.
- **Touch local files, carefully** — read, write, and list inside one sandboxed workspace folder, plus allow-listed shell commands that ask before doing anything destructive.
- **Analyze real data files** — Excel, CSV, and text parsed properly with pandas rather than squinted at as a screenshot, so the numbers are exact.
- **Run tasks on a schedule** — recurring background jobs that fire whether or not I'm sitting in front of it.
- **Hold long conversations** — older turns get compacted into a rolling summary so a session doesn't fall apart when it outgrows the context window.
- **Learn new tricks without a rebuild** — skills are markdown files dropped in a folder; new agents are config entries. Neither needs a code change.
- **Answer from my phone** — the laptop does all the compute; the phone is a thin client over Tailscale.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — the locked design and milestone roadmap.
- [PROGRESS.md](PROGRESS.md) — what's built so far and what's next.

