# halo-muse-gate

We post-train Muse Glimmer 30B in Halo. The model learns one skill: it recovers from a
tool failure.

**Measured result.** We force a fault in every held-out episode. The base model recovers
0 times out of 14 tasks. The post-trained model recovers in 76% of episodes (32 of 42,
three seeds). Both statistical tests agree (p < 0.001 on 42 pairs, p = 0.001 on one vote
per task).

We repeat the test with a second held-out repository (`auth-svc`, 8 tasks). The result
holds: base 0/8, post-trained 15/24 (62.5%), p < 0.001 on pairs, p = 0.062 per task. See
`NOTES.md` section 11d.

The full write-up is in [`REPORT.md`](REPORT.md).

## The whiteboard

What happens to the model:

```
 Muse Glimmer 30B (composite: a text tower and a vision tower)

   +----------------------------+      +--------------------+
   |   text tower   26.5B       |      |   vision tower     |
   |                            |      |   ViT-G/14         |
   +-----------+----------------+      +----------+---------+
               |                                  |
        +------v------+                           |
        |    LoRA     |  r=16, alpha=32           |   frozen:
        |   adapter   |  q k v o gate up down     |   not trained
        +------+------+                           |
               |                                  |
               v                                  v
         <==========  forward pass  ==============>
                             |
                             v
                    one JSON action
                             |
   +-------------------------v------------------------------+
   |  sandboxed workspace:  list_dir  read_file             |
   |                        write_file  search  run_tests   |
   +-------------------------+------------------------------+
                             |
                observation, or a FAULT
                             |
             +---------------v-----------------+
             |  read the error, change the     |
             |  action, send it again          |------> next action
             +---------------------------------+
```

How we measure it:

```
 39 tasks in 4 repos
        |
        +---> 3 repos: training data (196 verified rows)
        |
        +---> 1 repo: held out (14 tasks), never seen in training
                        |
   train 3 adapters     |   score base and adapter on the same 14 tasks,
   (3 shuffles of the   |   with a fault forced in every episode
    same rows)          |
                        v
             base      0 / 14
             adapter   32 / 42      (11, 10 and 11 of 14 per seed)
```

## What we post-train

| Item | Value |
|---|---|
| Checkpoint | `meta-models/Muse-Glimmer-30B`, 29.8B in total |
| What we train | the text tower, 26.5B, with LoRA |
| Method | SFT on agent trajectories (Halo `launch sft`) |
| LoRA | r=16, alpha=32, on `q k v o` and `gate up down` |
| Data | 302 rows from 39 tasks. We verify every row by replay |
| What changes | the behaviour after a tool error |
| What does not change | the tool set, the vision tower, the chat template |

We do not train the vision tower. We do not add new tools. The task under test is narrow:
the model must read an error, change its action, and finish the job.

## How we measure

- **Environment.** A sandboxed workspace with five tools: `list_dir`, `read_file`,
  `write_file`, `search`, `run_tests`. There is no shell, so every action is inspectable.
- **Faults.** The schedule is deterministic and keyed by tool and call number. The kinds
  are `timeout`, `malformed_json`, `permission_denied` and `rate_limit`.
- **Grader.** The task's own tests must pass, and the protected test files must not
  change. No model judges a closed-form answer, so the result is the same on every run.
- **Split.** We split by repository, never by task. The held-out repository never appears
  in training.
- **Statistics.** `stats.py` runs a paired McNemar exact test and a bootstrap interval.

## Reproduce

```bash
python3 -m unittest discover -s tests -q     # 41 tests, stdlib only
python3 demo.py                             # oracle vs recoverer vs repeater
python3 make_data.py                        # regenerate and verify the dataset
python3 make_seeded_data.py                 # three seeded shuffles
```

The GPU work runs as HF Jobs. See `jobs/eval_in_job.sh` for the run and `scripts/` for the
submitters. Each job trains the adapters and then scores both arms.

## Layout

| Path | Contents |
|---|---|
| `agentenv/` | workspace, tools, faults, tasks, policies, runner, dataset |
| `jobs/` | the in-container run scripts (`eval_in_job.sh`, `run_eval.py`) |
| `configs/` | the Halo SFT config |
| `data/` | smoke rows and the generated dataset |
| `results/` | paired outcomes and the statistics inputs |
| `scripts/` | submit and monitor helpers |
| `tests/` | the harness's own tests |
| `SCOPE.md` | what the project is and what the metrics mean |
| `REPORT.md` | the submission report: method, results, limits |
| `NOTES.md` | the research trail: the gate, four runs, what failed and why |

## The loader gate

Before any training, we asked one question on a rented H200: does Halo's generic path
accept this architecture at all? It does. `AutoModelForCausalLM` refuses the composite
config, `AutoModelForImageTextToText` builds it, and the text tower builds on its own as
`MuseGlimmerTextModel`. The details are in `NOTES.md`.

## Demo film

`film/gen_film.py` builds a ten-beat film of the problem and the fix (terminal evidence,
the docs quote, the tool that refuses, the recovery loop, both scoreboards, the external
benchmark, the honest limit, the CTA). It renders with `film/render.mjs` and is checked by
`film/verify.py` (per-beat OCR plus a luminance floor) and the skill's motion check. The
rendered cut is not committed; it lives outside the repo.

## Limits

- The tasks are small repositories. The multi-bug tasks (`textkit-multi-1` and friends)
  need 10-12 turns and a real repair loop, but they are not long-horizon planning over a
  large codebase.
- We hold out one repository at a time. `scripts/` has a run that holds out a second one.
- We test one model family and one checkpoint.
- The adapter is not on the Hub yet.

## License

Our code is Apache-2.0. See `LICENSE`. Changes to Halo are under the Halo License.
See `CONTRIBUTING.md`.
