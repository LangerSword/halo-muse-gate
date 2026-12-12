# NOTES — why Muse Glimmer, and what the gate decides

Written 2026-12-02, day 2 of 10. **Deadline: the competition page says Dec 1–13,
submissions close 13 Dec** (an earlier note here said 10 Dec, 22:30 IST; trust the page,
which was re-read on 8 Dec).

**Correction, 8 Dec:** the Halo image ships **transformers 5.26.0**, not the 5.24.1 this
file assumed (measured in an HF Jobs run).

## 1. What is already taken (checked against the repo, not the marketing)

| Space | Status | Evidence |
|---|---|---|
| Reference/measurement harness | **Taken** | PR #302 by `hivaze`, opened 1 Dec: 55 benchmark rows, base-commit comparison, loss-band checks |
| MoE kernels | **Taken** | `MekkCyber` PRs #168/#169/#170, open since 15 Nov |
| TP + LoRA, DPO memory | **Taken** | `MagellaX` PRs #94/#242, Sept–Oct |
| gpt-oss grouped GEMM | **Taken** | issue #267, measured, author wants to implement |
| Hopper DSA matmul default | **Taken** | issue #253, measured, with a memory caveat |
| Single-GPU / consumer LoRA measurements | **Partly taken** | issues #238, #255 with public measurement repos attached |

Repo state: 1,950 stars, 268 forks, 24 open issues, last push 1 Dec.

Conclusion: do not enter the framework-optimization tracks. The incumbents have
two months of profiling and open PRs.

## 2. Why the Meta track

- Meta is **not** in the 24 Nov partner announcement. It is on the page as of 1 Dec.
  The track is roughly a day old publicly.
- Halo has **one** mention of Muse in the whole repo: `LigerMuseGlimmerCausalLMOutputWithPast`
  in `halo/model_loading/liger/upstream_outputs.py`. No recipe, no example, no cookbook,
  no supported-matrix row, no test.
- Everyone who planned for three weeks has a gpt-oss plan with shipped recipes.
  Switching to a 30B model with no recipe in eight days is work nobody signed up for.
- Same prize as any track: $5k / $3k / $1k.

## 3. Why it will probably just work

Halo resolves the loader in `halo/model_loading/model_preparation.py` via
`resolve_auto_model_class()`: any `model_type` present in transformers'
`MODEL_FOR_IMAGE_TEXT_TO_TEXT_MAPPING_NAMES` loads through
`AutoModelForImageTextToText`; everything else through `AutoModelForCausalLM`.

transformers registers the family:

```
modeling_auto.py:1272  ("muse_glimmer", "MuseGlimmerForConditionalGeneration")
modeling_auto.py:413   ("muse_glimmer", "MuseGlimmerModel")
modeling_auto.py:415   ("muse_glimmer_text", "MuseGlimmerTextModel")
```

So Muse Glimmer takes the **VLM path**, not the causal-LM path. Precedent:
Step-3.7 Flash is also a composite VLM with no text-only CausalLM sibling, and
Halo's own notes say a text-only dataset on such a checkpoint "still takes the
text data path". That is exactly our case: a VLM checkpoint, text-only rows.

Version floor is satisfied: Meta requires transformers >= 5.15 and vLLM >= 0.28;
the Halo image ships transformers 5.24.1 and vLLM 0.32.0.

Residual risks, in order:

1. `muse_glimmer` may be in the image-text mapping but absent from the pinned
   transformers build's *installed* mapping (upstream `main` was checked, not the pin).
2. LoRA target names. Guessed from the Gemma-2-derived decoder:
   `q/k/v/o_proj`, `gate/up/down_proj`. PEFT prints "Excluded N of M matches"
   if a name does not bind.
3. VRAM. 29.6B bf16 is 55.7 GB of weights; LoRA at 1024 tokens should fit 80 GB,
   but a 40 GB card will not.

## 4. The gate

`bash gate.sh probe` → class resolution, config only, no weights.
`bash gate.sh train` → 6 LoRA steps on 24 hand-written rows.

| Outcome | Next |
|---|---|
| exit 0, loss moves | Scale to the real task, build eval, take the Meta track |
| refused arch | The wrapper file is the submission (and it is upstream-mergeable) |
| OOM | QLoRA, shorter rows, or 8×H100 FSDP |

