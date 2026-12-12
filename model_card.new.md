# muse-glimmer-recovery-adapter

A LoRA adapter for **Muse Glimmer 30B** (`meta-models/Muse-Glimmer-30B`) that teaches
recovery from tool failures in agentic tool use: read the error, change the action, finish.

Trained with [Halo](https://github.com/whitecircle/halo) (`halo launch sft`) on the text
tower only. The vision tower is untouched.

## Version

| version | method | QuixBugs, 28 programs (base 0/28) |
|---|---|---|
| v1 | SFT, 60 steps on 328 verified rows | 10/28 |
| **this upload** | expert iteration: v1's own grader-accepted rollouts (34 rows) added to the 328, retrained 100 steps | <!-- QUIXBUGS --> |

Expert iteration is the simplest way to use the grader as a reward: the model acts, the
deterministic grader accepts or rejects the end state, and only accepted trajectories go
back into training. The job uploads only when the new adapter is at least as good as v1.

## In-house result (v1, same harness)

On a held-out repository with a fault forced in every episode, 14 tasks x 3 seeds:
base **0/42**, adapter **32/42 (76%)**, paired McNemar **p < 0.001**; one vote per task
11/14 vs 0/14, **p = 0.001**. Replicated on a second held-out repository at 62.5%.

## Use

```python
from peft import PeftModel
from transformers import AutoModelForImageTextToText

base = AutoModelForImageTextToText.from_pretrained("meta-models/Muse-Glimmer-30B")
model = PeftModel.from_pretrained(base, "LangerSword/muse-glimmer-recovery-adapter")
```

The training protocol expects one JSON action per turn, e.g.
`{"tool": "write_file", "args": {"path": "x.py", "content": "..."}}` or
`{"finish": true}`, with tool observations fed back as user turns.

## Honest limits

The tasks are small in-house repositories, and the grader is a deterministic end-state
check. On tasks cut from one real repository the adapter showed no gain (0/2 vs 0/2). The
QuixBugs numbers are 28 programs and one seed: a signal, not a leaderboard claim.

## Code, data and report

<https://github.com/LangerSword/halo-muse-gate> (Apache-2.0).

The base model's license governs the weights; this adapter adds no terms of its own.
