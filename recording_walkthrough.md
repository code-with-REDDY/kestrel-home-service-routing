# Three-minute screen-recording walkthrough

No recording has been made yet. Use this as a short live-demo checklist; do not show or upload client CSV contents publicly.

- **0:00–0:25 — What I tried:** Show the README model choice and the validation report. Explain the bot-label vs final-team distinction.
- **0:25–0:55 — What I changed:** Show `predictions.csv` header/count and explain stable team-name normalization; show the policy-conflict review flag in `routing_model.py`.
- **0:55–1:35 — What I threw away:** Show the validation comparison in `validation_report.md`: word-only and character-only experiments are summarized in the submission form; explain that the final model uses character n-grams plus product/channel/warranty, not date/source.
- **1:35–2:30 — Working product:** Start `python app.py`, open `http://127.0.0.1:5000`, submit the default purifier-leak example, and show why the model flags its label/policy conflict for review.
- **2:30–3:00 — Decision:** Show the memo's 95.7% label match, ₹3.2 lakh gross licence amount, transfer caveat, and next-week shadow recommendation. Close by stating no public recording or public repo is supplied because policy prohibits public sharing.