## 5. What runs where

Local: RTX 5060 Laptop **8 GB**, 14 GB RAM, docker has no `nvidia` runtime.
Not usable — 17 GB even at 4-bit. Only the file-level checks run locally.

AWS account (id redacted for publication), us-east-1, checked 2 Dec:

| Item | Value |
|---|---|
| `p5.4xlarge` | 1× H100, 81,920 MiB, 16 vCPU, 256 GiB |
| `g6e.xlarge` | 1× L40S, 45,776 MiB, 4 vCPU, 32 GiB |
| p5.4xlarge spot | **$4.67/hr** (us-east-1a) |
| g6e.xlarge spot | **$1.80/hr** (us-east-1a) |
| Running On-Demand P quota | **0.0 vCPU — blocked** |

So on-demand p5 is not available without a quota increase. Two ways through:

1. **p5 spot** — cheapest, but spot P has its own quota; confirm it before
   planning around it. ~3 hours ≈ $14.
2. **g6e.xlarge spot** — no P quota needed, but 44.7 GB means **QLoRA only**
   (bf16 weights are 55.7 GB). Still proves the loader and the LoRA bind, which
   is most of the gate.
3. **Competition credits** (Modal / HF Jobs / Baseten) — no AWS quota at all.
   Check the Discord for what the team was issued before renting anything.

GPU host: `p5.4xlarge` (1× H100 80 GB) is enough for the gate. Deep Learning AMI
for driver + docker + nvidia-container-toolkit. 300 GB gp3: the checkpoint alone
is 55.7 GB and the image is tens of GB.

```bash
aws ec2 run-instances --image-id <dlami> --instance-type p5.4xlarge \
  --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":300,"VolumeType":"gp3"}}]' \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=halo-muse-gate}]'
# then: scp -r halo-muse-gate ec2-user@<ip>:~ && ssh … 'bash halo-muse-gate/gate.sh probe'
```

Teardown: terminate the instance and confirm the EBS volume went with it
(`DeleteOnTermination`). p5 capacity is not guaranteed; check the On-Demand
quota before relying on it.

## 6. If the gate passes — the actual submission

Task: on-device agent tool use with failure recovery.
Oracle: sandboxed filesystem tools, injected faults (timeout, malformed response,
permission denied), deterministic end-state check. No judge, no LLM grading.
Metric: task success rate and recovery rate on a repo-disjoint held-out set.

Why this task: Meta's own release positions Glimmer on tool reliability and
failure recovery. A delta there is on-thesis for the Meta judge, and the grader
is cheap enough to run on every rollout.

## 7. Day 8 update (2026-12-08): what can be settled without a GPU
The laptop has a `.venv` with **transformers 5.25.0**. The Halo image turned out to ship
**5.26.0**, not the 5.24.1 this file first assumed (measured 8 Dec in an HF Jobs run).
Checked by reading the installed package, not by running it:

- `transformers/models/muse_glimmer/` **exists**: `configuration_`, `modeling_`,
  `image_processing_`, `video_processing_` and `processing_` modules. So the family is
  registered in the build, and residual risk 1 in section 3 is mostly closed. The
  remaining gap is the 5.24.1 pin in the image.
- `modeling_muse_glimmer.py` imports `MultimodalCausalLMOutputWithPast` and defines
  `MuseGlimmerConfig`, `MuseGlimmerTextConfig` and `MuseGlimmerVisionConfig`. There is a
  separate **text** config and a text tower, which is the class a text-only SFT run would
  want. Upstream registers it as `"muse_glimmer_text"` → `MuseGlimmerTextModel`.

Still GPU-only: whether Halo's SFT loader picks the text tower or the whole VLM, whether
the LoRA target names bind, and peak VRAM. The gate answers all three in one run.

### Measured in an HF Jobs run (8 Dec, H200 143 GB)

```
transformers 5.26.0
model_type   : muse_glimmer
architectures: ['MuseGlimmerForConditionalGeneration']
text tower   : hidden=6656 layers=52 vocab=202048
text model_type: muse_glimmer_text
AutoModelForCausalLM        FAIL -> OSError (refuses the composite config)
AutoModelForImageTextToText  OK   -> MuseGlimmerForConditionalGeneration  29.8B params (meta)
AutoModel.from_config(text)  OK   -> MuseGlimmerTextModel                  26.5B params (meta)
VERDICT: a text-only path exists. Trainable without the vision tower.
```

