# API notes (read 2026-12-13)

## Clef (decision) - https://developers.cloudflare.com/workers-ai/models/clef/
- REST: `POST https://api.cloudflare.com/client/v4/accounts/{id}/ai/run/@cf/cloudflare/clef` (also `.../clef-flash`), header `Authorization: Bearer <token>`.
- Body: `{"model": "clef" | "clef-flash", "state": ..., "questions": {id: {type: noul|choice|score, instructions, criteria}}}`. `model` is REQUIRED in the body (pattern `^\s*(clef|clef-flash)\s*$`). 1-64 questions. noul criteria `{true, false}`; choice criteria `{option: description}` (2-255); score criteria is an ordered array (2-10).
- Schemas: https://developers.cloudflare.com/workers-ai/models/clef/schema-input.json and schema-output.json.
- Answer (schema-output): `{model, answers: {id: ...}, usage: {input_tokens, output_tokens}}`. noul -> `{type, noul}`; choice -> `{type, choice, probabilities, confidence}`; score -> `{type, score, legend, probabilities, confidence}`.
- Envelope: the docs and the output schema show NO `{"result": ...}` wrapper. The Cloudflare REST API normally wraps in `{result, success, errors, messages}`. Not verified (no credentials yet); `models.cf_run` accepts both.
- Context: clef 65,536 tokens; clef-flash 24,576 tokens (9B). Clef is 27B. Long text state is truncated, not rejected.
- Price: clef $0.24 / M input tokens, clef-flash $0.038 / M, output free. https://developers.cloudflare.com/workers-ai/platform/pricing/ (the setup brief listed 0.24 for Clef only; clef-flash came from this page). Other Clef ids on the pricing page: clef-2 ($0.24), clef-omni ($0.15), not used.

## Clairic (extraction) - https://developers.cloudflare.com/workers-ai/models/clairic/
- Model ids `@cf/cloudflare/clairic` and `@cf/cloudflare/clairic-flash`. clairic-flash EXISTS: https://developers.cloudflare.com/workers-ai/models/clairic-flash/. Both are "preview" (flash: "early research preview").
- Same REST path pattern; body `{"model": "clairic" | "clairic-flash", "state": <string>, "fields": {name: {type, instructions, ...}}}`. Schema: https://developers.cloudflare.com/workers-ai/models/clairic/schema-input.json, schema-output.json. Optional `reference_date` (ISO date that anchors dates written without a year), `images`, `documents`.
- Field types: text, number, compute, date, time, datetime, duration, boolean, enum, object, list, estimate, forecast. Used here: text (company, account_last4 with `pattern`), number (`decimals: 2`, `unit: USD`), date, enum (state, the 51 two-letter codes). `nullable` defaults to true.
- Answer: `{model, answers: {field: {type, value, guess?, confidence, p_null, span, valid, ...}}, truncated, usage: {state_tokens, image_tokens, schema_tokens, input_tokens, output_tokens, passes}}`. `value` is null when the input does not determine it. Text answers are spans of the state. `model` in the response is "clairic-27b" / "clairic-flash" whichever selector was sent.
- Billing: every pass bills the full state again, and each `text` field gets its own pass. So the 2 text fields (company, account_last4) mean at least 3 passes, and `usage.input_tokens` already sums them. Cost per 1000 emails uses `usage.input_tokens`.
- Context 65,536 tokens (prompt must fit 65,273; input is never truncated).
- Price: clairic $0.24 / M input, clairic-flash $0.10 / M (pricing page above). The brief said "Clairic 0.10"; that is the flash price.
- No `reference_date` is sent. Emails with a date lacking a year would be ambiguous; the planted dates should carry a year.

## Jev - https://docs.typesafe.ai/api and https://docs.typesafe.ai/models
- `POST https://api.typesafe.ai/v1/systemone`, `Authorization: Bearer $TYPESAFE_API_KEY`, body `{model, state, questions}`. Answer `{model, answers: {id: {type, noul | choice, probabilities, confidence}}, usage}`.
- Pinned `jev-1.13.0`. The models page lists a newer `jev-1.14.0` (available from 2026-10-14). Both $0.042 / M input, output free. Context 64k per request, 32k per question.
- Pre-test: choice answers come with `probabilities` that are 0.0 or 1.0 on the clear cases; relief noul gives values like 0.3 / 0.69.

## Claude Haiku baseline
- `claude -p --model haiku --output-format json --tools "" --no-session-persistence --strict-mcp-config --disable-slash-commands --setting-sources "" --system-prompt "You answer with JSON only."`, run from the temp dir.
- Without `--setting-sources "" --system-prompt` the CLI adds about 12,000 cache tokens (Claude Code system prompt, CLAUDE.md, memory) per call. With them it is about 800-1,100. The remaining overhead is the CLI's fixed prompt scaffolding; the cost number is the CLI's `total_cost_usd`.
- Row usage keeps the CLI usage block plus `total_cost_usd`, `duration_ms`, `duration_api_ms`. `latency_s` is wall time including CLI start-up (about 2 to 3 s against 0.9 to 1.8 s `duration_api_ms`).

## Added 2026-12-13 (coordinator message, live check)
- Cloudflare REST DOES wrap the answer: `{"result": {model, answers, usage}, "success": true, ...}` (seen on a live clef-flash call). `models.cf_run` unwraps it.
- clef-2 (https://developers.cloudflare.com/workers-ai/models/clef-2/): text, JSON or up to 32 images, 65,536 context, $0.24 / M. Body `model` must be "clef-2".
- clef-omni (https://developers.cloudflare.com/workers-ai/models/clef-omni/): 30B MoE (3B active), takes text state like the others (also audio, video, images), 64,000 context, $0.15 / M. Body `model` must be "clef-omni".
- Both added as decide setups.
