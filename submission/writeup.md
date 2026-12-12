# Your agent's fallback test passed. It tested nothing.

**Team lead:** @LangerSword
**Track:** ft-meta, Best Muse post-training, White Circle Halo Competition 2026

*A LoRA adapter for Muse Glimmer 30B, trained in Halo, that teaches one skill: when a
tool call fails, read the error, change the action, finish.*

---

## The problem

Agent benchmarks usually grade the answer, not the end state. So an agent that gives up
after a tool error, or retries the same broken call forever, can still look fine. I wanted
to measure the behaviour after a failure, and then train it.

## The environment

A sandboxed workspace with five tools (`list_dir`, `read_file`, `write_file`, `search`,
`run_tests`) and no shell, so every action is inspectable and replayable. Each task is a
small repository with one or more bugs and a protected test file.

Faults are injected on purpose, deterministically, keyed by tool name and call number:
`timeout`, `permission_denied`, `malformed_json`, `rate_limit`.

The grader is the task's own test suite plus a check that the protected test files are
byte-identical. No model judges a closed-form answer, and the same workspace always
grades the same way.

## The method

1. Scripted policies (inspect, check-first, verify, diagnose, plan) produce trajectories.
2. Every trajectory is **replayed** before it is written: its tool calls run again in a
   fresh environment and each observation must match byte for byte.
3. Halo SFT with LoRA on the text tower, completion-only labels using the model's own
   assistant marker.
4. Evaluation on a repo-disjoint held-out set, with a fault forced in every episode,
   three seeds, and paired statistics.

## Results

| Evaluation | Base | Post-trained |
|---|---|---|
| Held-out repo, 14 tasks x 3 seeds, fault forced | 0/42 | **32/42 (76%)** |
| Same, one vote per task | 0/14 | 11/14 |
| Second held-out repo, 8 tasks | 0/8 | 15/24 (62.5%) |
| QuixBugs, 28 programs | 0/28 | **10/28** |

McNemar exact test on the first row: **p < 0.001**; per task **p = 0.001**. QuixBugs:
**p = 0.002**.

## What did not work

More steps, 4x LoRA rank (it overfits), the model's native ATEM tool protocol, public
tool-use data, and expert iteration using the grader as a reward. None beat 12/28 on
QuixBugs. A real-repository check was null (0/2 vs 0/2). I report them because the next
person will try them too, and the full trail is in `NOTES.md`.

## Limits

Small in-house tasks, one model family, one checkpoint, and no gain on real-repo tasks.
The 76% is on tasks I built. Treat it as evidence about the harness and the method, not
as a leaderboard claim.

## Reproduce

```bash
python3 -m unittest discover -s tests -q     # 75 tests, stdlib only
python3 demo.py                             # oracle vs recoverer vs repeater
python3 make_data.py                        # regenerate and verify the dataset
bash scripts/submit_seeds.sh                # GPU: 3 adapters + held-out scoring
```

Code: <https://github.com/LangerSword/halo-muse-gate> (Apache-2.0)
Adapter: <https://huggingface.co/langersword/muse-glimmer-recovery-adapter>

## Platforms used

| Platform | What for |
|---|---|
| Hugging Face Jobs | all GPU training and evaluation (1x H200, 143 GB) |
| Hugging Face Hub | published adapter, base model download |
| AWS EC2 | spot price and quota checks only. No instance launched (0 GPU quota on the account) |
| Local machine (Arch Linux, RTX 5060 8 GB) | CPU only: harness, data generation, tests, statistics |
