#!/usr/bin/env bash
# Budget-guarded launcher for the Muse gate on AWS.
#
#   aws/gate.sh preflight      free: quota, live spot price, cost estimate, leftovers
#   aws/gate.sh launch         prints exactly what it WOULD do, spends nothing
#   aws/gate.sh launch --go    actually launches (needs spot or on-demand P quota)
#   aws/gate.sh status         instance + volume state, and the running cost so far
#   aws/gate.sh teardown       terminates this gate's instances, then verifies nothing bills
#
# Three guards, all enforced rather than advisory:
#   MAX_HOURLY  highest spot price we accept           (default 5.00 USD/hr)
#   MAX_HOURS   hard wall-clock cap, enforced IN the box by user-data + terminate-on-shutdown
#   MAX_BUDGET  refuses to launch if MAX_HOURS*MAX_HOURLY exceeds it  (default 12 USD)
#
# The instance shuts itself down even if this laptop dies mid-run: the cap lives in the
# instance's user-data, not in a polling loop here.
set -euo pipefail

REGION=${REGION:-us-east-1}
TYPE=${TYPE:-p5.4xlarge}
VCPUS=16
MAX_HOURLY=${MAX_HOURLY:-5.00}
MAX_HOURS=${MAX_HOURS:-2}
MAX_BUDGET=${MAX_BUDGET:-12}
NAME=${NAME:-halo-muse-gate}
KEY_NAME=${KEY_NAME:-}
DISK_GB=${DISK_GB:-300}
export AWS_REGION="$REGION" AWS_DEFAULT_REGION="$REGION"

say() { printf '[gate] %s\n' "$*"; }
die() { printf '[gate] FAIL: %s\n' "$*" >&2; exit 1; }

estimate() { python3 -c "print(f'{float(\"$MAX_HOURLY\") * float(\"$MAX_HOURS\"):.2f}')"; }

spot_quota() { aws service-quotas get-service-quota --service-code ec2 --quota-code L-7212CCBC --query 'Quota.Value' --output text; }
p_quota()    { aws service-quotas get-service-quota --service-code ec2 --quota-code L-417A185B --query 'Quota.Value' --output text; }
spot_price() { aws ec2 describe-spot-price-history --instance-types "$TYPE" --product-descriptions "Linux/UNIX" \
                 --availability-zone "${REGION}a" --start-time "$(date -u -d '-1 hour' +%Y-%m-%dT%H:%M:%S)" \
                 --query 'reverse(sort_by(SpotPriceHistory, &Timestamp))[0].SpotPrice' --output text; }
live_ids()   { aws ec2 describe-instances --filters "Name=tag:Name,Values=$NAME" \
                 "Name=instance-state-name,Values=pending,running,stopping,stopped" \
                 --query 'Reservations[].Instances[].InstanceId' --output text; }
live_vols()  { aws ec2 describe-volumes --filters "Name=tag:Name,Values=$NAME" \
                 "Name=status,Values=creating,available,in-use" --query 'Volumes[].VolumeId' --output text; }

preflight() {
  say "region $REGION  type $TYPE  guards: <= \$$MAX_HOURLY/hr, <= ${MAX_HOURS}h, budget \$$MAX_BUDGET"
  local sq pq sp est
  sq=$(spot_quota); pq=$(p_quota); sp=$(spot_price); est=$(estimate)
  say "spot vCPU quota   : $sq  (need $VCPUS)"
  say "on-demand P quota : $pq  (need $VCPUS)"
  say "spot price now    : \$$sp/hr"
  say "worst-case cost   : \$$est  (${MAX_HOURS}h at \$$MAX_HOURLY)"
  local ids vols
  ids=$(live_ids); vols=$(live_vols)
  [ -z "$ids" ] || say "ALREADY RUNNING   : $ids"
  [ -z "$vols" ] || say "LEFTOVER VOLUMES  : $vols"
  python3 -c "import sys; sys.exit(0 if $est <= $MAX_BUDGET else 1)" \
    || die "estimate \$$est exceeds MAX_BUDGET \$$MAX_BUDGET"
  python3 -c "import sys; sys.exit(0 if $sp <= $MAX_HOURLY else 1)" \
    || die "spot price \$$sp/hr exceeds MAX_HOURLY \$$MAX_HOURLY"
  if python3 -c "import sys; sys.exit(0 if $sq >= $VCPUS else 1)"; then
    say "path: SPOT (cheapest)"
  elif python3 -c "import sys; sys.exit(0 if $pq >= $VCPUS else 1)"; then
    say "path: ON-DEMAND P available, but it costs roughly 3x the spot rate"
    [ "${ALLOW_ONDEMAND:-0}" = 1 ] \
      || die "refusing on-demand: the \$MAX_HOURLY guard is set for spot.
      Set ALLOW_ONDEMAND=1 (and a realistic MAX_HOURLY) if you really want it."
  else
    die "no GPU path: spot quota $sq and P quota $pq are both below $VCPUS vCPU.
      Increases already requested; check them with:
      aws service-quotas list-requested-service-quota-change-history --service-code ec2
      Or ask for more:
      aws service-quotas request-service-quota-increase --service-code ec2 \\
        --quota-code L-7212CCBC --desired-value $VCPUS"
  fi
  say "preflight OK"
}

