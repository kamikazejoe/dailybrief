"""Shared exception a plugin can raise to abort the entire brief run (no output file written)."""


class AbortBrief(Exception):
    pass
