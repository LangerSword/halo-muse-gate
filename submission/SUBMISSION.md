# Teaching Muse Glimmer to Recover From Tool Failures

Team lead: @LangerSword

Track: **ft-meta** (Meta, Best Muse post-training)

## What I did and why

An agent is only as good as its behaviour after an error. Most agent evaluations
score the final answer, not the end state, so a model that stops after a tool error,
or repeats the same failing call, still looks fine.

I built an environment that makes that failure visible, then post-trained Muse
Glimmer 30B to recover from it inside Halo.

## Method

- **Environment** (`agentenv/`): a sandboxed workspace with five tools (`list_dir`,
  `read_file`, `write_file`, `search`, `run_tests`) and no shell. Tasks are small
  repositories with a bug and a protected test file.
- **Faults**: a deterministic schedule keyed by (tool, call number), so an episode
  replays exactly. Kinds: `timeout`, `permission_denied`, `malformed_json`, `rate_limit`.
- **Grader**: the task's own tests must pass **and** the protected test files must be
  unchanged. No LLM judge for a closed-form answer.
- **Data**: scripted policies (inspect, check-first, verify, diagnose, plan) produce
  trajectories, and every row is replayed before it is written (tool calls re-run,
  observations compared byte for byte). 359 rows over 42 tasks.
- **Training**: Halo `launch sft`, LoRA r=16 alpha=32 on `q k v o` and `gate up down`,
  60 steps, LR 5e-5, completion-only labels with the model's own assistant marker,
  max length 2048. Only the text tower trains; the vision tower is frozen.
- **Evaluation**: the held-out repository is never in training. Faults are forced in
  every episode, three adapters come from three seeded shuffles, and the base arm is
  deterministic. Paired McNemar exact test plus a bootstrap interval.

## Results

| Evaluation | Base | Post-trained |
|---|---|---|
| Held-out repo, 14 tasks x 3 seeds, fault forced | 0/42 | **32/42 (76%)** |
| Same, one vote per task | 0/14 | 11/14 |
| Second held-out repo, 8 tasks | 0/8 | 15/24 (62.5%) |
| QuixBugs (external benchmark), 28 programs | 0/28 | **10/28** |

Paired tests: p < 0.001 (42 pairs) and p = 0.001 (per task) on the first; p < 0.001 and
p = 0.062 on the second; p = 0.002 on QuixBugs.

I also tried and report the negatives: more steps, 4x LoRA rank, the model's native ATEM
protocol, public tool-use data, and expert iteration with the grader as a reward. None
beat 12/28 on QuixBugs, and the higher-rank run overfit. A real-repository check was
null (0/2 vs 0/2). The full trail is in `NOTES.md`.

## How to reproduce

```bash
python3 -m unittest discover -s tests -q     # 75 tests, stdlib only
python3 demo.py                             # oracle vs recoverer vs repeater
python3 make_data.py                        # regenerate and verify the dataset
bash scripts/submit_seeds.sh                # GPU: 3 adapters + held-out scoring
```

## Third-party materials

| Material | Version | Use |
|---|---|---|
| whitecircle/halo | the `competition` branch image `public.ecr.aws/whitecircle/halo:hopper` | training framework |
| meta-models/Muse-Glimmer-30B | as served on the Hub | base model |
| QuixBugs | master checkout | external evaluation only |
| APIGen-MT-5k (Salesforce, CC-BY-4.0) | Hub snapshot | tested as extra SFT data; **not** in the submitted adapter |
| transformers | 5.26.0 (in the image) | model loading |
| peft | as shipped in the image | LoRA |

## Platforms used

| Platform | What for |
|---|---|
| Hugging Face Jobs | all GPU training and evaluation (1x H200, 143 GB), about 20 jobs |
| Hugging Face Hub | the published adapter, and the model download |
| AWS EC2 | checked spot price and quotas only. No instance was launched (the account has 0 GPU quota) |
| Local machine (Arch Linux, RTX 5060 8 GB) | CPU only: the harness, data generation, tests, statistics. No training |

No other platform ran any part of the model work. Coding agents were used to help write
and review the code, as the rules allow; their roles are recorded in the session logs.

## Code

<https://github.com/LangerSword/halo-muse-gate> (Apache-2.0; changes to Halo would be
under the Halo License).
