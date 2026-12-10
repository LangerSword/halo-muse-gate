# Submission checklist

Track: **Meta, Best Muse post-training** (the entry is also eligible for the Hugging
Face post-training track and the AWS best-overall pool).
Team: Lakshaya Sharma.

## What the terms require, and where it is

| Requirement | Status |
|---|---|
| Uses Halo (`halo launch sft`) | Yes: `configs/muse-glimmer-sft-recovery.yaml` |
| Uses the Partner's technology (Meta Muse Glimmer) | Yes: `meta-models/Muse-Glimmer-30B` |
| Code and configs public | Yes: <https://github.com/LangerSword/halo-muse-gate> |
| Halo modifications under the Halo License | None made. If any appear, they stay under that license |
| Everything else Apache-2.0 | Yes: `LICENSE` |
| Write-up of the approach | `REPORT.md` |
| Adapter on the Hub | `LangerSword/muse-glimmer-recovery-adapter`, published by `jobs/publish_in_job.sh` |
| Results we actually obtained | Yes: `results/` holds the raw paired outcomes, and `stats.py` recomputes the tests |
| No benchmark tailoring, no hidden data, no sandbox escape | The grader is deterministic, the split is by repo, and the test files are protected |
| 60-second video summary | Script in `demo_script.md`. Recording is yours |

## The headline numbers

- Held-out `search-svc`, 14 tasks, faults forced on every episode, 3 seeds:
  base **0/42**, post-trained **32/42 (76%)**, McNemar **p < 0.001**; one vote per task
  **11/14 vs 0/14, p = 0.001**.
- Replicated on held-out `auth-svc`, 8 tasks: **15/24 (62.5%)**, p < 0.001; per task
  p = 0.062.

## Known limits, stated up front

- Small in-house tasks, one model family, one checkpoint.
- Real-repository check was null (0/2 vs 0/2).

## Before you click submit

1. Adapter link resolves: <https://huggingface.co/LangerSword/muse-glimmer-recovery-adapter>
2. `python3 -m unittest discover -s tests -q` passes (55 tests).
3. The repo is public and `REPORT.md` renders on GitHub.
4. The video is under 60 seconds and names the task, the method and one number.
