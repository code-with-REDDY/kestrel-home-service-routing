# Kestrel Home Service-Request Routing

A local decision-support application for assigning incoming Kestrel Home service requests to one of seven service teams. The project combines a scikit-learn text classifier, a FastAPI service, and a React operations dashboard. It runs locally and does not call a paid model API.

> **Data handling:** The supplied operations policy prohibits publishing customer and operational data. Keep source CSVs, `predictions.csv`, validation outputs, and any derived reports in an approved local location. Do not push this working repository or its Git history to a public repository: an earlier local commit contains source data.

## 1. Purpose and operating decision

The training target, `team_label`, represents the bot's **initial queue**. It is not the final team that closed a request and is not an audited label for the team's objectively correct destination. The model therefore estimates agreement with historical bot routing; that score alone is not evidence that the first route was correct or that replacing the bot will save money.

On the chronological CRM holdout (2,135 requests from April–June 2026), the selected model achieved **95.69% exact-match accuracy** and **95.48% macro-F1** against the initial queue labels. In that same holdout, the recorded final team differed from the initial team for **23.33%** of requests. The recommendation is to run a monitored shadow pilot and audit intended routes, transfers, recontacts, human review, and full operating costs before considering a bot replacement.

## 2. System overview

```text
Browser (React / Vite :5173)
    │ same-origin requests; Vite proxies API paths
    ▼
FastAPI (:8000)
    ├── Authentication: SQLite users and sessions
    ├── Routing: in-memory TF-IDF + LinearSVC model
    └── Historical dashboard metrics: validation_metrics.json
```

