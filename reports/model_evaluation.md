# Model comparison and error analysis

## Validation protocol

- Fit: CRM requests before 2026-04-01 (n=4,367).
- Holdout: CRM requests from 2026-04-01 onward (n=2,135, through 2026-06-30).
- Target is the initial bot queue, normalized to the seven stable team names.
- All model preprocessing is fitted on the earlier partition only. No request ID, timestamp, source, resolution outcome, or final team is a feature.
- Exact-match accuracy reflects the client's label-agreement criterion. Macro-F1 and weighted-F1 provide class-aware context; they do not establish true routing quality.

## Candidate models

| Model | Accuracy | Macro-F1 | Weighted-F1 |
|---|---:|---:|---:|
| Word TF-IDF + Logistic Regression | 93.40% | 93.44% | 93.38% |
| Word TF-IDF + Multinomial Naive Bayes | 90.35% | 90.48% | 90.26% |
| Hybrid char TF-IDF + metadata + Logistic Regression | 95.46% | 95.28% | 95.46% |
| Selected char TF-IDF + metadata + LinearSVC | 95.69% | 95.48% | 95.70% |

The selected model is character TF-IDF (2–5 grams) plus product/channel/warranty context with LinearSVC. It is local, compact, and avoids a paid API. The structured hybrid is a distinct Logistic Regression baseline. No class weighting was needed for the observed support sizes; per-team results are shown below.

![Confusion matrix](confusion_matrix.png)

## Selected model per-team metrics

| Team | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Installations | 95.28% | 96.52% | 95.90% | 230 |
| Repairs | 98.32% | 94.81% | 96.53% | 617 |
| Consumables | 93.38% | 94.04% | 93.71% | 285 |
| Billing | 95.03% | 98.19% | 96.58% | 331 |
| Returns & Replacement | 95.63% | 95.63% | 95.63% | 252 |
| Warranty Claims | 93.14% | 95.48% | 94.29% | 199 |
| Product Advice | 95.50% | 95.93% | 95.71% | 221 |

## Example holdout errors

1. **Actual:** Repairs → **predicted:** Consumables. “water purifier leaking water from bottom reg no [reference] purifier not working”
2. **Actual:** Installations → **predicted:** Billing. “sir invoice not received for induction cooktop, installation slot for induction cooktop not confirmed reg no [reference]”
3. **Actual:** Warranty Claims → **predicted:** Consumables. “hi, order candle and membrane for machine pls call back”
4. **Actual:** Consumables → **predicted:** Warranty Claims. “hello team, need warranty certificate water purifier, water purifier not turning on asap”
5. **Actual:** Consumables → **predicted:** Repairs. “urgent: issue with machine order [reference] thanks”
6. **Actual:** Repairs → **predicted:** Warranty Claims. “sir warranty claim for water purifier bought 9 months ago, water purifier making loud noise reg no [reference]”
7. **Actual:** Consumables → **predicted:** Billing. “hi, service request for water purifier i paid extra for this pls call back”
8. **Actual:** Warranty Claims → **predicted:** Consumables. “filter change reminder for purifier”
9. **Actual:** Repairs → **predicted:** Billing. “urgent: service request for mixer grinder payment done”
10. **Actual:** Consumables → **predicted:** Installations. “hi, air fryer delivered but not installed yet, filter change reminder for air fryer”
11. **Actual:** Installations → **predicted:** Consumables. “good morning, consumable pack for water purifier price, wrong model of water purifier delivered kindly resolve”
12. **Actual:** Repairs → **predicted:** Consumables. “namaste, need replacement filter for room heater, issue with room heater order [reference] very disappointed”

Common error themes are overlapping repair/consumable/warranty language and cases where the same product terms appear in different intents. Several false routes can still carry a high historical-label score because the model is trained to imitate initial queue labels. The API therefore flags clear policy conflicts and low decision margins for review.

The held-out final-team/transfer analysis is reported separately in `../validation_report.md`. No hidden test labels are available, and no hidden score is claimed.
