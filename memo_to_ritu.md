# Decision memo

**To:** Ritu Deshpande, Head of D2C Operations  
**Subject:** Kestrel service routing — bot replacement decision

## Decision

Do not switch the vendor bot off next week based only on label accuracy. The offline model clears the requested label-match bar in a recent time holdout, but that is a test of whether it imitates the bot's first queue—not whether customers reach the right team first.

## The number and the rupees

On 2,135 CRM requests held out from April–June 2026, the model matched the initial bot queue on **95.7%** (2,043/2,135); macro-F1 was **95.5%**. That is above the requested 90% threshold, but it is one contiguous historic period and not an independent routing-quality audit.

The licence under discussion costs **₹3.2 lakh/year** (₹26,667/month). This local model makes no paid API calls and has no model subscription fee; incremental hosting, support, and maintenance costs have not been priced. Therefore ₹3.2 lakh is the maximum gross licence cost at stake, not a proven net saving.

The recent held-out resolution log shows the final team differed from the first team on about **23.3%** of requests; about **25.0%** had at least one recorded transfer. Policy values a transfer at ₹305 plus an average ₹260 extra customer contact for a misroute. Those figures show why first-label agreement is an inadequate proxy, but they must not be multiplied into a claimed saving: we have not established which transfers the model would prevent or whether a label mismatch is a costly misroute.

The 2,135-request quarter contains 772 transfer events. At ₹305 each, that is a **₹2.35 lakh handling-cost proxy** for the quarter, before any customer-contact cost. It is not a forecast of savings from this model.

## Next week

1. Run this in **shadow mode** beside the live bot; do not auto-route or cancel the contract yet.
2. Log model route, bot first route, final team, transfers, recontacts, channel, and human override. Have the service desk audit a stratified sample, including Billing mentions of “paid,” purifier consumables, faults, and low-margin requests.
3. Agree a 4-week go/no-go scorecard with Finance and the Service Desk: exact first-route accuracy against audited intended team, transfer and recontact rates, review workload, and fully loaded monthly run cost. Then negotiate a short extension or exit only if the audited operational and financial case holds.

The screen flags low-margin records for review, but this alone is not a substitute for an audited pilot. Two renamed queues are normalized to the stable names; update the mapping if the CRM destination names are required in production.