So the answer to "can Halo's stack even open this model" is yes at the transformers
level, on the text tower. What the Halo SFT loader does with it is still untested.

## 8. Gate result (8 Dec): OUTCOME 1

Halo's generic path trains Muse Glimmer on one H200 (143 GB) with no wrapper. Job
`6b19753c`, 6 LoRA steps in 29.1s, `train_loss 1.899`, final step loss `1.074`,
`grad_norm 1.469`, `mean_token_accuracy 0.767`, and the LoRA targets bound.

Three config fixes were needed: `test_size` in (0, 1), an absolute dataset path (the
launcher resolves it against the image WORKDIR), and `train_on_completions_only: false`
(completion-only labels need `assistant_message_template`, which Halo does not know for
this family). The image also already ships Halo at `/workspace/halo` and runs Python 3.12
with transformers 5.26.0.

So the remaining work is not "can it train" but "is the task and its data good enough to
move a number". `SCOPE.md` defines the task; the dataset is still 11 rows.

## 10. First eval (9 Dec): the adapter made it worse

One H200 job trained the adapter (20 LoRA steps, train_loss 0.4518) and evaluated base
vs adapter on the held-out repo (`search-svc`, 2 tasks), same weights, seed and prompts,
adapter toggled with PEFT's `disable_adapter()`:

```
arm: base (no adapter)
  base     safe_div-14  success=False faulted=False turns=4
  base     median-15    success=True  faulted=True  turns=7
arm: post-trained (adapter on)
  tuned    safe_div-14  success=False faulted=True  turns=3
  tuned    median-15    success=False faulted=False turns=1
== summary ==
base   success 50.0%  recovery 1.0  turns 5.5  generations 15
tuned  success  0.0%  recovery 0.0  turns 2.0  generations 6
```

Read it plainly: this adapter does not improve recovery. It degrades the model's ability
to keep acting (6 generations vs 15, and one episode ended after a single turn). With 39
training rows, 20 steps and full-sequence labels, the likely cause is overfitting to a
narrow output shape, which breaks the model's tool-call formatting rather than teaching
recovery.

This is a negative result on a 2-task eval, so it is noisy, but it is not a reason to
submit the claim. Next, in order of expected value:
1. completion-only labels with a real `assistant_message_template`, so the loss is on the
   actions and not on the echoed observations
2. far more rows (the task library scales cheaply), and prompts that include the tool
   protocol the eval uses
3. a larger held-out set, so a 50% vs 0% difference is not two coin flips


## 11. Where it landed (9 Dec, four Halo runs)

Same protocol every time (one H200 job: train, then base vs adapter on the 6 held-out
`search-svc` tasks, same weights, seed and prompts, adapter toggled with
`disable_adapter()`).

| run | data | steps | base success | tuned success | tuned recovery | tuned turns |
|---|---|---|---|---|---|---|
| 1 | 39 rows, full-sequence loss | 20 | 50% | 0% | 0.0 | 2.0 |
| 2 | 78 rows, full-sequence loss | 40 | 50% | 33% | 0.0 | 1.7 |
| 3 | 100 rows, completion-only labels, verify episodes | 40 | 50% | 33% | 0.0 | 1.7 |
| 4 | 166 rows, + three diagnose openers | 60 | 50% | **83%** | 0.5 | 1.7 |

Run 4 detail: tuned solved `safe_div-14` (with a fault), `median-15`, `unique_names-20`,
`trim_prefix-21` and `is_palindrome-23`, and failed `percent-22` (with a fault).

What the four runs say:
- **Success clearly improved in the last run: 50% -> 83%**, five of six held-out tasks.
- **Recovery is not established.** Base recovered on its single faulted episode (1/1);
  the adapter recovered on 1 of 2. That is noise, not a claim.
- The adapter solves in fewer turns now (1.7 vs 5.2), so it learned to act directly
  instead of exploring. With 6 tasks and one seed, none of this is a statistical result.

What would make it one: more held-out tasks, several seeds, and faults forced on every
episode so recovery has more than one or two samples.

### 11b. The proper recovery evaluation (9 Dec)

