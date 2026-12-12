# Your agent's fallback test passed. It tested nothing.

**Team lead:** @LangerSword
**Track:** ft-meta, Best Muse post-training, White Circle Halo Competition 2026

*I trained a LoRA adapter for Muse Glimmer 30B in Halo. It teaches one skill. When a tool
call fails, the model reads the error, changes the action, and finishes the task.*

---

## The problem

Most agent benchmarks grade the answer. They do not grade the end state. An agent can give
up after a tool error. It can also retry the same broken call. It still looks fine.

I wanted to measure the behaviour after a failure. Then I trained it.

## The environment

The workspace is sandboxed. It has five tools: `list_dir`, `read_file`, `write_file`,
`search` and `run_tests`. It has no shell. Every action is inspectable and replayable.

Each task is a small repository. It has one or more bugs. It also has a protected test file.

The environment injects faults on purpose. The schedule is deterministic. It is keyed by
tool name and call number. The fault kinds are `timeout`, `permission_denied`,
`malformed_json` and `rate_limit`.

The grader is the task's own test suite. It also checks that the protected test files are
byte-identical. No model judges a closed-form answer. The same workspace always gets the
same grade.

## The method

1. Scripted policies produce trajectories. They inspect, check first, verify, diagnose and
   plan.
2. Every trajectory is replayed before it is written. The tool calls run again in a fresh
   environment. Each observation must match byte for byte.
3. Halo trains with LoRA on the text tower. The labels are completion only. They use the
   model's own assistant marker.
4. Evaluation uses a held-out repository. Every episode carries a fault. Three seeds give
   three adapters. The statistics are paired.

## Results

| Evaluation | Base | Post-trained |
|---|---|---|
| Held-out repo, 14 tasks x 3 seeds, fault forced | 0/42 | **32/42 (76%)** |
| Same, one vote per task | 0/14 | 11/14 |
| Second held-out repo, 8 tasks | 0/8 | 15/24 (62.5%) |
| QuixBugs, 28 programs | 0/28 | **10/28** |

The McNemar exact test on the first row gives **p < 0.001**. The per-task test gives
**p = 0.001**. QuixBugs gives **p = 0.002**.

## What did not work

I tried more steps, 4x LoRA rank, the model's native ATEM tool protocol, public tool-use
data, and expert iteration with the grader as a reward. The higher rank overfits. None of
them beat 12/28 on QuixBugs. A check on a real repository was null (0/2 vs 0/2). I report
them because the next person will try them too. The full trail is in `NOTES.md`.

## Limits

The tasks are small and in-house. I trained one model family and one checkpoint. The
adapter gives no gain on real-repo tasks. The 76% is on tasks I built. Treat it as evidence
about the harness and the method. Do not treat it as a leaderboard claim.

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
