#!/usr/bin/env python3
"""Build a sanitized trajectory archive for the submission.

    python3 scripts/package_trajectories.py [--out /tmp/trajectories]

What goes in:
  * request dumps of the sessions used for this submission (Hermes stores these as
    JSON under ~/.hermes/sessions/), with every Authorization value replaced
  * the subagent transcripts from this project (~/.hermes/cache/delegation/live/)
  * a README that says exactly what is there and what was removed

Then it scans the archive's contents for secret patterns and refuses to write one if
anything matches.
"""
import argparse
import json
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

SESSION_PREFIX = "request_dump_local-"
# This submission's session, and the subagent delegations it spawned.
SESSION_ID = "local-93b9d8fb3e9486e71beaf8d887132490946d6b4e5ce4fa0f6b5915a0440c7e2c"
DELEGATIONS = ("deleg_087ecbb4", "deleg_c55a326d", "deleg_bd0ba141", "deleg_2d0c4de2")
DELEG_ROOT = Path.home() / ".hermes/cache/delegation/live"
SECRET_PATTERNS = {
    "hf token": r"hf_[A-Za-z0-9]{30,}",
    "openai-style key": r"sk-[A-Za-z0-9]{20,}",
    "github oauth": r"gho_[A-Za-z0-9]{30,}",
    "github pat": r"github_pat_[A-Za-z0-9_]{30,}",
    "aws key id": r"AKIA[0-9A-Z]{16}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "bearer value": r"Bearer (?!\*\*\*)[A-Za-z0-9._\-]{20,}",
}


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("Bearer REDACTED" if k.lower() == "authorization" else redact(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/trajectories")
    ap.add_argument("--session-id", default=SESSION_ID)
    ap.add_argument("--delegations", nargs="+", default=list(DELEGATIONS))
    args = ap.parse_args()

    out = Path(args.out)
    shutil.rmtree(out, ignore_errors=True)
    (out / "sessions").mkdir(parents=True)
    (out / "subagents").mkdir()

    dumps = sorted((Path.home() / ".hermes/sessions").glob(f"request_dump_{args.session_id}*.json"))
    kept = 0
    for dump in dumps:
        try:
            data = json.loads(dump.read_text(encoding="utf-8", errors="ignore"))
        except json.JSONDecodeError:
            continue
        (out / "sessions" / dump.name).write_text(json.dumps(redact(data)), encoding="utf-8")
        kept += 1

    subs = 0
    for deleg in args.delegations:
        for log in (DELEG_ROOT / deleg).glob("task-*.log"):
            shutil.copy2(log, out / "subagents" / f"{deleg}-{log.name}")
            subs += 1

    (out / "README.md").write_text(
        "# Trajectories\n\n"
        "Agent session logs from the work on `halo-muse-gate`.\n\n"
        "| Folder | Contents |\n|---|---|\n"
        f"| `sessions/` | {kept} Hermes request dumps of the session used for this submission |\n"
        f"| `subagents/` | {subs} subagent transcripts (task text and tool calls) |\n\n"
        "Every `Authorization` header value was replaced with `Bearer REDACTED`. "
        "No other edit was made.\n", encoding="utf-8")

    # scan everything that will ship
    hits = {}
    for path in out.rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for name, pattern in SECRET_PATTERNS.items():
            n = len(re.findall(pattern, text))
            if n:
                hits.setdefault(name, []).append(f"{path.name}: {n}")
    if hits:
        print("REFUSING to package: secret patterns found")
        for name, where in hits.items():
            print(f"  {name}: {where}")
        return 1

    archive = out.with_suffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(out, arcname="trajectories")
    size = archive.stat().st_size
    print(f"{kept} session dumps, {subs} subagent logs, no secret patterns")
    print(f"wrote {archive} ({size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
