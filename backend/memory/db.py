"""SQLite schema and helpers.

Conversations are scoped per-agent (agent_id), matching the separate-threads
decision in ARCHITECTURE.md. Also holds scheduled jobs and the structured
turn log. Filled in at M3.
"""
