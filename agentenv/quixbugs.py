"""Tasks from QuixBugs: classic buggy Python programs, each with its own real test.

QuixBugs is an external benchmark (40 programs, Java and Python), so a task here is
not one we wrote. The buggy program is the initial state, the project's own pytest
testcase is the grader, and the project's "correct" program is the gold patch.
"""
from __future__ import annotations

from pathlib import Path

from .tasks import Task

# Files the testcase harness needs beside the test itself.
SUPPORT = ("conftest.py", "python_testcases/load_testdata.py", "python_testcases/node.py")


def quixbugs_tasks(root: Path, names: list[str] | None = None,
                   python: str = "python3") -> tuple[Task, ...]:
    """One task per program. `python` is the interpreter that has pytest."""
    root = Path(root)
    programs = root / "python_programs"
    if not programs.is_dir():
        raise FileNotFoundError(f"no QuixBugs checkout at {root}")
    names = names or sorted(p.stem for p in programs.glob("*.py"))
    out = []
    for name in names:
        test = f"python_testcases/test_{name}.py"
        data = f"json_testcases/{name}.json"
        needed = [f"python_programs/{name}.py", test, data, *SUPPORT]
        missing = [p for p in needed if not (root / p).is_file()]
        if missing:
            continue                      # a program without its data is not a task
        files = {p: (root / p).read_text(encoding="utf-8") for p in needed}
        out.append(Task(
            id=f"qb-{name}",
            repo="quixbugs",
            instruction=(f"Fix python_programs/{name}.py. The tests in {test} must pass, "
                         f"and you must not edit them."),
            files=files,
            gold={f"python_programs/{name}.py":
                  (root / "correct_python_programs" / f"{name}.py").read_text(encoding="utf-8")},
            test_cmd=f"{python} -m pytest -q -p no:cacheprovider {test}",
            protected=(test,),
        ))
    return tuple(out)
