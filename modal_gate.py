"""Run Halo work on Modal instead of HF Jobs.

Why: HF Jobs credits are spent, while Modal credits are available. The Halo image is
public, so Modal pulls it directly (built once, then cached), and a volume keeps the
55.7 GB checkpoint between runs instead of downloading it every time.

    modal run modal_gate.py --cmd "nvidia-smi"                      # cheap check
    modal run modal_gate.py --cmd "bash jobs/preference_in_job.sh"   # the SMPO run

`cmd` runs inside a fresh clone of this repo, in the Halo image, with the cache volume
mounted at /cache. SCRATCH points into that volume, so checkpoints and datasets persist.
The Modal token comes from ~/.modal.toml; no other secret is needed for public models.
"""
import modal

IMAGE = modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper")
CACHE = modal.Volume.from_name("halo-cache", create_if_missing=True)
REPO = "https://github.com/LangerSword/halo-muse-gate"

app = modal.App("halo-gate")


@app.function(image=IMAGE, gpu="H100", timeout=7200, volumes={"/cache": CACHE})
def run(cmd: str) -> str:
    import subprocess

    env = {"HF_HOME": "/cache/hf", "SCRATCH": "/cache/scratch", "TMPDIR": "/cache/tmp",
           "PATH": "/usr/local/bin:/usr/bin:/bin",
           "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"}
    setup = subprocess.run(
        ["bash", "-c", f"mkdir -p /cache/hf /cache/tmp /cache/scratch && rm -rf /work && "
                       f"git clone --depth 1 {REPO} /work"], capture_output=True, text=True)
    if setup.returncode != 0:
        return setup.stderr[-2000:]
    res = subprocess.run(["bash", "-c", cmd], cwd="/work", capture_output=True, text=True, env=env)
    CACHE.commit()
    return (res.stdout + res.stderr)[-6000:]


@app.local_entrypoint()
def main(cmd: str = "nvidia-smi && python --version"):
    print(run.remote(cmd))
