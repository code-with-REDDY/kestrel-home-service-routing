# Submission form — prepared answers

**What did you build, and what business outcome does it move? State the number and the money.**  
An offline, seven-team text router with a one-request JSON endpoint, a web screen, a review flag, and a complete `predictions.csv`. On a chronological held-out CRM period it matched the bot's initial queue on 95.7%. The potential gross licence amount at stake is ₹3.2 lakh/year (₹26,667/month); the local model has no paid API/model fee. The same quarter recorded 772 transfer events, a ₹2.35 lakh handling-cost proxy at policy rates, but I do not attribute any of that as model savings. Internal hosting and support are unpriced.

**What score do you expect `predictions.csv` to get on the hidden outcomes, on which metric, and why that metric? Say how you estimated it.**  
Point estimate: **94% exact-match accuracy** on hidden initial-queue labels, with substantial uncertainty. Metric: exact-match accuracy because the ask is a 90% label-match bar; also track macro-F1 to ensure small teams count. Estimate: 2,135 CRM requests from April–June 2026 were held out chronologically after 4,367 earlier CRM requests; accuracy was 95.69% and macro-F1 95.48%. I discount the holdout result for quarter-to-quarter drift and the hidden label process. This estimates agreement with historical `team_label`, not audited routing quality.

**How do you know it works? Sample size, how you checked, error rate, and the kind of case it gets wrong.**  
Chronological holdout: n=2,135, 92 mismatches (4.31% error), 95.69% accuracy; macro-F1 95.48%. The model was fit only on earlier CRM rows, labels for the two renamed teams were normalized, and the held-out quarter's labels were not used for fitting. The report includes per-team scores and common confusion pairs. Typical errors are overlapping intents—especially fault/service requests confused with Billing, Consumables, or Warranty Claims. There is also a focused unit/API test suite. About one in four held-out requests has a recorded transfer, so label accuracy does not establish a correct initial route.

**Did you change, narrow, or push back on the client's ask? What, when, and why?**  
Yes. I kept the requested target (`team_label`) but pushed back on turning the bot off solely because the model matches it. The email says that label is the bot's first queue; policy and the resolution log show meaningful downstream transfers. Recommend shadow mode and audited outcomes before replacement. Stable seven-team names are used in output despite two dated renamed labels in CRM.

**What is wrong with what you are handing us? Be specific.**  
The hidden score is unknown; validation is one historical CRM quarter and may overstate performance on July–September requests. The target is bot agreement, not intended route or customer outcome. The SVM margin is not a probability. The explanation is policy/team responsibility plus surfaced text cues, not a faithful per-feature model explanation. The holdout-derived review threshold needs prospective validation. Hosting and human-review costs have not been priced. The supplied data policy forbids public sharing, so I have not published this repo or data.

**What did you deliberately leave out, and why that rather than something else?**  
No paid LLM/API, no timestamp/source/request-ID features, no old Zoho rows in training, and no resolution-log target leakage. Test requests are CRM and the policy warns of Zoho text/timestamp migration issues. A deterministic local classifier is cheaper and reproducible; timestamps/source risk shortcut learning. I left out automatic escalation/abstention as a destination because the submission requires one of seven teams per row; the service instead flags low-margin records for review.

**Anything you built or found that nobody asked for?**  
A review flag based on the SVM margin and a clear Billing caution when a message merely says “paid”; a time-ordered evaluation report; the evidence that first-to-final destination disagrees on about 23.3% of the recent holdout.

**What did you use AI for? Which tools and models, where they helped, where they wasted your time, what you threw away. Link your three-minute screen recording here.**  
Copilot SDK in VS Code (the model name is not exposed to me in this session) helped inspect the brief/data and implement the local service, evaluation, and documentation. No external model API was used in the product; no separately purchased API usage is known (Copilot seat/token charges are not visible to me). I compared word-only, character-only, and text-plus-metadata TF-IDF linear SVMs; the character model with product/channel/warranty fields gave the best chronological holdout result. No screen recording has been captured and no public Drive link is available; record the local screen walkthrough before submitting rather than claim a link that does not exist.

**Your Public Google Drive Link**  
Not available. No recording uploaded. Do not upload this client dataset or predictions to public Drive; policy v4.1 prohibits public sharing.

**Someone picks this up on Monday and you are unreachable. The three things they need to know.**  
1. This predicts the bot's first queue, not the audited intended team; shadow it and preserve the vendor bot until outcome evidence is reviewed.  
2. Start locally with the README; model/API is offline and no paid API key is needed. Do not publish `data/` or `predictions.csv`.  
3. The current score is a historic estimate. Review borderline requests and measure final team, transfers, recontacts, overrides, and full monthly operating cost.

**Honest hours spent. One number.**  
0.24 hours (assistant build and validation time estimated from this session; human review/recording time not included).

**Github Repo Link (Public)**  
Not provided. Policy v4.1 prohibits publishing this operational data. Host privately in an approved engagement location or obtain written data-handling approval and prepare a sanitized public code-only repo.
