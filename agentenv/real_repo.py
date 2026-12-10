"""Tasks cut from a real repository's history, in any language.

The recipe is history-driven. Take a real fix commit, keep its real test, revert the
source to the parent version, and the task is "make this test pass again". The gold
patch is the actual fix, so the task is as real as the commit was.

Nothing here is language-specific. Changed files are split into tests and source by path
convention, and the caller supplies the command that runs the tests. That command is a
shell string, so it can be `python -m unittest`, `cargo test`, `go test ./...`,
`mvn -q test` or `node_modules/.bin/vitest run`.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .faults import Fault
from .tasks import Task

GITONE = Path.home() / "projects" / "gitone"

# One pattern for the common conventions, not one per language:
#   tests/, test/, spec/, __tests__/            directories
#   test_x.py, x_test.go, x.test.ts, x.spec.js  file names
TEST_RE = re.compile(
    r"(^|/)(tests?|spec|__tests__)/"
    r"|(^|/)(conftest\.py|test_[^/]+|[^/]+_test\.\w+|[^/]+\.(test|spec)\.\w+)$"
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          text=True, check=True).stdout


def _exists(repo: Path, rev: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "cat-file", "-e", rev],
                          capture_output=True).returncode == 0


def classify(paths: list[str]) -> tuple[list[str], list[str]]:
    """Split changed paths into (tests, source) by convention."""
    tests = [p for p in paths if TEST_RE.search(p)]
    return tests, [p for p in paths if p not in tests]


def task_from_history(repo: Path, commit: str, *, task_id: str, test_cmd: str,
                      instruction: str | None = None, extra_files: tuple[str, ...] = (),
                      links: dict[str, str] | None = None,
                      faults: tuple[Fault, ...] = ()) -> Task:
    """Build a Task from a commit that changed both tests and source."""
    if not (repo / ".git").is_dir():
        raise FileNotFoundError(f"no git checkout at {repo}")
    changed = [p for p in _git(repo, "show", "--name-only", "--format=", commit).splitlines() if p]
    tests, sources = classify(changed)
    # Only files that existed before the fix can be reverted to a "buggy" version.
    sources = [p for p in sources if _exists(repo, f"{commit}^:{p}")]
    if not tests or not sources:
        raise ValueError(f"{commit} does not change both tests and existing source: "
                         f"tests={tests} source={sources}")

    files = {p: _git(repo, "show", f"{commit}^:{p}") for p in sources}
    files.update({p: _git(repo, "show", f"{commit}:{p}") for p in tests})
    for p in extra_files:
        files[p] = (repo / p).read_text(encoding="utf-8")

    return Task(
        id=task_id,
        repo=repo.name,
        instruction=instruction or (
            "Make the failing tests pass without editing any test file: " + ", ".join(tests)),
        files=files,
        gold={p: _git(repo, "show", f"{commit}:{p}") for p in sources},
        test_cmd=test_cmd,
        protected=tuple(tests),
        faults=faults,
        links=dict(links or {}),
    )


def gitone_flag_task(repo: Path = GITONE, commit: str = "059d18f") -> Task:
    """`059d18f` made flag URLs same-origin relative; the parent returned an absolute
    URL on the server. The test from that commit is the task's test."""
    return task_from_history(
        repo, commit,
        task_id="gitone-flagurl-1",
        test_cmd="node_modules/.bin/vitest run tests/flag-url.test.ts",
        instruction=("flagUrl() must return a same-origin relative path, so the DOM and the "
                     "SSR markup match. Make tests/flag-url.test.ts pass without editing it."),
        extra_files=("vitest.config.ts", "tsconfig.json", "package.json"),
        links={"node_modules": str(repo / "node_modules")},
        faults=(Fault("write_file", 1, "permission_denied"),),
    )
