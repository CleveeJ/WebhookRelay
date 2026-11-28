#!/usr/bin/env bash
set -euo pipefail

# Never let the AWS CLI open a pager (breaks CI and scripted use).
export AWS_PAGER=""

command -v aws >/dev/null 2>&1 || {
  printf 'AWS CLI is required.\n' >&2
  exit 1
}

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Load .env (CRLF-safe); variables already set in the environment win.
if [[ -f "$REPO_ROOT/.env" ]]; then
  saved_names=()
  saved_values=()
  for name in AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_DEFAULT_REGION AWS_REGION AWS_PROFILE; do
    if [[ -n "${!name+x}" ]]; then
      saved_names+=("$name")
      saved_values+=("${!name}")
    fi
  done

  set -a
  # shellcheck disable=SC1090
  . <(tr -d '\r' < "$REPO_ROOT/.env")
  set +a

  for i in "${!saved_names[@]}"; do
    export "${saved_names[$i]}=${saved_values[$i]}"
  done
fi

if ! ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text 2>/dev/null)"; then
  printf 'AWS credentials invalid or expired. Update GitHub secrets AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN (or .env when running locally).\n' >&2
  exit 1
fi

REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-us-east-1}}"
export AWS_REGION="$REGION"
BUCKET="${TF_STATE_BUCKET:-webhookrelay-dev-tfstate-${ACCOUNT_ID}-${REGION}}"

# Does the bucket exist? Decide from head-bucket's exit code and error text.
if HEAD_OUTPUT="$(aws s3api head-bucket --bucket "$BUCKET" 2>&1)"; then
  printf 'State bucket already exists: %s\n' "$BUCKET"
else
  case "$HEAD_OUTPUT" in
    *404*|*"Not Found"*|*NoSuchBucket*)
      printf 'Creating state bucket: %s\n' "$BUCKET"
      create_args=(--bucket "$BUCKET" --region "$REGION")
      # us-east-1 must NOT be given a LocationConstraint; every other region must.
      if [[ "$REGION" != "us-east-1" ]]; then
        create_args+=(--create-bucket-configuration "LocationConstraint=$REGION")
      fi
      if ! CREATE_OUTPUT="$(aws s3api create-bucket "${create_args[@]}" 2>&1)"; then
        case "$CREATE_OUTPUT" in
          *BucketAlreadyOwnedByYou*)
            printf 'State bucket already owned by this account: %s\n' "$BUCKET"
            ;;
          *BucketAlreadyExists*)
            printf 'Bucket name "%s" is taken by another AWS account. Set TF_STATE_BUCKET to a unique name.\n' "$BUCKET" >&2
            exit 1
            ;;
          *)
            printf '%s\n' "$CREATE_OUTPUT" >&2
            exit 1
            ;;
        esac
      fi
      # Bucket creation is eventually consistent; wait before configuring it.
      aws s3api wait bucket-exists --bucket "$BUCKET"
      ;;
    *403*|*Forbidden*)
      printf 'Access denied to bucket "%s": it is owned by another account or the credentials lack permission. Set TF_STATE_BUCKET to a different, unique name.\n' "$BUCKET" >&2
      exit 1
      ;;
    *)
      printf '%s\n' "$HEAD_OUTPUT" >&2
      exit 1
      ;;
  esac
fi

# Always (re)apply settings: these calls are declarative, so repeating them
# is safe and repairs a bucket left half-configured by an interrupted run.
aws s3api put-bucket-versioning \
  --bucket "$BUCKET" \
  --versioning-configuration Status=Enabled

aws s3api put-bucket-encryption \
  --bucket "$BUCKET" \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

aws s3api put-public-access-block \
  --bucket "$BUCKET" \
  --public-access-block-configuration 'BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true'

# Write backend.hcl atomically (temp file in the same dir, then rename).
BACKEND_HCL="$REPO_ROOT/infra/backend.hcl"
TMP_HCL="$(mktemp "$REPO_ROOT/infra/.backend.hcl.XXXXXX")"
trap 'rm -f "$TMP_HCL"' EXIT
printf 'bucket = "%s"\nregion = "%s"\n' "$BUCKET" "$REGION" > "$TMP_HCL"
mv -f "$TMP_HCL" "$BACKEND_HCL"

# In GitHub Actions, expose the values to later steps (no secrets here).
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  {
    printf 'bucket=%s\n' "$BUCKET"
    printf 'region=%s\n' "$REGION"
  } >> "$GITHUB_OUTPUT"
fi

printf 'State bucket ready: %s\n' "$BUCKET"
printf 'Region: %s\n' "$REGION"
printf 'Wrote %s\n' "$BACKEND_HCL"
printf 'Next step: terraform -chdir=infra init -reconfigure -backend-config=backend.hcl\n'