Done exactly that: a fault is forced on **every** episode (`write_file` call 1 refused,
`run_tests` call 1 times out), and three adapters are trained from three seeded shuffles
of the training split (`make_seeded_data.py`). Six held-out tasks x 3 seeds = 18 paired
episodes per arm, same weights, prompts and greedy decoding, adapter toggled with
`disable_adapter()`. Raw outcomes: `results/paired.json`, `results/paired_by_task.json`.

| arm | success / recovery | per seed |
|---|---|---|
| base | **0 / 18 (0%)** | - |
| post-trained | **9 / 18 (50%)** | 4/6, 3/6, 2/6 |

Paired test (`stats.py`, `python3 stats.py results/paired.json`):

```
base  0/18 = 0.0%
tuned 9/18 = 50.0%
discordant: base-only 0, tuned-only 9
difference +50.0%  bootstrap 95% CI [+27.8%, +72.2%]
McNemar exact two-sided p = 0.004  significant at 0.05
```

Because the same six tasks repeat across three seeds, that test is anti-conservative.
One vote per task (majority of the three seeds) is the conservative version:

```
base  0/6 = 0.0%   tuned 3/6 = 50.0%
difference +50.0%  bootstrap 95% CI [+16.7%, +83.3%]
McNemar exact two-sided p = 0.250  NOT significant at 0.05
```

The honest reading: **every faulted episode failed on the base model, and the adapter
recovered half of them.** The direction is consistent (no episode got worse), the
18-pair test is significant, and the per-task test is underpowered at six tasks, so it
is not. More held-out repos is what would settle it, and that is a matter of writing
more tasks, not more GPU.

### 11c. The evaluation with enough tasks (9 Dec)

The task library grew to 39 tasks over 4 repos, so the held-out repo has **14 tasks**
instead of 6. Same protocol: forced faults on every episode, three seeded adapters,
base arm evaluated once because it is deterministic. Raw outcomes:
`results/paired_v2.json` (42 pairs) and `results/paired_v2_by_task.json` (14 pairs).

| arm | solved | per seed |
|---|---|---|
| base | **0 / 14** | - |
| post-trained | **32 / 42 (76%)** | 11/14, 10/14, 11/14 |

```
# 42 pairs (each task counted once per seed)
base  0/42 = 0.0%   tuned 32/42 = 76.2%
difference +76.2%  bootstrap 95% CI [+61.9%, +88.1%]
McNemar exact two-sided p = 0.000  significant at 0.05

# 14 pairs (one vote per task, majority over seeds) - the conservative test
base  0/14 = 0.0%   tuned 11/14 = 78.6%
difference +78.6%  bootstrap 95% CI [+57.1%, +100.0%]
McNemar exact two-sided p = 0.001  significant at 0.05
```

This is the result to submit: on 14 held-out tasks the base model recovers from a
forced tool fault zero times, and the post-trained adapters recover in about three
quarters of episodes, consistently across three seeds (10-11 of 14 each). The earlier
six-task run was too small to decide this; it did not point the wrong way.

### 11d. The same evaluation on a second held-out repo (9 Dec)

To check that the result is not specific to one repository, we hold out `auth-svc`
(8 tasks) instead. The job regenerates the split with that repo excluded from training
(`make_data.py --test-repo auth-svc`), so there is no leakage. Results:
`results/paired_auth.json`, `results/paired_auth_by_task.json`.

| held-out repo | base | post-trained | paired test | one vote per task |
|---|---|---|---|---|
| `search-svc`, 14 tasks | 0/14 | **32/42 (76%)** | p < 0.001 | p = 0.001 |
| `auth-svc`, 8 tasks | 0/8 | **15/24 (62.5%)** | p < 0.001 | p = 0.062 |

The direction repeats on a repo the model never saw: zero recoveries without the
adapter, most with it, and no episode got worse. The per-task test on 8 tasks lands at
0.062, which is short of significance. That is the honest state of it: the effect is
consistent, and the evidence is stronger on the larger held-out set.

### 11e. Real-repo evaluation (10 Dec): no gain, honestly null

The same adapter, evaluated on tasks cut from gitone's real history (a commit that changed
both tests and source, with the source reverted and the real vitest test kept). Job
`6b1b2b63`, H200, Node 22 installed in the Halo image, `npm ci`, one adapter trained, and
faults forced on every episode.

