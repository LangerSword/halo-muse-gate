# Scope

What this repo is, what we post-train, and how we know it worked. Written 2026-12-08.
The competition runs Dec 1-13, so submissions close 13 December.

## The one-sentence version

We post-train Muse Glimmer 30B on agentic tool use, and we measure how often it
**recovers from a tool failure** instead of giving up or repeating the failing call.
The score comes from a deterministic end-state check, not from an LLM judge.

## What we are post-training, exactly

| Item | Choice |
|---|---|
| Base checkpoint | `meta-models/Muse-Glimmer-30B`, 29.6B, composite VLM (text decoder + ViT-G/14) |
| What we train | the **text tower** for SFT. No vision training, no new tools |
| Method | LoRA (r=16, alpha=32) SFT over multi-turn agent trajectories |
| Optional second stage | a short GRPO pass on the same environment, reward = end-state check plus a recovery bonus, only if the gate passes and time allows |
| What changes | behaviour **after** a tool error: read the error, change the action, finish the task |
| What does not change | the tool set, the chat template, the vision tower, the tokenizer |
| Artefact | a LoRA adapter on the Hub, an eval harness, and a report with numbers |

This is not a chat-quality tune. The only thing under test is what the model does
when the world misbehaves.

## The task

An episode is one instruction plus a sandboxed workspace. The agent acts with a fixed,
small tool set, and some tool calls fail on purpose.

- **Environment**: a small file tree with a broken test, and a fixed tool set
  (`list_dir`, `read_file`, `write_file`, `search`, `run_tests`). There is no shell, so
  every action is inspectable and replayable.
- **Instruction**: one sentence, e.g. "make the failing test pass without changing the test file".
- **Hidden end state**: the grader checks file contents and the test exit code. It never
  reads the transcript.
- **Injected faults**, deterministic at fixed steps of each episode:
  `timeout`, `malformed JSON response`, `permission denied`, `429 rate limit`.
- **Success** means the end state matches, whatever route the model took to get there.
- **Recovery** means success on an episode where a fault fired.

## Metrics

| Metric | Definition | Why |
|---|---|---|
| `success_rate` | end state correct / all episodes | the headline number |
| `recovery_rate` | end state correct / episodes where a fault fired | the actual claim |
| `repeat_rate` | identical failing call issued again after an error | the failure mode we are training away |
| `turns_to_success` | tool calls used | cost, and it catches flailing |

Report every number with the split it came from. A recovery rate with no baseline is
not a result, so the report always carries base-model and post-trained numbers on the
same held-out set.

## Data

- **Tasks**: repo-disjoint. Split by repository, never by task, so the model cannot
  memorise a repo's conventions between train and test.
- **Trajectories**: rollouts from the base model, kept only when the episode ends in the
  correct state, plus scripted recoveries for the faults the base model never survives.
- **Splits**: train / val / test, disjoint by repo. The test split is touched once.

## Deliverables

1. The training recipe (`configs/`), reproducible with one script.
2. The eval harness, offline and CPU-runnable, with the fault injector.
3. The LoRA adapter, published on the Hub.
4. A short report: base vs post-trained, success and recovery, per fault type.
5. Upstreamable Halo changes, if the loader needed any (see `NOTES.md`).

## Status

| Piece | State |
|---|---|
| Track and space analysis | done, `NOTES.md` |
| Loader probe (`probe.py`, `gate.sh`) | written, **not yet run on a GPU** |
| LoRA smoke config | written, not run |
| Task definition (this file) | done |
| Environment, fault injector, grader | **done and tested** (`agentenv/`, 19 tests pass) |
| Episode runner and metrics | **done** (`demo.py` shows the measured separation) |
| Data generation | **done** (`make_data.py`): 166 rows from 23 tasks over 4 repos, repo-disjoint split, every row replay-checked |
| SFT run | **done on Halo** (four H200 runs, see NOTES section 11) |
| Eval harness on a real model | **usable now**: `agentenv/model_policy.py` (model-backed policy, tested on CPU with a fake client) and `eval_model.py` (base vs post-trained on the held-out repo). Needs a served endpoint to produce real numbers |
| Measured result | **Recovery eval with faults forced on every episode, 3 seeds, 18 paired episodes: base 0/18, post-trained 9/18 (50%)**, McNemar p = 0.004. Conservative per-task test (6 tasks): 3/6 vs 0/6, p = 0.25, underpowered. See NOTES 11b and `results/` |

The model trains in Halo and recovers from forced tool faults at 50%, against 0% for the
base model. The 18-pair test is significant, but the per-task test is underpowered at six
held-out tasks, so the recovery claim is supported, not settled.

## Non-goals

- No benchmark-chasing on public leaderboards. The claim is about recovery, measured on
  our own held-out set.
- No full fine-tune. 30B does not fit our hardware.
- No vision tasks, even though the base model can see images.
- No LLM-as-judge. If the grader needs a model to decide, it is not a grader.

## Risks

1. **The loader refuses the composite config.** Then the wrapper file is the submission
   and the training story becomes a design doc. This is the gate's whole purpose.
2. **No GPU time.** The gate needs a rented H100 for about two hours. See `NOTES.md`
   section 8 for the options and the cost.
3. **The base model is already good at the task.** Then recovery numbers move little,
   and the report says so. We baseline before we claim.
