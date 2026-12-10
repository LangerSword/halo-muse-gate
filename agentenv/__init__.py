"""Agentic tool-use recovery environment.

Deterministic, offline, CPU-only: a sandboxed workspace, a fixed tool set, injected
faults, and an end-state grader. See SCOPE.md for what this is for.
"""
from .faults import FAULT_KINDS, Fault, FaultSchedule
from .policies import OraclePolicy, RecovererPolicy, RepeaterPolicy, ScriptedPolicy
from .runner import EpisodeResult, run_episode, summarize
from .tasks import TASKS, Task, by_id, split_repos
from .task_library import EVERY_TASK, LONG_HORIZON_TASKS
from .tools import TOOL_NAMES, ToolBox, ToolResult, Workspace

__all__ = [
    "FAULT_KINDS", "Fault", "FaultSchedule", "TOOL_NAMES", "ToolBox", "ToolResult",
    "Workspace", "Task", "TASKS", "by_id", "split_repos", "EpisodeResult", "run_episode",
    "summarize", "OraclePolicy", "RecovererPolicy", "RepeaterPolicy", "ScriptedPolicy",
    "EVERY_TASK", "LONG_HORIZON_TASKS",
]
