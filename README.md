# Kestrel Home service-request routing

Local decision-support prototype for routing one service request to one of seven teams. It uses a locally trained scikit-learn model; no paid model API or API key is required.

## Data handling comes first

Operations Policy v4.1 prohibits publishing customer and operational data to public repositories or sharing beyond the engagement team. Raw source CSVs are excluded from Git by `.gitignore`; keep the provided pack in an approved local/engagement directory. `predictions.csv` remains at the repository root as required, but it contains operational request IDs and must not be published either. Do not push this repository to GitHub or public Drive. Authorized `train.csv`, `test_unlabelled.csv`, `teams.csv`, and `resolution_log.csv` files are required under `data/`; set `KESTREL_DATA_DIR` to an approved alternate location for the API and analysis scripts. The files are intentionally not bundled for public distribution. Only run this repository where the source data has been approved.

## Business decision

The model is trained to match `team_label`, which the email thread defines as the bot's **initial queue**. It does not learn the final closing team. Recent CRM validation shows a 95.69% exact match to initial labels on 2,135 held-out requests, but the final team differed on 23.33% of that cohort. High label agreement therefore does not prove correct first routing or cost reduction. The recommendation is shadow mode and an audited pilot before any bot cancellation.

The latest evaluation and data findings are in [validation_report.md](./validation_report.md), [reports/eda_report.md](./reports/eda_report.md), and [reports/model_evaluation.md](./reports/model_evaluation.md). No hidden outcome score is known.

## Architecture

- **API:** FastAPI (`app.py`) loads the CRM-trained character TF-IDF + LinearSVC model and provides sign-up, login, logout, session, metrics, and prediction endpoints.
- **Accounts:** SQLite stores user records and revocable, expiring sessions. Routing metrics and predictions require a signed-in account.
- **Frontend:** React + TypeScript + Vite (`frontend/`), with Sign in/Sign up screens, Overview, New Request, and in-memory Session History. Vite proxies local API calls to port 8000.
- **Model:** Shared model and explanation logic is in `routing_model.py`.
- **Evaluation:** `eda.py`, `evaluate.py`, and `benchmark_models.py` generate reports and charts under `reports/`.
- **Output:** `make_predictions.py` writes one canonical-team prediction per unlabelled row to root `predictions.csv`.

The browser history is transient and stores only product, team, time, and review status in page memory. It does not persist customer request text.

## Accounts and local SQL storage

The API creates `instance/users.sqlite3` and the tables in [`sql/auth_schema.sql`](./sql/auth_schema.sql) when it starts. Set `KESTREL_AUTH_DB` to choose another SQLite file. The `users` table stores normalized email, display name, a salted scrypt password hash, and account creation time; the `sessions` table stores only a hash of each random session token, with creation, expiry, and revocation timestamps. Passwords and raw session tokens are never written to SQL.

The frontend uses `POST /auth/signup`, `POST /auth/login`, `POST /auth/logout`, and `GET /auth/me`. Successful sign-up and login issue an HttpOnly, SameSite=Strict cookie. Sessions expire after seven days; logout revokes the database session. `/health` is public, while `/metrics` and `/predict` require a valid session. For HTTPS deployments, set `KESTREL_AUTH_COOKIE_SECURE=1`.

This is a local prototype, not a complete production identity system: there is no email verification, password recovery, login rate limiting, or role-based access control. Accounts currently have the same access. Add those controls and deploy behind HTTPS before exposing it beyond a trusted local environment.

## Dataset and model choices

The labelled set has 10,822 requests, 10,822 matching resolution records, and no missing values or duplicate rows/IDs. The unlabelled set has 2,178 later CRM requests. Two renamed queues are mapped to the seven stable names. Repeated request wording is retained; request identifiers and timestamps are excluded as leakage-prone features. Old Zoho rows are excluded from the fitted model because the brief flags text corruption and unconverted event times.

The selected model is character TF-IDF (2–5 grams) plus request text, product family, channel, and warranty status, trained with LinearSVC. It was compared with word TF-IDF + Logistic Regression, word TF-IDF + Multinomial Naive Bayes, and a text-plus-categorical Logistic Regression hybrid. The SVM margin is a relative decision margin, **not a probability**. Low margins and explicit policy conflicts trigger a human-review recommendation; the model does not silently replace its historical-label prediction with a hardcoded team.

Product model and purchase date are not present in the supplied intake schema and are not requested by the UI. Warranty and Shield are represented by `warranty_status`.

## Clean-machine setup

Requires Python 3.10+ and Node.js 20+. Supply the authorized CSV pack under `data/` before startup (or configure `KESTREL_DATA_DIR` to point to it). Then open two PowerShell terminals from the project root.

### Terminal 1: install, prepare data outputs, and run API

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python eda.py
python evaluate.py
python benchmark_models.py
python make_predictions.py
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

### Terminal 2: install and run frontend

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open <http://127.0.0.1:5173>. If running outside Vite, the API is at <http://127.0.0.1:8000>; FastAPI's local docs are at `/docs`.

### Example API calls

PowerShell health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Create an account first (or sign in through the frontend):

```powershell
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$account = @{
  display_name = "Desk User"
  email = "desk-user@example.test"
  password = "Replace-with-a-long-local-password"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/auth/signup -Method Post -ContentType "application/json" -Body $account -WebSession $session
```

PowerShell prediction with that authenticated session:

```powershell
$body = @{
  request_text = "Water purifier leaking water from bottom"
  product_family = "Water Purifier"
  channel = "chat"
  warranty_status = "in_warranty"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post -ContentType "application/json" -Body $body -WebSession $session
```

The response contains `team`, a relative decision margin and tier, `review_recommended`, and human-readable reasons. Unknown fields or invalid request text return a structured 422 error. API logs include path/status and predicted team/review flag, not raw request text.

## Evaluation, output, and tests

```powershell
python eda.py
python evaluate.py
python benchmark_models.py
python make_predictions.py
python -m pytest -q
Set-Location frontend
npm run build
```

`predictions.csv` uses exactly `request_id,team`, preserves test order, and contains only the seven canonical names. EDA plots, selected-model confusion matrix, model comparison, error examples, and validation details are generated under `reports/`. Validation is chronological: fit on CRM before April 2026; hold out CRM April–June 2026. Accuracy is the requested label-match metric; macro/weighted F1 and per-team results supplement it. Do not interpret this historic holdout as a hidden-test result or operational routing audit.

## Known limitations and next steps

- Labels reproduce a vendor bot's first destination, not a human-audited intended route.
- Recent first-to-final-team differences and transfers are substantial; the transfer-cost calculation is a context estimate, not model-attributable savings.
- Validation is one quarter and may not represent July–September requests or future mix/policy changes.
- The decision margin is not calibrated; the review threshold needs prospective testing.
- The explanation surfaces policy responsibilities and cues; it is not a faithful per-feature model explanation.
- Hosting, monitoring, maintenance, and review labor have not been priced. The ₹3.2 lakh licence is gross cost at stake, not guaranteed net savings.

Run a controlled shadow pilot with desk-audited intended routes, final teams, transfers, recontacts, human overrides, and full monthly operating costs. Keep the existing bot until the pilot supports a safe and financially positive decision.