ami_id() {
  if [ -n "${AMI_ID:-}" ]; then echo "$AMI_ID"; return; fi
  aws ssm get-parameter \
    --name /aws/service/deeplearning/ami/x86_64/oss-nvidia-driver-gpu-ubuntu-22.04/latest/ami-id \
    --query 'Parameter.Value' --output text 2>/dev/null \
    || die "could not resolve a DLAMI id; pass AMI_ID=..."
}

launch() {
  [ "${1:-}" = "--go" ] || { say "dry run. The real command is:"; launch_cmd | sed 's/^/  /'; say "add --go to run it"; return; }
  preflight
  [ -n "$KEY_NAME" ] || die "set KEY_NAME=<your key pair>"
  local ami; ami=$(ami_id)
  say "launching $TYPE from $ami (cap ${MAX_HOURS}h, then the box terminates itself)"
  eval "$(launch_cmd | sed 's/^aws ec2 run-instances/aws ec2 run-instances/')" \
    --query 'Instances[0].[InstanceId,State.Name,LaunchTime]' --output text
}

launch_cmd() {
  local ami; ami=$(ami_id)
  local userdata; userdata=$(printf '#!/bin/bash\nshutdown -h +%d\necho "hard cap: terminate at +%d min" > /var/log/gate-cap.log\n' \
    $(( MAX_HOURS * 60 - 15 )) $(( MAX_HOURS * 60 - 15 )) | base64 -w0)
  cat <<EOF
aws ec2 run-instances --region $REGION --image-id $ami --instance-type $TYPE \\
  --key-name $KEY_NAME \\
  --instance-market-options '{"MarketType":"spot","SpotOptions":{"MaxPrice":"$MAX_HOURLY","SpotInstanceType":"one-time","InstanceInterruptionBehavior":"terminate"}}' \\
  --instance-initiated-shutdown-behavior terminate \\
  --user-data $userdata \\
  --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":$DISK_GB,"VolumeType":"gp3","DeleteOnTermination":true}}]' \\
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=$NAME}]' 'ResourceType=volume,Tags=[{Key=Name,Value=$NAME}]'
EOF
}

status() {
  local ids; ids=$(live_ids)
  if [ -z "$ids" ]; then say "no gate instances"; else
    aws ec2 describe-instances --instance-ids $ids --query 'Reservations[].Instances[].[InstanceId,InstanceType,State.Name,LaunchTime,SpotInstanceRequestId]' --output text
    say "hourly cap \$$MAX_HOURLY, so far at most \$$(python3 -c "
import datetime,json,subprocess
launch=subprocess.check_output(['aws','ec2','describe-instances','--instance-ids','$ids','--query','Reservations[0].Instances[0].LaunchTime','--output','text'],text=True).strip().strip('\"')
t=datetime.datetime.fromisoformat(launch.replace('Z','+00:00'))
h=(datetime.datetime.now(datetime.timezone.utc)-t).total_seconds()/3600
print(f'{h*float(\"$MAX_HOURLY\"):.2f} ({h:.2f}h)')")"
  fi
  local vols; vols=$(live_vols)
  [ -n "$vols" ] && say "volumes: $vols" || say "no gate volumes"
}

teardown() {
  local ids; ids=$(live_ids)
  if [ -n "$ids" ]; then say "terminating $ids"; aws ec2 terminate-instances --instance-ids $ids --query 'TerminatingInstances[].[InstanceId,CurrentState.Name]' --output text; fi
  say "waiting for instances to reach terminated"
  aws ec2 wait instance-terminated --instance-ids $ids 2>/dev/null || true
  local vols; vols=$(live_vols)
  if [ -n "$vols" ]; then say "WARNING volumes still present: $vols (DeleteOnTermination should have removed them)"; else say "no volumes left"; fi
  local eips; eips=$(aws ec2 describe-addresses --query 'length(Addresses)' --output text)
  say "elastic IPs on the account: $eips (each idle one bills hourly)"
  say "teardown verified"
}

case "${1:-preflight}" in
  preflight) preflight ;;
  launch) shift; launch "${1:-}" ;;
  status) status ;;
  teardown) teardown ;;
  *) die "usage: aws/gate.sh [preflight|launch [--go]|status|teardown]" ;;
esac
