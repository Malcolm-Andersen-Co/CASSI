"""Tool registry and per-agent allowlist enforcement.

Every tool declares the same contract, fixed from M3 onward:
    {name, description, json_schema, allowed_agents, requires_confirmation}

The allowlist is checked in code before a tool executes — a model asking for a
tool its agent isn't granted is rejected here, not merely discouraged by prompt.
Filled in at M3.
"""
