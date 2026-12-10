# Teaching Muse Glimmer to Recover From Tool Failures

**White Circle Halo Post-Training Competition**
Meta track: Best Muse post-training
Lakshaya Sharma
9 December 2026

## Summary

We post-train Muse Glimmer 30B in Halo on agentic tool use. The model learns one
skill: when a tool call fails, it reads the error, changes the action, and finishes
the task.

We measure the result with forced tool faults and a deterministic grader. On 14
held-out tasks, the base model recovers 0 times. The post-trained model recovers in
76% of episodes (32 of 42, three seeds). A second held-out repository repeats the
finding at 62.5%.

## 1. The problem

An agent is only as good as its behaviour after an error. A model can stop, repeat the
same failing call, or invent a success. None of that is doing the job. Most agent
benchmarks hide this. They score the final text, not the end state.

So we build a small environment where faults are guaranteed. Then we train the model
to work through them.

## 2. What we post-train

| Item | Value |
|---|---|
| Checkpoint | `meta-models/Muse-Glimmer-30B` |
| Size | 29.8B in total. The text tower is 26.5B |
| Architecture | Composite VLM: text tower plus a ViT-G/14 vision tower |
| Text tower | hidden 6656, 52 layers, vocab 202048 |
| Method | SFT with Halo (`halo launch sft`) |
| Adapter | LoRA, r=16, alpha=32, on `q k v o` and `gate up down` |
| Trained parameters | The adapter only. The base weights stay frozen |
| Trained tower | The text tower. The vision tower is not trained |

The task is text only. We do not train the vision tower and we do not change the tool
set or the chat template.

## 3. The environment

A sandboxed workspace with a fixed tool set. There is no shell.

| Tool | Purpose |
|---|---|
| `list_dir(path)` | List a directory |
| `read_file(path)` | Read a file |
| `write_file(path, content)` | Write a file |
| `search(pattern)` | Find a string in the files |
| `run_tests()` | Run the task's tests |

Each task is a tiny repository with one bug and one failing test. The grader protects
the test file. A task is solved only when its tests pass **and** the test file is
unchanged. Editing the test never counts.

We inject faults on purpose. The schedule is deterministic. It is keyed by tool name
and call number, so an episode replays exactly.

| Fault | What the model sees |
|---|---|
| `timeout` | The call did not return |
| `permission_denied` | The write was refused |
| `malformed_json` | A truncated observation |
| `rate_limit` | A 429 error |

## 4. The data

We generate episodes with scripted policies, not with a teacher model.

- **Oracle**: writes the fix at once.
- **Inspect variants**: after an error, list, read or search before retrying.
- **Check-first**: run the tests before the fix.
- **Verify**: run the tests after the fix and stop only on success.
- **Diagnose**: read the test, try a no-op fix, watch it fail, read the code, fix it,
  and verify.

We check every row before we write it. We replay its tool calls in a fresh environment
and compare each observation byte for byte. A row that does not replay fails the build.
This check found real bugs. One was a nondeterministic test output. Another was a
policy that retried a failing test forever.

| Split | Rows |
|---|---|
| Training (3 repos) | 196 |
| Held out (1 repo) | 106 |
| Total | 302, from 39 tasks in 4 repos |

The split is by repository, never by task. The held-out repository never appears in
training.
## 5. The training recipe

```bash
halo launch sft gate/configs/muse-glimmer-sft-recovery.yaml
```

| Setting | Value |
|---|---|
| Steps | 60 |
| Learning rate | 5e-5, constant |
| Batch size | 1, with 4 gradient-accumulation steps |
| Max length | 2048 tokens, no packing |
| Precision | bf16, gradient checkpointing |
| Labels | Completion only, on the assistant turns |
| Assistant marker | `<|start|>assistant` |

The marker matters. Halo needs it to build completion-only labels. We read the marker
from the model's chat template instead of guessing it.

Train loss on the final run: **0.068**. It is not comparable to earlier runs, because
those used full-sequence labels.

## 6. The evaluation

We test on the held-out repository only, and we force a fault in every episode. The
first write is refused and the first test run times out.

