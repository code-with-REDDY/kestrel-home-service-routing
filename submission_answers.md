# Submission answers

## What did you build, and what business outcome does it move? State the number and money.

A local seven-team router with FastAPI (`GET /health`, `GET /metrics`, `POST /predict`), a React dashboard, evaluation evidence, and a complete root `predictions.csv`. On a chronological historical CRM holdout it matched the bot's initial labels at 95.69%. The vendor licence is ₹3.2 lakh/year (₹26,667/month gross). The model has no paid API/model fee, but internal hosting, monitoring, maintenance, and review labor are not priced. The held-out quarter recorded 772 transfer events, a ₹2.35 lakh transfer-handling-cost proxy; no amount is claimed as model-attributable savings.

## What score do you expect `predictions.csv` to get on the hidden outcomes, on which metric, and why? How did you estimate it?

Point estimate: **94% exact-match accuracy** if hidden outcomes represent the initial bot queue. Exact match is the stated 90% agreement bar; macro-F1 is also reported so performance across smaller teams is visible. This estimate discounts a 95.69% / 95.48% macro-F1 chronological holdout (n=2,135, April–June 2026) after fitting on 4,367 earlier CRM rows. Hidden labels are unavailable, so this is not a claimed test score. If the evaluator instead scores audited intended routes, this target is misaligned and the estimate does not apply.

## How do you know it works? Sample size, checks, error rate, and error types.

On the time-ordered CRM holdout, 2,043/2,135 labels matched (92 errors; 4.31% error), macro-F1 95.48%. Four candidate models were evaluated on the same split; the selected character TF-IDF + metadata LinearSVC had 95.69% accuracy. Automated tests cover preprocessing, aliases, policy review flags, health/metrics/predict endpoints, invalid inputs, and submission format. The most common confusions involve Repairs, Consumables, and Billing; overlapping service/warranty/parts wording is difficult. This measures bot-label agreement, not audited routing quality.

## Did you change, narrow, or push back on the client's ask? What, when, and why?

I kept `team_label` as the prediction target to answer the stated score request, but recommend against retiring the bot on that score alone. The export says labels are the bot's initial queue; recent first-to-final-team differences are 23.33%, and 25.01% of requests had a recorded transfer. Run a shadow pilot and audit intended destinations first.

## What is wrong with what you are handing us?

The hidden score is unknown; validation is one historic quarter. The target is bot agreement, not intended route. SVM margins are not calibrated probabilities. Explanations surface team responsibilities and policy cues but are not faithful model attributions. The review threshold needs prospective testing. Hosting/support/review costs are unpriced. Operations Policy v4.1 prohibits public sharing of the provided records and operational predictions, so a public GitHub/Drive submission is not supplied.

## What did you deliberately leave out, and why?

No paid LLM/API, no IDs/timestamps/source/resolution outcomes as features, no old Zoho rows in the selected fit, and no fabricated product-model or purchase-date fields (they are absent from the source schema). We did not silently override model outputs with hardcoded routing rules; clear policy conflicts instead recommend review. A structured Logistic Regression hybrid was benchmarked, but the simpler selected LinearSVC performed slightly better on this holdout.

## Anything built or found that nobody asked for?

The dashboard labels historical metrics as non-live, shows the first-to-final-team discrepancy and handling-cost proxy, and keeps session history transient without storing request text. The API returns policy-conflict review reasons. EDA and model-comparison reports include charts, class metrics, confusion matrix, and scrubbed error examples.

## What AI tools and models did you use? Where did they help, waste time, and what was discarded?

Copilot SDK in VS Code assisted with data inspection, implementation, and documentation; the exact assistant model name is not exposed to me. No external model API is used in the product. No separately purchased model-API cost is known; Copilot seat/token charges are not visible to me. We compared word-TF-IDF Logistic Regression, word-TF-IDF Multinomial Naive Bayes, a text-plus-categorical Logistic Regression hybrid, and character-TF-IDF LinearSVC; selected the latter based on the time holdout. The test target is historical labels, not hidden outcomes.

## Screen recording link

[Add a private, approved link after recording the actual application. No recording has been captured yet.]

## Public Google Drive link

[Do not upload this client dataset or predictions publicly. Provide an approved private link only if authorized.]

## Three things a Monday handoff needs to know

1. The model predicts the bot's initial queue; shadow and audit intended routes before changing operations.
2. Provide approved source CSVs locally, then follow README commands; the API/model require no paid key.
3. Measure final team, transfers, recontacts, human review, and full operating cost; do not publish source data or predictions.

## Honest hours spent

[Enter your actual hours; do not use assistant runtime as a substitute.]

## GitHub repository link (public)

[Not supplied: Operations Policy v4.1 prohibits publishing the provided operational data. Obtain approval and create a sanitized code-only public repository if required.]
