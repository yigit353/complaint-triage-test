# Data

## Source
- CFPB Consumer Complaint Database. The CFPB public search API, CSV export and bulk file (queried 2026-12-13) no longer include the consumer narrative, and the API ignores `has_narrative`.
- Narratives come from the Hugging Face mirror `vivekkopthsd/cfpb-consumer-complaints`, revision `280afed1c919ffc14802e0771b895da323b86a48`, file `complaints.csv.zip` (the bulk CSV as published by the CFPB). Licence: CC0-1.0 (US federal government work). Mirror range: 2011-12-01 to 2026-08-11, 17,021,062 rows, 3,835,352 with a narrative.
- Download kept in `data/mirror/` (not in git). It is read as data only, with `python3 -I`.
- These texts may be in model training data. The rewrite and the planted values reduce the risk but do not remove it.

## Filters (`fetch_cfpb.py` -> `cfpb_raw.jsonl`, not in git)
- Narrative present, 400 to 4000 characters, received 2025-01-01 to 2025-12-31. 2025 is the latest full year with enough monetary-relief narratives in all 8 groups (2026 has only 3 for credit reporting and 5 for student loans; narratives end in July 2026).
- Product groups (route gold). Everything else is dropped (payday or personal loan, prepaid card, debt or credit management):

| CFPB product | group |
|---|---|
| Credit reporting or other personal consumer reports | credit_reporting |
| Debt collection | debt_collection |
| Credit card | credit_card |
| Checking or savings account | checking_savings |
| Mortgage | mortgage |
| Student loan | student_loan |
| Vehicle loan or lease | vehicle_loan |
| Money transfer, virtual currency, or money service | money_transfer |

- 2025 rows kept: 844,363.

## Sample (`sample.py` -> `sample.jsonl`)
200 rows, `random.Random(13)`, 25 per group, 100 relief (`Closed with monetary relief`) and 100 other closed responses. 13 relief in the first four groups (alphabetical), 12 in the rest.

## Emails (`synth.py` -> `emails.jsonl`)
Claude Sonnet (`claude -p --model sonnet`) rewrites each real narrative as a customer email. Code plants name, amount, incident date and account last 4 first (seeded on the complaint id). A row passes only if the email holds all planted values, the company name, the state name, and none of the CFPB label words. One retry, then the row is dropped (`synth_drops.jsonl`).

Rows kept: 176 of 200 (92 relief, 84 other).

| group | relief | other |
|---|---|---|
| checking_savings | 12 | 9 |
| credit_card | 12 | 12 |
| credit_reporting | 12 | 7 |
| debt_collection | 13 | 10 |
| money_transfer | 12 | 12 |
| mortgage | 12 | 13 |
| student_loan | 12 | 13 |
| vehicle_loan | 7 | 8 |

Drops (24), by the reason of the second try: last4 not exactly once 10, a label word in the email 7, amount missing 4, date missing 2, company name missing 1.

`gold.company` is the form of the company name that appears in the email, in lower case. `gold.customer_name` is stored too.
