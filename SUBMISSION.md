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

## Paste this into the submission form

**Title**

Teaching Muse Glimmer to Recover From Tool Failures

**One-line description**

We post-train Muse Glimmer 30B in Halo to recover from tool errors in agentic tool use, measured with forced faults and a deterministic grader: 0 to 76% recovery on held-out tasks, and 0/28 to 10/28 on QuixBugs.

**Track**

Meta, Best Muse post-training

**Links**

- Code and report: https://github.com/LangerSword/halo-muse-gate
- Report: https://github.com/LangerSword/halo-muse-gate/blob/main/REPORT.md
- Adapter: https://huggingface.co/langersword/muse-glimmer-recovery-adapter

**Short write-up (if a free-text box appears)**

Most agent evaluations score the final answer, not the end state, so a model that stops after a tool error looks fine. We build a sandboxed workspace with five tools, inject faults deterministically (refused writes, timeouts, malformed observations, 429s), and grade only the end state: the task's own tests pass and the protected test files are unchanged. We then post-train Muse Glimmer 30B with LoRA SFT in Halo on replay-verified agent trajectories, including episodes that fail first, read the error, and only then fix the code.

On a held-out repository with a fault forced in every episode, the base model recovered in 0 of 42 episodes and the adapter in 32 (76%), McNemar p < 0.001; the conservative per-task test gives 11/14 vs 0/14, p = 0.001. The result replicates on a second held-out repository at 62.5%. On QuixBugs, an external benchmark, the adapter solves 10 of 28 against 0 for the base model. The report states the limits plainly: small in-house tasks, one model family, and no gain on tasks cut from a real repository.

```bash
python3 -m unittest discover -s tests -q   # 75 tests
python3 demo.py                           # oracle vs recoverer vs repeater
```

## Before you click submit

1. Adapter link resolves: <https://huggingface.co/LangerSword/muse-glimmer-recovery-adapter>
2. `python3 -m unittest discover -s tests -q` passes (55 tests).
3. The repo is public and `REPORT.md` renders on GitHub.
4. The video is under 60 seconds and names the task, the method and one number.
