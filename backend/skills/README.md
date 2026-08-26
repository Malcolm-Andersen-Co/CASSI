# Skills

Each agent has a folder here. A skill is one markdown file holding specialized
know-how the agent only needs sometimes — kept out of the base system prompt so
prompts stay lean and skills can accumulate freely over time.

Before each agent turn, a cheap matching step reads every skill's `description`
and injects the 0-2 most relevant skills into that turn's context. Wired up at M8.

## Format

```markdown
---
name: excel-analysis
description: Loading, summarizing, and charting .xlsx/.csv data with pandas
---

Instructions the agent should follow when this skill matches...
```

Only `name` and `description` are required. The `description` is what the matcher
reads, so write it as a trigger ("when the user asks about X"), not a title.

A skill may sit alongside a script it tells the agent to run — reference the
script by relative path from the skill file.

## Adding one

Drop a new `.md` file in the right agent's folder. No code change, no restart
logic beyond reloading the skill index.