The API trains the model when `app.py` is imported. It reads `train.csv` and `teams.csv` from `KESTREL_DATA_DIR` (default: the repository's `data/` directory). The trained pipeline stays in process memory; no serialized model artifact is loaded or written. `/metrics` also reads the output of `evaluate.py`.

### Repository layout

| Path | Responsibility |
|---|---|
| `app.py` | FastAPI application, validation, authentication routes, metrics, and prediction endpoint |
| `auth_store.py`, `sql/auth_schema.sql` | SQLite account/session persistence and schema |
| `routing_model.py` | Feature construction, training, prediction, review flags, and explanations |
| `eda.py` | Dataset quality analysis and figures |
| `evaluate.py` | Chronological model validation and dashboard metrics |
| `benchmark_models.py` | Candidate-model comparison, confusion matrix, and scrubbed error examples |
| `make_predictions.py` | Generates the required prediction CSV |
| `frontend/` | React + TypeScript dashboard built with Vite |
| `data/` | Local-only input CSVs; source files are not included in Git |
| `reports/` | EDA and benchmark reports and figures |
| `tests/` | API, authentication, model, and output-format tests |
| `predictions.csv` | Generated submission file; contains operational request IDs |

## 3. Data inputs and generated outputs

Place the authorized input files in `data/` or point `KESTREL_DATA_DIR` to an approved directory:

| File | Use |
|---|---|
| `train.csv` | CRM-labelled requests used for model fitting and chronological validation |
| `teams.csv` | Canonical team names, historical aliases, and team responsibility descriptions |
| `test_unlabelled.csv` | Requests for which `make_predictions.py` generates routes |
| `resolution_log.csv` | Final-team and transfer context used for operational analysis; excluded from model features |

The input pack is required locally and intentionally omitted from the repository's tracked files. Set `KESTREL_DATA_DIR` before running scripts or starting the API if the pack is stored elsewhere. The environment variable must be set in each terminal session that runs the backend.

Generated artifacts:

- `eda.py` writes `reports/eda_report.md` and figures under `reports/figures/`.
- `evaluate.py` writes root-level `validation_metrics.json` and `validation_report.md`; the API reads the JSON file for `/metrics`.
- `benchmark_models.py` writes the model comparison, confusion matrix, model report, and scrubbed examples under `reports/`.
- `make_predictions.py` writes root-level `predictions.csv` with columns `request_id,team`, preserving input row order.

These outputs can contain client-specific operational information. Keep them local and review them before sharing.

## 4. Model and routing workflow

1. `train_router` reads `train.csv`, keeps rows whose `source` is `crm`, and maps historical renamed labels to the canonical names in `teams.csv`.
2. The model joins `request_text`, `product_family`, `channel`, and `warranty_status` into its text input. Request IDs, timestamps, source-system labels, and resolution outcomes are not model features.
3. Character-level TF-IDF uses 2–5 character n-grams, sublinear term frequency, and `min_df=2`. A `LinearSVC(C=1.5)` predicts the queue label.
4. `predict_record` calculates the difference between the top two LinearSVC decision scores. This is a relative margin, **not a probability**.
5. Requests are flagged for human review when the margin is below `0.35` or an explicit policy-conflict check fires. The `standard` tier begins below `0.75`; these thresholds are operational heuristics, not calibrated confidence estimates.
6. Explanations include the predicted team's responsibility, matching text cues, and any policy-conflict notice. A conflict triggers review; it does not silently replace the classifier's prediction.

`evaluate.py` uses a chronological split: CRM requests before April 2026 for fitting and requests from April 2026 onward for validation. It reports exact-match accuracy, macro-F1, review coverage, and resolution context. The validation target remains the bot's initial label, not an independently verified correct route.

## 5. Technology stack

- **Backend:** Python, FastAPI, Pydantic, Uvicorn
- **Model and analysis:** pandas, scikit-learn, matplotlib
- **Persistence:** SQLite via Python's standard-library `sqlite3`
- **Frontend:** React 19, TypeScript, Vite 6
- **Tests:** pytest and FastAPI `TestClient`

No hosted model service, paid API key, or external database is required for local operation.

## 6. Installation and configuration

### Prerequisites

- Python 3.10 or later
- Node.js 20 or later and npm
- The authorized CSV input pack described above

### Python environment

Run these commands from the repository root in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

To use an approved data directory outside the repository:

```powershell
$env:KESTREL_DATA_DIR = "C:\approved\kestrel-data"
```

For production behind HTTPS, configure the session cookie as secure:

```powershell
$env:KESTREL_AUTH_COOKIE_SECURE = "1"
```

The authentication database defaults to `instance/users.sqlite3`. Override its location with `KESTREL_AUTH_DB`:

```powershell
$env:KESTREL_AUTH_DB = "C:\approved\local-state\users.sqlite3"
```

The database directory is created automatically. Set environment variables before launching the API; configuration is read when `app.py` is imported.

## 7. Build and run

### Prepare local analysis outputs

From the repository root, with the Python environment activated and input data available:

```powershell
python eda.py
python evaluate.py
python benchmark_models.py
python make_predictions.py
```

`evaluate.py` must run before the dashboard can load historical metrics. The API can still be started without the other generated reports, but model training requires `train.csv` and `teams.csv`.

### Start the backend

In a PowerShell terminal at the repository root:

```powershell
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The API listens on `127.0.0.1:8000`. Health and interactive API documentation are available at:

- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/docs`

### Start the frontend

In a second terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/auth`, `/health`, `/metrics`, and `/predict` to the backend on port 8000.

For a frontend production build:

```powershell
Set-Location frontend
npm run build
```

This compiles and bundles the frontend; a production web server or deployment configuration is not included.

## 8. Authentication and database

The SQL schema is in [`sql/auth_schema.sql`](sql/auth_schema.sql). On API initialization, the app creates the configured SQLite database and applies the schema.

### `users`

Stores `id`, case-insensitive unique `email`, `display_name`, `password_hash`, `password_salt`, `created_at`, and `is_active`. Passwords are processed with `hashlib.scrypt` and a per-user random salt; plaintext passwords are not stored.

### `sessions`

Stores `id`, `user_id` (foreign key), `token_hash`, `created_at`, `expires_at`, and `revoked_at`. The browser receives a random session token in an HttpOnly, SameSite=Strict cookie. Only its SHA-256 hash is stored in SQLite. Sessions expire after seven days; logout revokes the active session.

Passwords must be 12–128 characters for account creation. All accounts currently have the same access; there is no role-based authorization.

## 9. HTTP API

All endpoints use JSON except `GET` responses. Authentication is cookie-based. `/health` is public; `/metrics` and `/predict` require a valid session.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/health` | No | Reports API/model health |
| `POST` | `/auth/signup` | No | Creates an account and starts a session (`201`) |
| `POST` | `/auth/login` | No | Verifies credentials and starts a session |
| `POST` | `/auth/logout` | Optional | Revokes the current session and clears the cookie |
| `GET` | `/auth/me` | Yes | Returns the authenticated user's profile |
| `GET` | `/metrics` | Yes | Returns training and historical validation metrics |
| `POST` | `/predict` | Yes | Returns a team suggestion, reasons, and review status |

### Account creation

```json
{
  "display_name": "Desk User",
  "email": "desk-user@example.test",
  "password": "replace-with-a-long-password"
}
```

`POST /auth/signup` requires `display_name`, `email`, and `password`. Duplicate email addresses return `409`; invalid payloads return `422`. Login returns `401` for invalid credentials.

### Prediction request

`request_text` is required and must contain 1–3,000 characters. Other fields are optional; unknown fields are rejected.

```json
{
  "request_text": "Water purifier leaking water from the base",
  "product_family": "Water Purifier",
  "channel": "chat",
  "warranty_status": "in_warranty"
}
```

The response contains the canonical `team`, a `confidence` tier and relative decision margin, `review_recommended`, and a list of employee-readable `reasons`. The margin is not a probability.

Example PowerShell request using a cookie session:

```powershell
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$account = @{
  display_name = "Desk User"
  email = "desk-user@example.test"
  password = "replace-with-a-long-password"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/auth/signup -Method Post `
  -ContentType "application/json" -Body $account -WebSession $session

$request = @{
  request_text = "Water purifier leaking water from the base"
  product_family = "Water Purifier"
  channel = "chat"
  warranty_status = "in_warranty"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post `
  -ContentType "application/json" -Body $request -WebSession $session
```

`/metrics` returns `503` if `validation_metrics.json` has not been generated. Validation errors return `422`; unauthenticated access to protected routes returns `401`.

## 10. Testing and verification

Run the backend tests from the repository root:

```powershell
python -m pytest -q
```

The suite covers team-label normalization, prediction explanations and review flags, authentication and session persistence, protected endpoints, request validation, and prediction-file shape/order. Tests that exercise data-backed behavior require the authorized CSV pack under `data/`.

Build the frontend:

```powershell
Set-Location frontend
npm run build
```

## 11. Security and operational limitations

This is a local decision-support prototype, not a production identity or routing platform. It does not implement email verification, password recovery, login rate limiting, account lockout, role-based access, or a database migration/backup process. The Secure cookie flag is off by default for local HTTP; enable it behind HTTPS before deployment. Use a reviewed TLS termination, secrets/configuration policy, access controls, retention policy, monitoring, and tested database backups before any production exposure.

The API does not log raw request text or passwords. It logs request method/path/status and, when provided, the request ID, predicted team, and review flag. The frontend keeps session history in page memory only and does not persist request text.

Historical-label agreement must not be presented as audited routing accuracy or guaranteed savings. Keep the existing bot during a prospective shadow pilot and use human-reviewed outcomes to decide whether to change routing operations.
