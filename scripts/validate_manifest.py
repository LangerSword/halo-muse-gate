"""Validate the competition manifest: it must parse as YAML and keep the required types.

    .venv/bin/python scripts/validate_manifest.py ~/halo-submission/halo-private/competition/submission.yaml
"""
import sys

import yaml

path = sys.argv[1]
d = yaml.safe_load(open(path, encoding="utf-8"))
errors = []
if d.get("schema") != 1:
    errors.append("schema must be 1")
if not isinstance(d.get("track"), str) or not d["track"]:
    errors.append("track must be a non-empty string")
if len(str(d.get("base_commit", ""))) != 40:
    errors.append("base_commit must be 40 hex characters")
run = d.get("run") or {}
if not run.get("command"):
    errors.append("run.command is empty")
if run.get("minutes") is not None and not isinstance(run["minutes"], int):
    errors.append("run.minutes must be an int or null")
res = d.get("result") or {}
for k in ("baseline", "value"):
    if res.get(k) is not None and not isinstance(res[k], (int, float)):
        errors.append(f"result.{k} must be a number or null")
for k, v in (d.get("extra") or {}).items():
    if not isinstance(v, str):
        errors.append(f"extra.{k} must be a string")

print("OK" if not errors else "ERRORS:\n  " + "\n  ".join(errors))
for k in ("track", "title", "final_review", "writeup", "trajectories"):
    print(f"  {k}: {d.get(k)!r}"[:140])
sys.exit(1 if errors else 0)
