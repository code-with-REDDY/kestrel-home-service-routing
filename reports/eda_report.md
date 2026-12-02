# Exploratory data analysis

## Dataset shape and quality

- Labelled requests: **10,822**; unlabelled requests: **2,178**; resolution rows: **10,822**.
- Labelled date range: 2025-04-01 00:31 to 2026-06-30 23:33 IST; test date range: 2026-07-01 00:31:00 to 2026-09-30 23:00:00 IST.
- Exact duplicate training rows: **0**; duplicate request IDs: **0**; rows with repeated request text: **1,262** (repeated template wording is retained).
- Median request-text length: **55 characters**; 95th percentile: **89 characters**.
- Training missing values: **none**.
- Resolution log joins one-to-one to all training request IDs; it contains the initial team, final team, transfer count, and close time.

## Routing labels and input mix

Two renamed teams are mapped to their stable names: Installs & Demo → Installations and Filters & Consumables → Consumables. The target is the vendor bot's initial queue (`team_label`), not the final closing team.

![Training label counts](figures/team_distribution.png)

![Monthly queue volume](figures/monthly_queue_volume.png)

### Initial queue by canonical team

| Value | Rows |
|---|---:|
| Installations | 1,185 |
| Repairs | 3,129 |
| Consumables | 1,458 |
| Billing | 1,656 |
| Returns & Replacement | 1,174 |
| Warranty Claims | 1,040 |
| Product Advice | 1,180 |

### Channel

| Value | Rows |
|---|---:|
| chat | 3,337 |
| whatsapp | 3,230 |
| ivr | 3,141 |
| email | 1,114 |

### Product family

| Value | Rows |
|---|---:|
| Water Purifier | 2,190 |
| Air Fryer | 1,927 |
| Mixer Grinder | 1,611 |
| Induction Cooktop | 1,470 |
| Room Heater | 1,294 |
| Ceiling Fan | 1,290 |
| Robot Vacuum | 1,040 |

### Warranty status

| Value | Rows |
|---|---:|
| in_warranty | 5,887 |
| out_of_warranty | 2,728 |
| shield | 2,207 |

### Source system

| Value | Rows |
|---|---:|
| crm | 6,502 |
| legacy_zoho | 4,320 |

## Operational and leakage notes

- In CRM rows from April–June 2026, first and final teams differ for **498/2,135 (23.33%)** requests. This outcome is reported as operational context only, not treated as the target.
- In that same recent group, **534/2,135 (25.01%)** requests have at least one recorded transfer.
- Request IDs, timestamps, source system, and resolution outcomes are excluded from model features. Request IDs and dates are strongly tied to export order; source and resolution fields would not be available in the same form at new-request intake.
- The test set contains CRM records from July–September 2026; validation therefore uses a chronological CRM holdout rather than a random split. Legacy Zoho records are not used to fit the production classifier due to the documented text and event-time migration issues.
- Repeated message text is common (likely recurring templates); exact row and request-ID duplicates are not observed. Deduplicating text would discard legitimate repeated requests and distort the routing distribution.
- Billing is appropriate only when the payment itself is the problem. A mention of payment alone is not sufficient. Consumables cover replacement parts, not product faults. The model exposes policy conflicts for human review rather than silently overriding its learned label.
- The transfer cost proxy and all source data are internal. Operations Policy v4.1 prohibits public sharing of customer/operational records; generated reports and predictions stay local.
