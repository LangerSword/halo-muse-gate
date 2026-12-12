"""Muse Glimmer's native ATEM tool protocol, as text.

Its chat template renders tool calls as `<atem:function_calls>` blocks and tool
outputs as `<tool_output name="...">...</tool_output>`, with the tool schemas in the
system block. We used an ad-hoc JSON action instead, so this module lets the harness
speak the format the model was pretrained on.

Why text and not structured `tool_calls`: Halo's SFT path takes plain messages, and a
string is what the template would render anyway. The template's own ATEM macros are the
reference for the exact shape.
"""
from __future__ import annotations

import json
import re

TOOL_DEFS = [
    {"type": "function", "function": {
        "name": "list_dir", "description": "List a directory",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a file",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Write a file",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "search", "description": "Find a string in the workspace files",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}},
                       "required": ["pattern"]}}},
    {"type": "function", "function": {
        "name": "run_tests", "description": "Run the task tests", "parameters": {"type": "object", "properties": {}}}},
]

_INVOKE = re.compile(r"<atem:invoke name=\"([^\"]+)\">(.*?)</atem:invoke>", re.S)
_PARAM = re.compile(r"<atem:parameter name=\"([^\"]+)\">(.*?)</atem:parameter>", re.S)


def atem_call(tool: str, args: dict) -> str:
    """One tool call, in the format the template's render_atem macro produces.

    Values are written raw, not XML-escaped, because the template writes them raw: the
    model was pretrained on `<` and `>` as themselves, so escaping would show it `&lt;`.
    """
    params = "".join(
        f'<atem:parameter name="{k}">{v if isinstance(v, str) else json.dumps(v)}'
        f"</atem:parameter>\n" for k, v in args.items())
    return (f'<atem:function_calls>\n<atem:invoke name="{tool}">\n{params}'
            f"</atem:invoke>\n</atem:function_calls>")


def parse_atem(text: str) -> dict | None:
    """The last ATEM invoke in the reply, as {"tool": ..., "args": {...}}.

    Parameters that are valid JSON become structured values, which is how the
    template renders lists and objects; anything else stays a string.
    """
    matches = list(_INVOKE.finditer(text))
    if not matches:
        return None
    last = matches[-1]
    args: dict = {}
    for pm in _PARAM.finditer(last.group(2)):
        raw = pm.group(2)
        try:
            args[pm.group(1)] = json.loads(raw)
        except json.JSONDecodeError:
            args[pm.group(1)] = raw
    return {"tool": last.group(1), "args": args}


def tool_output(name: str, content: str) -> str:
    return f'<tool_output name="{name}">\n{content}\n</tool_output>'


def to_native_messages(messages: list[dict]) -> list[dict]:
    """Rewrite our structured rows into native text turns.

    An assistant tool call becomes an ATEM block, and a tool result becomes a user
    turn wrapped in <tool_output>. Everything else passes through.
    """
    out = []
    for m in messages:
        if m["role"] == "assistant" and "tool_call" in m:
            tc = m["tool_call"]
            out.append({"role": "assistant", "content": atem_call(tc["tool"], tc["args"])})
        elif m["role"] == "tool":
            out.append({"role": "user", "content": tool_output(m["name"], m["content"])})
        else:
            out.append(dict(m))
    return out
