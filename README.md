# halo-muse-gate

**Scope and plan: [`SCOPE.md`](SCOPE.md).** It defines the task, what we post-train, the
metrics and the status of every piece.

We post-train Muse Glimmer 30B (LoRA, text tower) to recover from tool failures during
agentic tool use, and we grade it with a deterministic end-state check. The environment,
the fault injector and the grader in `agentenv/` are CPU-only and already tested.

```bash
python3 -m unittest discover -s tests -q   # 19 tests, no dependencies
python3 demo.py                            # measured table: oracle vs recoverer vs repeater
```

`demo.py` output (real run): the oracle and the recoverer both reach `success_rate 1.0`,
while the repeater gets `0.0` with 7 repeated failing calls per episode. That separation
is the thing the harness exists to measure.

## The GPU gate: can Halo load this model at all?

Six-step LoRA on `meta-models/Muse-Glimmer-30B` inside `halo:hopper`.
Purpose is not training. It answers one question in about 90 minutes of GPU:
**does Halo's generic path accept this architecture?**

Three outcomes, and each one is a submission:

| Outcome | Meaning | What ships |
|---|---|---|
| Trains, loss moves | Generic path works | Measured post-training result (the plan) |
| Refuses the arch | Halo has no `muse_glimmer` family | The wrapper file — first Muse support in Halo |
| OOM at 30B bf16 | 80 GB not enough | QLoRA, or 2×H100 with FSDP |

**Measured on 8 Dec (HF Jobs, 1× H200 143 GB): outcome 1.** Halo's generic path accepts
Muse Glimmer with no wrapper. Six LoRA steps ran in 29.1s:

```
{'loss': '1.074', 'grad_norm': '1.469', 'mean_token_accuracy': '0.767', ...}
100%|██████████| 6/6 [00:29<00:00,  4.46s/it]
{'train_runtime': '29.09', 'train_loss': '1.899', ...}
SFT training completed successfully!
```

Three config changes were needed to get there: `test_size` must be a proportion in
(0, 1), the dataset path must be absolute (the launcher resolves it against the image
WORKDIR), and `train_on_completions_only: false` (Halo requires
`assistant_message_template` for completion-only labels, and it has no family row for
Muse Glimmer). The LoRA target names bound without complaint.

## Run it

```bash
# on the GPU host (H100/H200 or B300; not the laptop)
bash gate.sh probe     # ~5 min: does transformers map the arch at all
bash gate.sh train     # ~90 min: 6 LoRA steps
```

`gate.sh train` stops at the first failure and prints which of the three
outcomes you hit. Full log: `$HALO_DIR/checkpoints/muse-glimmer-lora-smoke/log/run.log`

## Why it has to be a rented box

The local card is an RTX 5060 Laptop, 8 GB, and the host has 14 GB RAM.
Muse Glimmer is 29.6B dense — 55.7 GB in bf16, ~17 GB even at 4-bit. It does
not fit, at any precision, on 8 GB. The checkpoint download alone is 55.7 GB.

Also: `docker info` on the laptop lists only `runc` and `io.containerd.runc.v2`,
no `nvidia` runtime, so `--gpus all` fails before any of this matters.

## What "accepts" means here

Halo's generic path is `AutoModelForCausalLM` over a HF checkpoint. Muse Glimmer
ships as `MuseGlimmerForConditionalGeneration` — a composite VLM, text decoder
plus a ViT-G/14 perception encoder. Every other composite family in Halo is
loaded whole and listed by name. Muse is not in the supported matrix, has no
recipe, and appears in the repo exactly once (a Liger output class name).

So the probe checks, in order:

1. `AutoConfig` resolves `model_type: muse_glimmer`
2. `AutoModelForCausalLM` vs `AutoModelForImageTextToText` — which one builds
3. Halo's SFT loader opens the same class without `trust_remote_code`

## Run the gate on HF Jobs

`hf jobs` has real GPUs (`hf jobs hardware`): H200 at $5.00/hr, A100-large at $2.50/hr,
L40S at $1.80/hr. That avoids the AWS P-quota problem entirely and spends competition
credits instead of cash. `jobs/gate_in_job.sh` is the same gate without docker, because
inside a job the container is the box.

```bash
hf auth login          # once, on the laptop (paste the token at the prompt)
# probe: minutes, no weights downloaded
hf jobs run --flavor h200 --secrets HF_TOKEN public.ecr.aws/whitecircle/halo:hopper \
  bash -lc 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
            bash /work/jobs/gate_in_job.sh probe'
# train: ~90 min plus the 55.7 GB download
hf jobs run --flavor h200 --secrets HF_TOKEN public.ecr.aws/whitecircle/halo:hopper \
  bash -lc 'git clone --depth 1 https://github.com/LangerSword/halo-muse-gate /work &&
            bash /work/jobs/gate_in_job.sh train'
hf jobs list && hf jobs logs <job-id>
```

`--secrets HF_TOKEN` reads the token from your environment, so export it first
(`export HF_TOKEN=...` in your own shell) if `hf auth login` stored it somewhere else.
Nothing here has been run yet: the token is not configured on this machine, so this
section is the plan, not a result.

## Costs

One `p5.4xlarge` (1× H100 80 GB) for a couple of hours is the whole bill for the
gate. The train run needs the 55.7 GB checkpoint on a volume with room; keep
`HF_HOME` off the root disk.

## Files

- `agentenv/` - sandboxed workspace, tool set, deterministic fault injector, tasks, grader, episode runner
- `tests/test_agentenv.py` - the harness's own tests
- `demo.py` - runs every task against three policies and prints the measured table
- `gate.sh` - clone, image, env, probe, train, verdict
- `probe.sh` is not a thing: the probe is `probe.py`, run inside the image, no weights downloaded
- `configs/muse-glimmer-lora-smoke.yaml` - 6-step LoRA, SDPA, no packing
- `data/smoke.jsonl` - 24 short instruction rows, `prompt` column

## License

Our code is Apache-2.0 (`LICENSE`). Modifications to Halo, if any, are under the Halo
License, per the competition terms.