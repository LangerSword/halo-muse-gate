"""Run Halo work on Modal instead of HF Jobs.

Why: HF Jobs credits are spent, while Modal credits are available. The Halo image is
public, so Modal can pull it directly, and a volume keeps the 55.7 GB checkpoint between
runs instead of downloading it every time.

    modal setup                      # once, in your browser
    modal run modal_gate.py --cmd "nvidia-smi"          # cheap check
    modal run modal_gate.py --cmd "bash /work/jobs/eval_in_job.sh"

`cmd` runs inside a clone of the repo, with the Halo image and the checkpoint volume
mounted. Secrets are not passed by default; add them to a Modal secret if a run needs one.
"""
import modal

IMAGE = modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper")
HF_CACHE = modal.Volume.from_name("halo-hf-cache", create_if_missing=True)
REPO = "https://github.com/LangerSword/halo-muse-gate"

app = modal.App("halo-gate")


@app.function(image=IMAGE, gpu="H100", timeout=5400, volumes={"/cache": HF_CACHE})
def run(cmd: str) -> str:
    import subprocess

    env = {"HF_HOME": "/cache/hf", "TMPDIR": "/cache/tmp", "PATH": "/usr/local/bin:/usr/bin:/bin",
           "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"}
    setup = subprocess.run(
        ["bash", "-c", f"mkdir -p /cache/hf /cache/tmp && git clone --depth 1 {REPO} /work"],
        capture_output=True, text=True)
    if setup.returncode != 0:
        return setup.stderr[-2000:]
    res = subprocess.run(["bash", "-c", cmd], cwd="/work", capture_output=True, text=True, env=env)
    HF_CACHE.commit()
    return (res.stdout + res.stderr)[-6000:]


@app.local_entrypoint()
def main(cmd: str = "nvidia-smi && python --version"):
    print(run.remote(cmd))
