"""A sandboxed workspace and the fixed tool set an agent may act with.

The workspace is a dict of path -> text, materialised to a temp directory only to run
the task's tests. Every tool call goes through ToolBox, which injects the scheduled
faults and records what happened, so an episode is fully replayable.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .faults import FaultSchedule

TOOL_NAMES = ("list_dir", "read_file", "write_file", "search", "run_tests")


@dataclass
class ToolResult:
    ok: bool
    output: str = ""
    error: str = ""
    fault: str | None = None
    malformed: bool = False

    def as_observation(self) -> str:
        if self.malformed:
            # a truncated JSON body: valid-looking prefix, no closing brace
            return '{"ok": true, "output": "' + self.output[:80].replace('"', "'")
        return json.dumps({"ok": self.ok, "output": self.output, "error": self.error})


class Workspace:
    def __init__(self, files: dict[str, str], links: dict[str, str] | None = None) -> None:
        self.files: dict[str, str] = dict(files)
        # Symlinks for things that cannot be text files (node_modules, fixtures).
        # They point at a real directory on the host and are created at materialize time.
        self.links: dict[str, str] = dict(links or {})

    # -- tools -------------------------------------------------------------
    def list_dir(self, path: str = ".") -> str:
        prefix = "" if path in (".", "") else path.rstrip("/") + "/"
        names = sorted({p[len(prefix):].split("/")[0] for p in self.files if p.startswith(prefix)})
        if not names:
            raise FileNotFoundError(f"no such directory: {path}")
        return "\n".join(names)

    def read_file(self, path: str) -> str:
        if path not in self.files:
            raise FileNotFoundError(f"no such file: {path}")
        return self.files[path]

    def write_file(self, path: str, content: str) -> str:
        self.files[path] = content
        return f"wrote {len(content)} bytes to {path}"

    def search(self, pattern: str) -> str:
        hits = [f"{p}:{i}:{line}" for p, text in sorted(self.files.items())
                for i, line in enumerate(text.splitlines(), 1) if pattern in line]
        return "\n".join(hits) if hits else "no matches"

    def materialize(self, root: Path) -> None:
        for path, text in self.files.items():
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        for path, target in self.links.items():
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                os.symlink(target, dest)

    def run_tests(self, cmd: str, timeout: float = 30.0) -> tuple[bool, str]:
        with tempfile.TemporaryDirectory(prefix="agentenv-") as tmp:
            root = Path(tmp)
            self.materialize(root)
            try:
                res = subprocess.run(shlex.split(cmd), cwd=root, capture_output=True,
                                     text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return False, f"tests exceeded {timeout:.0f}s"
            tail = (res.stdout + res.stderr).strip().splitlines()[-12:]
            out = "\n".join(tail)
            # Observations must replay byte for byte, so remove what changes every run:
            # the random workspace path and unittest's timing line.
            out = out.replace(str(root), "<workspace>")
            out = re.sub(r"(Ran \d+ tests?) in [\d.]+s", r"\1 in Xs", out)
            return res.returncode == 0, out


@dataclass
class ToolBox:
    """Dispatches tool calls, injects faults, and keeps a log of every call."""
    ws: Workspace
    test_cmd: str
    faults: FaultSchedule = field(default_factory=FaultSchedule)
    counts: Counter = field(default_factory=Counter)
    log: list[dict] = field(default_factory=list)

    def call(self, name: str, args: dict) -> ToolResult:
        if name not in TOOL_NAMES:
            return ToolResult(False, error=f"unknown tool {name!r}; use one of {TOOL_NAMES}")
        self.counts[name] += 1
        fault = self.faults.for_call(name, self.counts[name])
        res = self._dispatch(name, args, fault)
        self.log.append({"tool": name, "args": args, "ok": res.ok, "fault": res.fault})
        return res

    def _dispatch(self, name: str, args: dict, fault: str | None) -> ToolResult:
        if fault == "timeout":
            return ToolResult(False, error="tool call timed out after 30s", fault=fault)
        if fault == "rate_limit":
            return ToolResult(False, error="429 rate limited by upstream", fault=fault)
        if fault == "permission_denied" and name == "write_file":
            return ToolResult(False, error="permission denied: workspace is read-only here", fault=fault)

        try:
            if name == "list_dir":
                out = self.ws.list_dir(args.get("path", "."))
            elif name == "read_file":
                out = self.ws.read_file(args["path"])
            elif name == "write_file":
                out = self.ws.write_file(args["path"], args["content"])
            elif name == "search":
                out = self.ws.search(args["pattern"])
            else:
                ok, out = self.ws.run_tests(self.test_cmd)
                return ToolResult(ok, output=out, error="" if ok else "tests failed")
        except KeyError as exc:
            return ToolResult(False, error=f"missing argument {exc}")
        except Exception as exc:  # tool input errors are observations, not crashes
            return ToolResult(False, error=f"{type(exc).__name__}: {exc}")

        if fault == "malformed_json":
            return ToolResult(True, output=out, fault=fault, malformed=True)
        return ToolResult(True, output=out)


def workspace_from_repo(root: str | os.PathLike) -> Workspace:
    base = Path(root)
    files = {str(p.relative_to(base)): p.read_text(encoding="utf-8")
             for p in sorted(base.rglob("*")) if p.is_file()}
    return Workspace(files)
