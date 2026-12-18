#!/usr/bin/env bash
# Run the MiniStack test pipeline locally (Git Bash on Windows, Linux, macOS).
# Same steps as CI: start MiniStack -> terraform apply with override -> pytest.
#
#   scripts/test-local.sh           run everything, then delete the local TF state
#   scripts/test-local.sh --keep    same, but keep the local TF state (faster reruns)
#   scripts/test-local.sh --down    just stop MiniStack and its Lambda containers
# MiniStack itself keeps running after a run in both of the first two modes.
set -euo pipefail

# The image tag is pinned so an emulator update cannot break the tests by surprise.
MINISTACK_IMAGE="${MINISTACK_IMAGE:-ministackorg/ministack:1.6.2}"
NETWORK=ministack-net
CONTAINER=ministack
ENDPOINT=http://localhost:4566

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Windows Docker needs a Windows-style path for bind mounts (pwd -W exists only in Git Bash).
if (cd "$ROOT" && pwd -W >/dev/null 2>&1); then ROOT_FOR_DOCKER="$(cd "$ROOT" && pwd -W)"; else ROOT_FOR_DOCKER="$ROOT"; fi
OVERRIDE="$ROOT/infra/zz_ministack_override.tf"
# Keep MiniStack's Terraform data dir and state OUT of infra/, so an existing
# real `terraform init` (S3 backend) in infra/.terraform is never touched.
export TF_DATA_DIR="$ROOT/tests/ministack/.terraform"
STATE="$ROOT/tests/ministack/terraform.tfstate"

# Fake credentials: nothing here may ever reach real AWS.
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1
export AWS_ENDPOINT_URL="$ENDPOINT"
unset AWS_SESSION_TOKEN AWS_PROFILE || true
export MSYS_NO_PATHCONV=1   # stop Git Bash rewriting /var/run/docker.sock

KEEP=0
case "${1:-}" in
  --keep) KEEP=1 ;;
  --down)
    docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
    # Warm Lambda containers MiniStack started (label ministack=lambda) outlive it otherwise.
    lambdas="$(docker ps -aq --filter label=ministack=lambda)"
    [ -n "$lambdas" ] && docker rm -f $lambdas >/dev/null
    echo "MiniStack and its Lambda containers stopped."; exit 0 ;;
  "") ;;
  *) echo "usage: $0 [--keep|--down]" >&2; exit 2 ;;
esac

cleanup() {
  rm -f "$OVERRIDE"
  if [ "$KEEP" = 0 ]; then
    rm -rf "$TF_DATA_DIR" "$STATE" "$STATE.backup"
  fi
}
trap cleanup EXIT

# --- 1. MiniStack container (reused when already running) ---------------------
docker network inspect "$NETWORK" >/dev/null 2>&1 || docker network create "$NETWORK" >/dev/null
if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  # LAMBDA_EXECUTOR=docker runs each Lambda in the real AWS runtime image (boto3 included).
  docker run -d --name "$CONTAINER" --network "$NETWORK" -p 4566:4566 \
    -e LAMBDA_EXECUTOR=docker -e DOCKER_NETWORK="$NETWORK" \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$ROOT_FOR_DOCKER/tests/ministack/init:/docker-entrypoint-initaws.d" \
    "$MINISTACK_IMAGE" >/dev/null
fi
echo "Waiting for MiniStack..."
for _ in $(seq 1 30); do
  curl -sf "$ENDPOINT/_ministack/health" >/dev/null && break
  sleep 2
done
curl -sf "$ENDPOINT/_ministack/health" >/dev/null || { docker logs "$CONTAINER" | tail -50; exit 1; }

# No local state means a fresh apply: wipe whatever a previous run left in a
# reused container, or Terraform fails on resources that already exist.
# ?init=1 re-runs the init scripts, so LabRole comes back.
if [ ! -f "$STATE" ]; then
  curl -sf -X POST "$ENDPOINT/_ministack/reset?init=1" >/dev/null
fi

# --- 2. Fake LabRole (normally created by the ready.d init script) -------------
# Init scripts run just after "ready"; wait for the role, create it ourselves if missing.
for _ in $(seq 1 10); do
  docker exec "$CONTAINER" aws --region us-east-1 --endpoint-url "$ENDPOINT" iam get-role --role-name LabRole >/dev/null 2>&1 && break
  sleep 1
done
docker exec "$CONTAINER" aws --region us-east-1 --endpoint-url "$ENDPOINT" iam get-role --role-name LabRole >/dev/null 2>&1 \
  || docker exec "$CONTAINER" sh /docker-entrypoint-initaws.d/ready.d/01-labrole.sh \
  || docker exec "$CONTAINER" aws --region us-east-1 --endpoint-url "$ENDPOINT" iam get-role --role-name LabRole >/dev/null

# --- 3. Terraform apply against MiniStack --------------------------------------
cp "$ROOT/tests/ministack/ministack.tf.tmpl" "$OVERRIDE"
cd "$ROOT/infra"
terraform init -input=false -reconfigure -backend-config="path=$STATE"
terraform apply -auto-approve -input=false
terraform output -json > ../tests/tf-outputs.json
cd "$ROOT"

# --- 4. Integration tests (run from tests/, like the README) --------------------
PY=python; command -v python >/dev/null 2>&1 || PY=python3
# Prefer the tests venv (tests/.venv): Scripts/ on Windows, bin/ elsewhere. CI has no venv.
if [ -x "$ROOT/tests/.venv/Scripts/python.exe" ]; then PY="$ROOT/tests/.venv/Scripts/python.exe"
elif [ -x "$ROOT/tests/.venv/bin/python" ]; then PY="$ROOT/tests/.venv/bin/python"; fi
cd "$ROOT/tests"
"$PY" -m pytest -v
cd "$ROOT"

if [ "$KEEP" = 1 ]; then
  echo "Kept MiniStack running. Stop it with: scripts/test-local.sh --down"
else
  echo "Done. MiniStack still running; use --down to remove it."
fi
