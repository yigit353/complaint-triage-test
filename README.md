# Complaint triage: small decision models against an LLM

A support inbox has three steps: route the email to a team, decide how serious it is, and pull out the facts. Vendors say that small one-pass models now do the first two steps and the extraction for a fraction of an LLM's cost. This repository tests that claim on 176 consumer complaints, with answers that come from real outcomes.

The plan was fixed before the first run. It is in [PLAN.md](PLAN.md).

## The task

Each email gets two decisions and one extraction:

| Step | Question | Where the right answer comes from |
|---|---|---|
| Route | Which of 8 teams handles it (credit reporting, debt collection, credit card, checking or savings, mortgage, student loan, vehicle loan, money transfer)? | The CFPB product of the real complaint |
| Money back | Will the company most likely give the customer money back? | The real company response: "Closed with monetary relief" or not |
| Extract | Company, amount in dispute, incident date, last 4 digits of the account, state | Values that code planted in the email before the run |

## The data

- Source: real 2025 complaints from the CFPB Consumer Complaint Database (CC0). The CFPB public files no longer include the complaint text (checked 2026-12-13), so the text comes from a mirror of the bulk file on Hugging Face. Details are in [data/README.md](data/README.md).
- Sample: 200 complaints, 25 per team, half closed with monetary relief.
- Rewrite: Claude Sonnet rewrote each real story as a new customer email. It kept the story, filled the redactions with planted values (a fake name, an amount, a date, the last 4 digits) and did not use the CFPB label words. An email that did not hold every planted value was dropped. 176 emails were kept (92 money back, 84 not).
- The stories are real, so they may be in some model's training data. The rewrite and the planted values lower that risk but do not remove it.

## The setups

| Setup | Kind | Host | Price, USD per million input tokens |
|---|---|---|---|
| Claude Haiku | LLM, the baseline for both steps | Claude Code CLI, bare (no tools, short system prompt) | CLI-reported cost |
| Jev 1.13.0 | Decision model, closed (TypeSafe AI) | api.typesafe.ai | 0.042 |
| Clef, Clef-2, Clef-omni, Clef-flash | Decision models, open weights (Cloudflare) | Workers AI | 0.24, 0.24, 0.15, 0.038 |
| Clairic, Clairic-flash | Extraction models (Cloudflare) | Workers AI | 0.24, 0.10 |

Every decision setup got the same two questions in one request. Only the email text went into a request.

## Results

Full tables with 95% bootstrap intervals: [results/summary.md](results/summary.md).

### Decisions

| Setup | Route accuracy | Money back, ranking (AUC) | Median time per email | USD per 1,000 emails |
|---|---|---|---|---|
| Jev 1.13.0 (3 runs) | 0.858, 0.858, 0.858 | 0.752, 0.756, 0.753 | 0.22 s | 0.044 |
| Claude Haiku (3 runs) | 0.852, 0.858, 0.852 | 0.749, 0.733, 0.709 | 1.4 s (API time) | 0.40 |
| Clef-2 (1 run) | 0.852 | 0.718 | 0.22 s | 0.22 |
| Clef-omni (1 run) | 0.812 | 0.703 | 0.21 s | 0.13 |
| Clef (1 run) | 0.858 | 0.688 | 0.25 s | 0.22 |
| Clef-flash (1 run) | 0.864 | 0.683 | 0.23 s | 0.034 |

### Extraction

| Setup | All 5 fields right | Amount right | Median time per email | USD per 1,000 emails |
|---|---|---|---|---|
| Claude Haiku (3 runs) | 0.881, 0.864, 0.858 | 0.932, 0.920, 0.915 | 1.3 s (API time) | 0.34 |
| Clairic (1 run) | 0.824 | 0.881 | 1.1 s | 0.62 |
| Clairic-flash (1 run) | 0.705 | 0.756 | 0.95 s | 0.28 |

## What we read from it

1. For the decisions, Jev ranked the money-back cases as well as the LLM, at about a ninth of the cost and about 6 times faster. Its three runs moved by 0.004 AUC. The LLM's three runs moved by 0.040.
2. All setups route about 85% of emails right. The misses are complaints that fit two teams, such as a card charge disputed on a checking account.
3. For extraction, the LLM beat Clairic on accuracy and on cost. Clairic reads the email in several passes and bills each pass, so it used twice the LLM's tokens at a higher price per token.
4. Almost every extraction error is the amount. In some emails the amount is truly ambiguous (a charge taken twice). In others Clairic returned no value although the email holds one dollar amount.
5. The vendor numbers (TypeSafe: 193.6 times faster and 444.6 times cheaper than an LLM) compare against a large reasoning model. Against a small LLM on this task, we measured about 6 times faster and 9 times cheaper.

## Limits

- 176 emails. Most differences between the Clef models are inside the 95% intervals.
- Jev and Haiku ran 3 times. The Cloudflare models ran once: the free daily allowance of Workers AI covered one run.
- Haiku latency is the API time that the Claude Code CLI reports, not a direct API call.
- The money-back cut is set from the known split of the set (92 of 176), not fitted on labels. AUC needs no cut.
- The company name counts as right when one name starts with the other ("Bank of America, National Association" and "Bank of America").

## Run it

```bash
# keys: TYPESAFE_API_KEY, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID in .env
python3 run.py --setup jev --task decide
python3 run.py --setup clairic --task extract
python3 run.py --setup jev --task decide --rep 2   # a repeat run goes to runs/rep2/
python3 score.py                                  # writes results/summary.md
python3 score.py --selftest
```

Python 3 standard library only. The Claude baseline needs the `claude` CLI.

## Licence

Code: MIT. Data: CFPB complaints are a US government work (CC0). The rewritten emails and planted values are released under CC0.
