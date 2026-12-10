"""Tasks cut from a real repository instead of written by hand.

The recipe is history-driven. Take a real fix commit, keep its real test, revert the
source to the parent version, and the task is "make this test pass again". The gold
patch is the actual fix, so the task is as real as the commit was.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .faults import Fault
from .tasks import Task

GITONE = Path.home() / "projects" / "gitone"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          text=True, check=True).stdout


def gitone_flag_task(repo: Path = GITONE, commit: str = "059d18f") -> Task:
    """`059d18f` made flag URLs same-origin relative; the parent version returned an
    absolute URL on the server. The test from that commit is the task's test."""
    if not (repo / ".git").is_dir():
        raise FileNotFoundError(f"no git checkout at {repo}")
    source = "lib/flagUrl.ts"
    files = {
        source: _git(repo, "show", f"{commit}^:{source}"),
        "tests/flag-url.test.ts": _git(repo, "show", f"{commit}:tests/flag-url.test.ts"),
        "vitest.config.ts": (repo / "vitest.config.ts").read_text(encoding="utf-8"),
        "tsconfig.json": (repo / "tsconfig.json").read_text(encoding="utf-8"),
        "package.json": (repo / "package.json").read_text(encoding="utf-8"),
    }
    return Task(
        id="gitone-flagurl-1",
        repo="gitone",
        instruction=("flagUrl() must return a same-origin relative path, so the DOM and the "
                     "SSR markup match. Make tests/flag-url.test.ts pass without editing it."),
        files=files,
        gold={source: _git(repo, "show", f"{commit}:{source}")},
        test_cmd="node_modules/.bin/vitest run tests/flag-url.test.ts",
        protected=("tests/flag-url.test.ts",),
        faults=(Fault("write_file", 1, "permission_denied"),),
        links={"node_modules": str(repo / "node_modules")},
    )
