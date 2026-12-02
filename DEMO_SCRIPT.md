# Three-minute application walkthrough

Record a live screen capture of the running local app. No slides. Do not display customer CSVs, request IDs, or publish this recording publicly without approval.

### 0:00–0:25 — Business problem

Open the dashboard. Explain the ₹3.2 lakh/year bot licence and that the classifier is evaluated against the bot's initial team label, not a human-audited intended route.

### 0:25–0:55 — What I evaluated

Show `reports/model_evaluation.md`: word TF-IDF Logistic Regression, Multinomial Naive Bayes, text+categorical Logistic Regression, and selected character TF-IDF LinearSVC. Show the chronological split and confusion matrix. State exact-match accuracy, macro-F1, sample size, and that hidden outcomes are unknown.

### 0:55–1:25 — What I changed and discarded

Explain that request IDs, timestamps, old Zoho rows, and resolution outcomes were excluded as features. Keep the final model small and local; no paid API. Use the EDA report to show renamed queues and repeated text templates.

### 1:25–2:20 — Working application

In the New Request screen, use the prefilled purifier leak example and click **Get recommendation**. Show the predicted historical label, non-probability decision margin, the Repairs policy conflict, and review warning. Explain that the model does not silently replace its learned label with a rule.

### 2:20–2:45 — Dashboard and business value

Return to Overview. Point out that accuracy and auto-route coverage are historical estimates, not live traffic. Show the first-to-final-team difference, transfer-cost proxy, and licence amount; do not claim model-attributable savings.

### 2:45–3:00 — Recommendation

Recommend a four-week shadow pilot with desk-audited intended routes, final teams, transfers, recontacts, review workload, and complete operating costs before canceling the existing bot.
