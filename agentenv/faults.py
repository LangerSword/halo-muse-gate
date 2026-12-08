"""Deterministic fault injection for agent tool calls.

A fault is addressed by (tool name, 1-based call index), so the same episode script
produces the same failures on every run. Nothing here is random.
"""
from __future__ import annotations

from dataclasses import dataclass

FAULT_KINDS = ("timeout", "malformed_json", "permission_denied", "rate_limit")


@dataclass(frozen=True)
class Fault:
    tool: str
    call: int          # 1-based index of this tool's calls
    kind: str

    def __post_init__(self) -> None:
        if self.kind not in FAULT_KINDS:
            raise ValueError(f"unknown fault {self.kind!r}; use one of {FAULT_KINDS}")
        if self.call < 1:
            raise ValueError("call index is 1-based")


class FaultSchedule:
    """Maps (tool, call index) to a fault kind."""

    def __init__(self, faults: tuple[Fault, ...] = ()) -> None:
        self._by_key = {(f.tool, f.call): f.kind for f in faults}
        if len(self._by_key) != len(faults):
            raise ValueError("two faults address the same (tool, call)")

    def for_call(self, tool: str, call: int) -> str | None:
        return self._by_key.get((tool, call))

    def __len__(self) -> int:
        return len(self._by_key)