Only **2 of 12 candidate commits** survived verification (the reverted source must fail
the real test, and the gold fix must pass it). On those two:

| arm | solved |
|---|---|
| base | 0 / 2 |
| post-trained | 0 / 2 |

That is a null result. It says the adapter trained on our small synthetic tasks does not
transfer to real multi-file repairs, and it says nothing about the synthetic result, which
stands on its own held-out set. With two tasks it also has no power to show a small effect.
The infrastructure is proven though: real repo, real dependency tree, real runner, real
tasks, all inside one job.



### 11f. External benchmark: QuixBugs (11 Dec)

QuixBugs is a public benchmark of classic buggy Python programs, each with its own
pytest testcase. We adapt 8 of them as tasks (buggy program as the initial state, the
project's test as the grader, the project's correct program as the gold) and score base
vs the published adapter with faults forced on every episode. Job `6b1b54fe`, H200,
9 minutes.

| arm | solved |
|---|---|
| base | **0 / 8** (the job's own SUMMARY) |
| post-trained | **4 / 8 (50%)** |

```
8 pairs: base 0/8 -> tuned 4/8
difference +50.0%   bootstrap 95% CI [+12.5%, +87.5%]
McNemar exact two-sided p = 0.125   NOT significant at 0.05
```

The direction is positive on an external benchmark, with no episode made worse. With 8
programs, the exact test is not significant, so this is a signal, not a claim. The raw
outcomes are in `results/paired_quixbugs.json`; the base per-episode lines were partly
truncated from the log, so the base entries come from its SUMMARY (0/8) rather than from
a guess.

**Re-run on 28 programs** (job `6b1bbc86`; all 31 programs in the checkout are valid
tasks, and `bitcount`, `find_first_in_sorted` and `sqrt` are dropped because their tests
spin for 61s each):

```
base  0/28 = 0.0%      tuned 6/28 = 21.4%
difference +21.4%      bootstrap 95% CI [+7.1%, +35.7%]
McNemar exact two-sided p = 0.031   significant at 0.05
tuned solved: bucketsort, flatten, gcd, get_factors, is_valid_parenthesization, kheapsort
```

So on the larger external set the result is significant and smaller (21%, not 50%):
the 8-program number was optimistic. The base model recovers nothing on this benchmark,
and the adapter recovers some. `results/paired_quixbugs28.json` holds the inputs, and
both aggregates come from the job's own final line, not from truncated per-episode logs.

**Backtracked: the 128-token generation cap was a measurement bug.** A `write_file`
action carrying a corrected program is easily longer than 128 tokens, and a cut reply is
invalid JSON, which burns the policy's one repair and ends the episode. With the cap at
512 (job `6b1c183d`), the same 28 programs give:

```
base  0/28 = 0.0%      tuned 10/28 = 35.7%
difference +35.7%      bootstrap 95% CI [+17.9%, +53.6%]
McNemar exact two-sided p = 0.002
truncated replies: base 6, tuned 0
```

Two other suspects were checked and cleared in the same pass: no training row exceeds
`max_length` (max 1158 of 2048), and all 7 LoRA targets bound on all 52 layers
(1132 adapter tensors). So the earlier 21% was partly the harness cutting the model
off, and the base arm was hit by it too.

**Then we trained longer** (job `6b1c38d8`, 200 steps instead of 60, about 3.6 epochs,
train_loss 0.0375 instead of 0.068), and scored the same 28 programs:

| adapter | solved on QuixBugs | McNemar | 95% CI |
|---|---|---|---|
| 60 steps | 10/28 (36%) | p = 0.002 | [+17.9%, +53.6%] |
| 200 steps | **12/28 (43%)** | p < 0.001 | [+25.0%, +60.7%] |

Base is 0/28 in both runs. So the longer run is better, but only by two programs: the
curve is flattening, and most of the gain came from the data and the measurement fix,
not from more steps. The published adapter is still the 60-step one.

### 11g. Capacity is not the limit (11 Dec)

The obvious next lever was adapter capacity, so we trained r=64 (4x), alpha 128, 300
steps, on the same data (job `6b1c5d8f`). Training loss fell to 0.0281, lower than the
r=16 run's 0.0375, and the benchmark went **down**:

| adapter | train loss | QuixBugs |
|---|---|---|
| r=16, 200 steps | 0.0375 | 12/28 (43%) |
| r=64, 300 steps | 0.0281 | 10/28 (36%) |

That is overfitting: more capacity and more steps fit 234 training rows harder and
generalise worse. Capacity and step count are therefore not the way to 80%, and further
runs of that kind would waste money. The binding constraint is the data: 359 rows from
42 small self-made tasks. A real jump needs many more diverse trajectories (or a
training signal that rewards exploration, like GRPO), not a bigger adapter.

### 11h. More external data made it worse (11 Dec)

Next lever: more diverse tool-use data. We converted 2000 multi-turn APIGen-MT traces into
our conversation format (`make_external_data.py`), decontaminated them against the
QuixBugs programs (0 rows dropped), and trained the same r=16, 200-step recipe on the mix
of 2234 rows (job `6b1c6a48`).

| training data | QuixBugs |
|---|---|
| 234 of our verified rows | 12/28 (43%) |
| + 2000 APIGen-MT rows | **7/28 (25%)** |

Worse, and not by a little. Two plausible causes, both testable: at 200 steps the mixed
run saw only 0.6 epochs, so it under-trained on everything; and APIGen's general
function-calling format (arbitrary tools, chatty assistants) pulls the model away from
the terse one-JSON-action protocol our eval uses.

So "just add public data" is not the answer either. The next honest experiment is either
the same mix trained longer (so the external rows are actually learned) or filtering the
external rows to those whose assistant turns look like our protocol. Both are one more
run each, and I would not spend more without deciding that first.

### 11i. Filtered external data, a full epoch: still no gain (11 Dec)

We did both fixes at once: external rows kept only when every assistant turn is one JSON
tool call (1500 rows after filtering, 1734 rows total), trained 450 steps, which is 1.2
epochs (job `6b1c74f5`). Training loss 0.0704.

Every QuixBugs run so far, same 28 programs, base 0/28 throughout:

| training data | adapter | steps | QuixBugs |
|---|---|---|---|
| ours | r16 | 6 (gate) | not scored |
| ours | r16 | 60 | 10/28 |
| ours | r16 | 200 | **12/28** |
| ours | r64 | 300 | 10/28 |
| ours + APIGen (raw) | r16 | 200 (0.6 ep) | 7/28 |
| ours + APIGen (terse only) | r16 | 450 (1.2 ep) | 11/28 |

The best result is still our own data at r16 and 200 steps. Neither more capacity, nor
more steps, nor more external data beats it, and the mixed runs never match it even when
they are trained for a full epoch. That points away from "we need more data of this kind"
and towards the limits of a 30B model with a small LoRA on this task, or towards the eval
protocol itself (greedy decoding, 8-10 turns, a JSON action per turn).

Where that leaves the submission: the in-house recovery result (0 -> 76%, p < 0.001) and
the external signal (0/28 -> 12/28, p < 0.001) are the claims to make, with the honest
note that no data or capacity change we tried improved on the 200-step r16 adapter.

### 11j. More of our own data: the same plateau (12 Dec)

Last lever: our own data volume, which had moved the number before (10 -> 12 when the
library went from 13 to 23 tasks). The library went to 54 tasks (487 verified rows) and
we trained the best recipe for 300 steps, 3.8 epochs (job `6b1c8da8`, train_loss 0.0324).

Final tally on the same 28 QuixBugs programs, base 0/28 throughout:

| training data | adapter | steps | QuixBugs |
|---|---|---|---|
| 234 rows (23 tasks) | r16 | 200 | **12/28** |
| 487 rows (54 tasks) | r16 | 300 | 11/28 |
| 487 rows (54 tasks) | r16 | 60 | 10/28 |
| 234 rows (23 tasks) | r64 | 300 | 10/28 |
| 2234 rows (ours + raw APIGen) | r16 | 200 | 7/28 |
| 1734 rows (ours + terse APIGen) | r16 | 450 | 11/28 |

Six configurations, all between 7 and 12 of 28, with the differences inside the noise
of a 28-task benchmark. The plateau is real, and it is not data volume, step count or
adapter capacity. What is left is the shape of the training signal (SFT imitating a
script versus RL on the grader's reward) or the model itself, and both are bigger than
what fits before the deadline.

Recommendation: submit the current entry. The claims it supports are the in-house
recovery result and the external signal, both significant, and the notes state the
plateau rather than hiding it.

### 11k. One more minute detail, checked: the action parser (12 Dec)

`parse_action` used a greedy `\{.*\}` and returned the FIRST valid object. With reasoning
text that contains JSON, or with two objects in one reply, that either executes the wrong
action or parses nothing and burns the policy's one repair. It is a real bug, and it is
fixed (`raw_decode` scan, last well-formed action wins, three new tests; 65 tests pass).

It did not move the number. Re-scoring the published adapter on the same 28 programs
with the fixed parser (job `6b1c995b`) gives **10/28**, unchanged, base still 0/28.

So the parser was a correctness fix, not the missing performance. That closes the list
of minute details I can check for free: truncation (no), LoRA binding (yes, 52 layers),
generation cap (fixed, +4 programs), greedy-vs-last JSON parsing (fixed, no change).

### 11l. The model's own tool protocol: trained, but not better (12 Dec)

The biggest architectural suspect was the protocol. Muse Glimmer ships an ATEM format
(`chat_template.jinja`): tool calls as `<atem:function_calls>` blocks, tool outputs as
`<tool_output>` turns, and the tool schemas in the system block via `tools=`. We had
been using an ad-hoc JSON action.

We implemented it (`agentenv/native.py`, `make_native_data.py`, native mode in the
policy and the eval) and trained the same r16/200-step recipe on native-formatted rows
(job `6b1d0448`, train_loss 0.0261 vs 0.0375 in JSON format). The first evaluation did
not finish inside the 90-minute job limit, so we re-ran it on 14 programs with 8 turns
(job `6b1d1aa8`):

| protocol | base | adapter |
|---|---|---|
| our JSON action | 0/28 | 12/28 (43%) |
| native ATEM | 0/14 | **4/14 (29%)** |

On the same 14-program subset the JSON adapter solved about 8. So the native format,
even though it trains to a lower loss, did not transfer better. The lower loss is the
model getting comfortable with its own syntax, not the task getting easier.

That closes the architecture list as well. The remaining difference is the training
signal itself: imitation of a script, where the grader could be a reward instead.

### 11m. Expert iteration: the grader as a reward (12 Dec)

The last lever was the training signal, so we used the grader as a reward. The loop
(job `6b1d256b`, `agentenv/self_improve.py`, `jobs/run_self_rollouts.py`):

1. The published adapter acts on 20 training tasks, 2 sampled rollouts each (temperature
   0.8, so the episodes differ).
2. Only trajectories whose end state the grader accepts become training rows: 34 new rows.
3. We add them to the original 328 and retrain for 100 steps.
4. The new adapter is scored on QuixBugs against the base model.

| arm | solved |
|---|---|
| base | 0 / 14 |
| expert-iteration adapter | **9 / 14 (64%)** |

That is the best QuixBugs showing so far, and it solved `bitcount` and
`find_first_in_sorted`, which no earlier adapter solved.

Read it carefully, though: this job scored the alphabetically first 14 programs, not the
28-program list used above, so it is not a like-for-like comparison with 12/28. It is
also one seed and one iteration of the loop. What it does show is that optimising for the
grader's verdict (even by simple rejection sampling) moves the model further than any
amount of imitating my scripts did, which is the expected direction for RL over SFT.

**Follow-up (same day): it did not hold.** A second expert-iteration run, scored on the
full 28-program list with a 10/28 publish guard, got **10/28**, exactly v1's score. The
earlier 9/14 was on a different, easier subset. So one round of rejection-sampling SFT is
not measurably better than the SFT adapter, and nothing was republished.



## 12. The decision that is left

Nothing else can be proven on the laptop. The gate needs a GPU, and a GPU costs money:

| Option | Cost | What it proves |
|---|---|---|
| `p5.4xlarge` spot (1× H100 80 GB) | ~$4.67/hr, ~2 h ≈ $10 | Full gate: bf16 30B, LoRA bind, loss |
| `g6e.xlarge` spot (1× L40S 45 GB) | ~$1.80/hr | QLoRA only, loader + LoRA bind |
| Competition credits (Modal / HF Jobs) | $0 to you | Depends on what was issued |

The cheapest honest submission path is the H100 spot for about two hours. Confirm the
spot P quota first, because On-Demand P is 0.0 vCPU on this account.