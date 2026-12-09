#!/usr/bin/env bash
# Submit the Halo gate as an HF Job.
#
#   jobs/submit.sh probe         cheap: minutes, config only, no weights (~$1-2 at $5/hr)
#   jobs/submit.sh train         expensive: ~90 min plus a 55.7 GB download (~$8-12)
#   jobs/submit.sh train --go    actually submit it (train refuses without --go)
#   jobs/submit.sh probe --go
#
# Requires `hf auth login` on this machine. Credits cap the spend, but a job that is
# never submitted spends nothing, so both modes are dry runs without --go.
set -euo pipefail

MODE=${1:-probe}
GO=${2:-}
FLAVOR=${FLAVOR:-h200}
IMAGE=${IMAGE:-public.ecr.aws/whitecircle/halo:hopper}
REPO=${REPO:-https://github.com/LangerSword/halo-muse-gate}
RATE=${RATE:-5.00}          # H200 USD/hr, from `hf jobs hardware`

say() { printf '[submit] %s\n' "$*"; }
die() { printf '[submit] FAIL: %s\n' "$*" >&2; exit 1; }

[ "$MODE" = probe ] || [ "$MODE" = train ] || die "usage: jobs/submit.sh [probe|train] [--go]"

command -v hf >/dev/null || die "hf CLI not installed"
if hf auth whoami 2>&1 | grep -q 'Not logged in'; then
  die "not logged in. Run: hf auth login   (paste the token at the prompt, not in chat)"
fi

# no HF_TOKEN needed: the repo and the checkpoint are public, so the job gets no secret
CMD=(hf jobs run --detach --flavor "$FLAVOR" --name "halo-gate-$MODE" "$IMAGE"
     bash -c "set -e; (git clone --depth 1 $REPO /work 2>/dev/null || { curl -sL $REPO/archive/refs/heads/main.tar.gz | tar xz -C /tmp && mv /tmp/halo-muse-gate-main /work; }); bash /work/jobs/gate_in_job.sh $MODE ${CONFIG:-}")

if [ "$MODE" = train ]; then
  say "TRAIN: ~90 min + 55.7 GB download at \$$RATE/hr  =>  roughly \$8-12"
  [ "$GO" = "--go" ] || { say "dry run. Re-run with: jobs/submit.sh train --go"; exit 0; }
else
  say "PROBE: minutes, config only at \$$RATE/hr  =>  roughly \$1-2"
  [ "$GO" = "--go" ] || { say "dry run. Re-run with: jobs/submit.sh probe --go"; exit 0; }
fi

say "submitting: ${CMD[*]:0:180}..."
"${CMD[@]}"
say "watch it with: hf jobs logs \$(hf jobs list --format quiet | head -1)"
