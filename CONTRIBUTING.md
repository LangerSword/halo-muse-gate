# Contributing

Thanks for looking. This repository is small, so the rules are short.

## Set up

You need Python 3.11 or later. The harness has no dependencies.

```bash
git clone https://github.com/LangerSword/halo-muse-gate
cd halo-muse-gate
python3 -m unittest discover -s tests -q
```

The tests need no GPU, no network and no API key. If a test needs a GPU, it is a bug.

## Before you open a pull request

1. Run the tests: `python3 -m unittest discover -s tests -q`.
2. Run the demo: `python3 demo.py`. The separation assertion must hold.
3. If you change the dataset generator, run `python3 make_data.py`. Every row must
   replay.

## Rules for this codebase

- **A row must replay.** The generator re-runs each row's tool calls and compares every
  observation. Do not weaken this check.
- **Keep the tests protected.** A task counts as solved only when its test files are
  unchanged. Do not remove that check.
- **Do not add a model judge for a closed-form task.** The grader is deterministic on
  purpose.
- **Measure, then claim.** Put the number and the command that prints it in the pull
  request. "Better" without a number is not a result.
- **Never commit a secret or a checkpoint.** `.gitignore` covers `.env`, keys and
  `checkpoints/`.

## Add a task

Add one tuple to `SPECS` in `agentenv/task_library.py`:

```python
("repo-name", "module",
 "instruction that names the failing test",
 "the buggy code", "the fixed code",
 "the test file, which must fail before and pass after"),
```

Then run the tests. `test_initial_state_is_unsolved_and_gold_solves` checks that the task
starts unsolved and that the fixed code solves it.

## License

You agree that your contribution is licensed under Apache-2.0 (`LICENSE`). Any change to
Halo itself stays under the [Halo License](https://github.com/whitecircle/halo/blob/main/LICENSE).
