# Complaint triage: System 1 models vs an LLM

Fixed before any run (2026-12-13). Question: on a support inbox, can System 1 models do the decision and the extraction steps that an LLM does now, and at what accuracy, latency and cost?

## Data
- Source: CFPB Consumer Complaint Database (public), complaints with a consumer narrative (see the update below for the source and year).
- 2026-12-13 update: the CFPB public data no longer ships narratives (checked 2026-12-13: search API, CSV export and bulk file have none). The narratives come from the Hugging Face mirror vivekkopthsd/cfpb-consumer-complaints (CC0, export as of 2026-08-11), complaints received in 2025, the latest year with enough monetary-relief narratives in all 8 groups. These texts may be in model training data. The rewrite and the planted values reduce that risk but do not remove it. The relief gold now has the real story behind it.
- Sample: 200 complaints, stratified over 8 product groups, 50/50 on "Closed with monetary relief" vs other closures.
- Synthetic step: Claude Sonnet rewrites each real narrative as a customer email. It keeps the story and fills the redactions (XXXX) with values that code picks first: customer name (fake), amount in dispute, incident date, account last 4 digits. Each email must contain the planted values, or it is dropped.
- Why synthetic: the real text is public and may be in training data; the rewritten text is new, and the planted values give exact gold for extraction.

## Gold
- route (decision, real): CFPB product group, 8 options.
- relief (decision, real): company closed with monetary relief, yes or no.
- extract (planted): company, amount, incident_date, account_last4, state.

## Setups
- Decision: Jev (jev-1.13.0), Clef, Clef-flash, Claude Haiku (LLM baseline). Both questions in one request.
- Extraction: Clairic (and Clairic-flash if it exists), Claude Haiku (LLM baseline).

## Measures
- route: accuracy. relief: AUC, accuracy at the median cut (the set is 50/50 by design). extraction: exact match per field after normalising.
- latency per call (median, p90), input tokens, cost per 1,000 emails at list price.
- Gold never enters a request. Every response row stores model id, latency, usage.
