"""Turn verified episodes into training rows, and check rows by replaying them.

A row is only valid if replaying its tool calls through a fresh ToolBox reproduces every
recorded observation byte for byte and ends in a solved workspace. That makes the
dataset self-checking: a hand-edited transcript fails.
"""
from __future__ import annotations

import hashlib
import json

from .faults import FaultSchedule
from .runner import EpisodeResult
from .tasks import Task
from .tools import ToolBox, Workspace

TOOL_PROTOCOL = (
    "You are an agent in a sandboxed workspace. Tools: list_dir(path), read_file(path), "
    "write_file(path, content), search(pattern), run_tests(). Reply with exactly one JSON "
    "tool call per turn: {\"tool\": name, \"args\": {...}}. Read every tool error before you "
    "act again. When the task is done, reply {\"finish\": true}."
)


def to_row(task: Task, result: EpisodeResult, variant: str) -> dict:
    msgs: list[dict] = [{"role": "system", "content": TOOL_PROTOCOL},
                        {"role": "user", "content": task.instruction}]
    for st in result.steps:
        msgs.append({"role": "assistant",
                     "tool_call": {"tool": st.action["tool"], "args": st.action["args"]}})
        msgs.append({"role": "tool", "name": st.action["tool"], "content": st.observation})
    msgs.append({"role": "assistant", "content": '{"finish": true}'})
    return {"prompt": flatten(msgs), "messages": msgs, "task_id": task.id, "repo": task.repo,
            "variant": variant, "faults": [f.kind for f in task.faults],
            "turns": result.turns, "recovered": result.recovered}


def flatten(msgs: list[dict]) -> list[dict]:
    """A chat-template-safe view: tool results become user turns (the smoke.jsonl shape)."""
    out = []
    for m in msgs:
        if m["role"] == "assistant" and "tool_call" in m:
            out.append({"role": "assistant", "content": json.dumps(m["tool_call"], sort_keys=True)})
        elif m["role"] == "tool":
            out.append({"role": "user", "content": f"TOOL {m['name']} -> {m['content']}"})
        else:
            out.append(m)
    return out


def replay(task: Task, row: dict) -> tuple[bool, str]:
    """Re-run a row's tool calls and compare every observation to what was recorded."""
    ws = Workspace(task.files)
    box = ToolBox(ws, task.test_cmd, FaultSchedule(task.faults))
    msgs = row["messages"]
    i = 0
    while i < len(msgs):
        m = msgs[i]
        if m["role"] == "assistant" and "tool_call" in m:
            res = box.call(m["tool_call"]["tool"], m["tool_call"]["args"])
            nxt = msgs[i + 1] if i + 1 < len(msgs) else None
            if not nxt or nxt["role"] != "tool":
                return False, f"tool call at {i} has no observation"
            if nxt["content"] != res.as_observation():
                return False, f"observation mismatch at {i}: {nxt['content'][:50]!r}"
            i += 2
            continue
        i += 1
    return task.solved(ws)


def row_hash(row: dict) -> str:
    return hashlib.sha256(json.dumps(row["messages"], sort_keys=True).encode()).hexdigest()[:16]


def write_jsonl(rows: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
