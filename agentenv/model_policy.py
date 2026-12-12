"""A policy backed by a language model, speaking the tool-call protocol.

The model sees exactly the message format used for training (see agentenv.data):
a system prompt that lists the tools, the task instruction, then alternating
assistant tool calls and tool observations. Its reply is parsed as one JSON action.

Inference is behind a tiny client protocol, so the logic is testable on CPU with a
fake client and usable against any OpenAI-compatible endpoint in practice.
"""
from __future__ import annotations

import json
import re
import urllib.request
from typing import Any, Callable, Protocol

from .data import TOOL_PROTOCOL
from .tasks import Task

Client = Callable[[list[dict]], str]


class ChatClient(Protocol):
    def __call__(self, messages: list[dict]) -> str: ...


_DECODER = json.JSONDecoder()


def parse_action(text: str) -> dict[str, Any] | None:
    """Return the model's action: the LAST well-formed action object in the reply.

    Models reason before they answer, and that reasoning can itself contain JSON, so
    the first object in the text is often not the action. A greedy regex is worse: with
    two objects it spans both and parses neither. We scan every '{' with raw_decode,
    which understands nested braces, and keep the last object that looks like an action.
    """
    found: dict[str, Any] | None = None
    i = text.find("{")
    while i != -1:
        try:
            obj, end = _DECODER.raw_decode(text, i)
        except json.JSONDecodeError:
            i = text.find("{", i + 1)
            continue
        if isinstance(obj, dict) and (obj.get("finish") or "tool" in obj):
            obj.setdefault("args", {})
            found = obj
        i = text.find("{", end)
    return found


class ModelPolicy:
    """Decides the next action by asking a model.

    A reply that is not a valid action gets exactly one correction turn, which is
    what a careful operator would do; after that the episode ends.
    """

    name = "model"

    def __init__(self, client: ChatClient, task: Task, max_repairs: int = 1) -> None:
        self.client = client
        self.task = task
        self.max_repairs = max_repairs
        self.repairs = 0
        self.transcript: list[dict] = [
            {"role": "system", "content": TOOL_PROTOCOL},
            {"role": "user", "content": task.instruction},
        ]

    def next_action(self, history: list[dict], task: Task) -> dict[str, Any]:
        if history:
            last = history[-1]
            if last.get("ok"):
                self.transcript.append({"role": "user", "content": f"TOOL {last['action']['tool']} -> {last['observation']}"})
            else:
                self.transcript.append({"role": "user", "content": f"TOOL {last['action']['tool']} -> ERROR {last['observation']}"})
        reply = self.client(list(self.transcript))
        action = parse_action(reply)
        if action is None:
            if self.repairs < self.max_repairs:
                self.repairs += 1
                self.transcript.append({"role": "assistant", "content": reply[:400]})
                self.transcript.append({"role": "user", "content":
                                        'Reply with exactly one JSON object: {"tool": name, "args": {...}} '
                                        'or {"finish": true}.'})
                return self._ask_again(task)
            return {"finish": True}
        self.transcript.append({"role": "assistant", "content": json.dumps(action, sort_keys=True)})
        return action

    def _ask_again(self, task: Task) -> dict[str, Any]:
        reply = self.client(list(self.transcript))
        action = parse_action(reply)
        if action is None:
            return {"finish": True}
        self.transcript.append({"role": "assistant", "content": json.dumps(action, sort_keys=True)})
        return action


class OpenAIClient:
    """Minimal OpenAI-compatible chat client (no dependencies)."""

    def __init__(self, base_url: str, model: str, api_key: str = "none",
                 temperature: float = 0.0, max_tokens: int = 512, timeout: float = 120) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

    def __call__(self, messages: list[dict]) -> str:
        body = json.dumps({"model": self.model, "messages": messages,
                           "temperature": self.temperature, "max_tokens": self.max_tokens}).encode()
        req = urllib.request.Request(self.url, data=body, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.load(r)
        return data["choices"][0]["message"]["content"] or ""


def scripted_client(replies: list[str]) -> Client:
    """A fake client for tests: returns the given replies in order, then finishes."""
    queue = list(replies)

    def call(messages: list[dict]) -> str:
        return queue.pop(0) if queue else '{"finish": true}'

    return call
