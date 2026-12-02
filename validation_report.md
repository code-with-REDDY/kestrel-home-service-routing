# Validation evidence

## Protocol

- Source: 10,822 labelled requests; CRM rows only for this check.
- Time-ordered split: fit on CRM requests before 2026-04-01; validate on all CRM requests from 2026-04-01 onward.
- Fit rows: 4,367; held-out rows: 2,135 (2026-04-01 to 2026-06-30).
- Target: `team_label`, normalized to the seven stable team names; this measures agreement with the bot's initial queue, not operational correctness.
- Metrics: exact-match accuracy is the client's stated 90% criterion; macro-F1 checks that small queues are not hidden by the largest class.
- Word-only, character-only, and metadata-augmented models were compared on the same split; the selected model uses character n-grams plus product, channel, and warranty status.

## Results

- Exact-match accuracy: **95.69%** (2,043/2,135); 92 mismatches.
- Macro-F1: **95.48%**.
- At the review margin threshold of 0.35, with policy conflicts also sent to review: auto-route coverage **89.32%** and exact-match accuracy among auto-routed requests **97.85%**; 156 requests triggered the explicit fault/Billing policy guard.
- Decision margins are not calibrated probabilities.

## Model comparisons on this same holdout

| Model input/features | Accuracy | Macro-F1 |
|---|---:|---:|
| Word n-grams, message only | 93.35% | 93.38% |
| Character n-grams, message only | 94.75% | 94.67% |
| Word n-grams, plus metadata | 94.24% | 94.16% |
| Character n-grams, plus metadata | 95.69% | 95.48% |

## Operational context (not a model-savings estimate)

- First and final team differ on 498/2135 requests (23.33%).
- 534/2135 requests have at least one transfer (25.01%); the log records 772 transfer events.
- At the policy's ₹305 per transfer, that is ₹235,460 in handling-cost proxy for this quarter, before customer-contact cost. No portion is claimed as avoidable by this model.

## Per-team results

| Team | Precision | Recall | F1 | Held-out rows |
|---|---:|---:|---:|---:|
| Installations | 95.28% | 96.52% | 95.90% | 230 |
| Repairs | 98.32% | 94.81% | 96.53% | 617 |
| Consumables | 93.38% | 94.04% | 93.71% | 285 |
| Billing | 95.03% | 98.19% | 96.58% | 331 |
| Returns & Replacement | 95.63% | 95.63% | 95.63% | 252 |
| Warranty Claims | 93.14% | 95.48% | 94.29% | 199 |
| Product Advice | 95.50% | 95.93% | 95.71% | 221 |

## Most common error pairs

| Actual bot queue | Predicted queue | Count |
|---|---|---:|
| Repairs | Consumables | 10 |
| Repairs | Billing | 10 |
| Consumables | Warranty Claims | 4 |
| Consumables | Repairs | 4 |
| Repairs | Warranty Claims | 4 |
| Repairs | Product Advice | 4 |
| Consumables | Billing | 3 |
| Consumables | Installations | 3 |

## Known limitations

- This is one recent, contiguous validation period from the same CRM label process, not a randomized sample or an independent operational audit.
- The benchmark target is the vendor bot's first team. In the recent validation period, the resolution log shows the final team differed from the initial team for about one request in four. Therefore this score does not establish fewer transfers, lower costs, or safe autonomous routing.
- Validation is for requests through June 2026; the unlabelled set runs July-September 2026. A future change in policy, labels, or request mix can reduce accuracy.
- The training data is internal operational data and must not be uploaded to a public repository.