Both arms use the same weights, prompts and greedy decoding. We load the base model
once, and then we toggle the adapter with PEFT `disable_adapter()`. The adapter is the
only difference.

We train three adapters from three seeded shuffles of the same rows. The base arm is
deterministic. It runs once.

We report paired outcomes, not two percentages side by side:

- **McNemar's exact test** on the discordant pairs.
- **A bootstrap 95% interval** for the difference.

## 7. Results

All episodes carry a fault, so success and recovery are the same number here.

### Held-out repo: `search-svc`, 14 tasks

| Arm | Solved |
|---|---|
| Base | **0 / 14** |
| Post-trained | **32 / 42 (76%)**, per seed 11, 10 and 11 of 14 |

```
42 pairs:  base 0.0% -> tuned 76.2%   CI [+61.9%, +88.1%]   McNemar p < 0.001
14 pairs:  base 0.0% -> tuned 78.6%   CI [+57.1%, +100%]    McNemar p = 0.001
```

The second line is the conservative test, with one vote per task. It is also
significant.

### Second held-out repo: `auth-svc`, 8 tasks

For this run we regenerate the split with `auth-svc` excluded from training. There is
no leakage.

| Arm | Solved |
|---|---|
| Base | **0 / 8** |
| Post-trained | **15 / 24 (62.5%)**, per seed 5, 5 and 5 of 8 |

```
24 pairs:  base 0.0% -> tuned 62.5%   CI [+41.7%, +83.3%]   McNemar p < 0.001
 8 pairs:  base 0.0% -> tuned 62.5%   CI [+25.0%, +87.5%]    McNemar p = 0.062
```

The direction repeats on a repository the model never saw. The per-task test on 8
tasks is not significant. We do not claim that it is.

## 8. What did not work

We record this because it is the useful part for anyone who repeats the work.

1. **The loader gate came first.** We asked whether Halo can open the model at all.
   `AutoModelForCausalLM` refuses the composite config. `AutoModelForImageTextToText`
   builds it. The text tower builds alone as `MuseGlimmerTextModel`.
2. **Four runs had no gain.** The adapter broke the tool-call format. It ended
   episodes after about one turn. The rows always showed a correct patch on the first
   try, so the model never learned to keep going. Diagnose rows, which fail first,
   fixed this.
3. **Halo rejected three config settings**: `test_size: 0.0`, a relative dataset path,
   and completion-only labels without the assistant marker.
4. **An adapter was lost.** The container is ephemeral and `save_strategy` was `no`.
   We now train and evaluate in the same job.
5. **The job log truncates.** It hid most of the base arm. We print one summary line
   at the end, which survives.

## 9. Limits

- The tasks are small. They test repair and recovery, not long-horizon planning over a
  large codebase. The multi-bug tasks need 10-12 turns, but they are still tiny repos.
- We hold out one repository at a time.
- We test one model family and one checkpoint.
- The greedy decoder is deterministic. Seed variation comes from the data order.
- We have not published the adapter on the Hub yet.

*Since these runs we added three multi-bug tasks and a planner, so the dataset is now
359 rows over 42 tasks. The numbers above were measured on the 302-row, 39-task dataset.*

A real-repository check was also run and was **null**: on tasks cut from a real project's
history (a commit's test kept, its source reverted), the base model and the adapter each
solved 0 of 2. Only 2 of 12 candidate commits qualified, so it has little power, but we
report it rather than leave it out.

## 10. Reproduce

```bash
python3 -m unittest discover -s tests -q     # 41 tests, stdlib only
python3 demo.py                             # oracle vs recoverer vs repeater
python3 make_data.py                        # regenerate and verify the dataset
python3 make_seeded_data.py                 # three seeded shuffles
```

The GPU run is `jobs/eval_in_job.sh`, launched by `scripts/`. Results and their inputs
are in `results/`. The research trail is in `NOTES.md`.

## 11. License

Our code is Apache-2.0 (`LICENSE`). Changes to Halo, if any, are under the Halo
License. The base model stays under its own license.
