"""Sandboxed filesystem tools: list, read, write.

All paths resolve against the configured workspace root; anything resolving
outside it is rejected. Filled in at M3 (list) and M6 (read/write).
"""
