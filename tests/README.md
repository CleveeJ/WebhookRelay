# Integration tests

One happy-path test per Lambda. Each test invokes the Lambda **deployed on
[MiniStack](https://github.com/ministackorg/ministack)** (a local AWS emulator),
the same way the Test button in the Lambda console does, and checks the answer.
The Lambdas use MiniStack's real DynamoDB tables and SQS queue, created by the
Terraform in `infra/`.

| Test | Happy path |
| ---- | ---------- |
| `integration/test_signup.py` | `POST /producers` → 201 with a new producer ID and API key |
| `integration/test_endpoints.py` | register → list → delete an endpoint (201, 200, 204) |
| `integration/test_ingestion.py` | `POST /webhooks` → 202, event `QUEUED` |
| `integration/test_status.py` | `GET /events/{event_id}` → 200 with the deliveries |
| `integration/test_mock_receiver.py` | `POST /mock-receiver` → 200 `{received: true}` |
| `integration/test_delivery.py` | SQS message → POST to the endpoint → delivery `DELIVERED` |

The handlers are still placeholders, so these tests fail until each handler is
implemented.

## Setup (once)

Needs Docker Desktop, Terraform and Python. Everything below runs **inside `tests/`**:

```bash
cd tests
python -m venv .venv
source .venv/Scripts/activate        # Git Bash. PowerShell: .venv\Scripts\Activate.ps1  (Linux/macOS: .venv/bin/activate)
pip install -r requirements.txt
```

## Run

From `tests/`, with the venv active:

```bash
bash ../scripts/test-local.sh --keep   # start MiniStack, deploy infra/, run all tests, keep it running
pytest                                 # re-run the tests (against what is deployed)
pytest -v -k ingestion                 # only tests with "ingestion" in the name, one line per test
bash ../scripts/test-local.sh --down   # stop MiniStack and its Lambda containers
```

- `-v` prints each test with its result. `-k <word>` runs only tests whose name contains that word.
- `pytest` alone doesn't redeploy. After changing a handler in `services/`, run
  `bash ../scripts/test-local.sh --keep` again to deploy the new code.
- `test-local.sh` without `--keep` also removes the local Terraform state at the end.
- `test_delivery.py` needs internet access: it delivers to `https://httpbin.org/status/200`.

## Files

| File | Purpose |
| ---- | ------- |
| `conftest.py` | fixtures: `invoke`, the fixed test producer, `api_event()` / `sqs_event()` builders |
| `integration/test_*.py` | the tests |
| `ministack/ministack.tf.tmpl` | copied into `infra/` during a run: points Terraform at MiniStack, local state |
| `ministack/init/ready.d/01-labrole.sh` | creates the fake `LabRole` that `infra/` looks up |
| `tf-outputs.json` | written by `test-local.sh` (function, table and queue names); gitignored |

## CI/CD

| Workflow | Trigger | Does |
| -------- | ------- | ---- |
| `.github/workflows/ci.yml` | push to `main` or `infra` (and called by CD) | fmt + validate, then `scripts/test-local.sh` on MiniStack |
| `.github/workflows/cd.yml` | manual only (Actions → CD → Run workflow) | CI first, then the real `terraform plan` + `apply` |
