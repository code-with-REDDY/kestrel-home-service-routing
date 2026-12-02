# Kestrel Home service-request routing

Offline, seven-queue text classifier with a local web screen and a one-record JSON API. It uses no paid model API. The model is trained locally from the included CRM training rows when the app starts.

## Important data-handling restriction

The supplied Operations Policy v4.1 says customer and operational data must not be published to public repositories or shared beyond the engagement team. The local `data/` folder and generated `predictions.csv` are covered by that restriction. **Do not make this repository public or push the data to GitHub/Drive.** Use an engagement-approved private location and obtain approval before sharing.

## Run on a clean machine

Requires Python 3.10+ and package installation access. From this folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. No API key, network model call, or separate model download is needed. The first start trains from `data/train.csv`; the screen posts one request to `POST /api/predict`.

The JSON endpoint accepts `request_text` (required) and optional `request_id`, `created_at_ist`, `channel`, `product_family`, `warranty_status`, and `source`. It returns one of the seven stable team names, a relative SVM decision margin (not a probability), a review recommendation, and concise policy/request reasons. Low margins and a mismatch between the predicted team and a clear policy fault/payment cue trigger review. Bad input returns a JSON error with a 4xx status.

## Deliverables and checks

```powershell
python make_predictions.py
python evaluate.py
python -m pytest
```

`predictions.csv` has exactly `request_id,team` and one row per supplied test request. `validation_report.md` and `validation_metrics.json` record the time-ordered validation, class metrics, review coverage, and limitations.

## Model and evaluation choices

- Train on CRM rows only; the most recent unlabelled set is CRM, while older Zoho text and unconverted event timestamps have known migration issues.
- Normalize the two renamed queues to the seven stable names in `teams.csv`.
- Use character TF-IDF (2–5 grams) and a linear SVM over the request text plus product, channel, and warranty status. Do not feed date, source, request ID, or resolution log into the classifier.
- The target is `team_label`, which the email thread identifies as the bot's initial queue. The final team in the resolution log is not substituted: it is a separate outcome, and a transfer can follow agent triage.
- A low validation decision margin triggers a review flag. The margin is not a calibrated probability.

The expected score is an estimate based on one chronological CRM holdout, not a guarantee. Agreement with the old bot does not establish a correct first route: the recent validation cohort has substantial first-to-final-team movement. Use shadow mode and measure transfer rate, recontacts, and actual service costs before disabling the vendor bot.
