"""One function per setup. Each returns {model, latency_s, usage, raw, answer}.

Gold never enters a request. API shapes: see API_NOTES.md.
"""
import json, os, random, subprocess, tempfile, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
JEV_URL, JEV_MODEL = "https://api.typesafe.ai/v1/systemone", "jev-1.13.0"
CF = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/cloudflare/{}"

ROUTES = {
    "credit_reporting": "Credit reports, credit scores, errors on a credit file, identity theft on a report, disputes with a credit bureau",
    "debt_collection": "A debt collector or buyer contacts the customer about a debt, calls, letters, or a debt the customer says is not theirs",
    "credit_card": "Credit and prepaid cards: charges, fees, interest, rewards, card disputes, card account closures",
    "checking_savings": "Checking and savings accounts, bank fees, overdrafts, deposits, holds, account closures, fraud on a bank account",
    "mortgage": "Home loans, mortgage servicing, escrow, payments, loan modification, foreclosure, refinancing",
    "student_loan": "Student loans, servicers, repayment plans, forgiveness, deferment, borrower disputes",
    "vehicle_loan": "Car, truck or other vehicle loans and leases, repossession, payments, servicing",
    "money_transfer": "Money transfers, money services, virtual currency, mobile wallets, remittances, payment apps",
}
ROUTE_Q = "Which team should handle this complaint?"
RELIEF_Q = "Will this complaint most likely end with the company giving the customer money back or other monetary relief?"
RELIEF_CRIT = {"true": "The company gives the customer money back or other monetary relief (refund, reversed fee, credit, payout).",
               "false": "The company explains, corrects the record, or closes the complaint without paying the customer."}
QUESTIONS = {"route": {"type": "choice", "instructions": ROUTE_Q, "criteria": ROUTES},
             "relief": {"type": "noul", "instructions": RELIEF_Q, "criteria": RELIEF_CRIT}}

STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
FIELDS = {
    "company": {"type": "text", "instructions": "Name of the company the complaint is about"},
    "amount": {"type": "number", "decimals": 2, "unit": "USD", "instructions": "Amount in dispute, in US dollars"},
    "incident_date": {"type": "date", "instructions": "Date of the incident"},
    "account_last4": {"type": "text", "instructions": "Last 4 digits of the account or card number", "pattern": "^[0-9]{4}$"},
    "state": {"type": "enum", "instructions": "The customer's US state as a 2-letter code", "enum": STATES},
}


def load_env():
    """Read KEY=value lines from this repo's .env, then the jev-harness .env (its key is read, never copied)."""
    for path in (HERE / ".env", Path.home() / "GitHub/jev-harness/.env"):
        if path.exists():
            for line in path.read_text().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def need(*names):
    load_env()
    miss = [n for n in names if not os.environ.get(n)]
    if miss:
        raise SystemExit(f"missing {', '.join(miss)}: put it in {HERE / '.env'} (Jev key: {Path.home() / 'GitHub/jev-harness/.env'})")
    return [os.environ[n] for n in names]


class ApiError(Exception):
    pass


def post(url, token, body):
    """POST JSON. Retry 408/429/5xx/529 with backoff, raise on other 4xx with the body."""
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    t0 = time.time()
    for attempt in range(1, 6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read()), time.time() - t0
        except urllib.error.HTTPError as e:
            body_txt = e.read().decode()
            if attempt == 5 or e.code not in (408, 429, 500, 502, 503, 504, 529):
                raise ApiError(f"HTTP {e.code}: {body_txt[:600]}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == 5:
                raise
        time.sleep(2 ** attempt + random.random() * 2)
    raise ApiError("unreachable")


def _decision(answers):
    r = answers["route"]
    return {"route": r["choice"], "route_probs": r["probabilities"], "relief": answers["relief"]["noul"]}


def decide_jev(state):
    (key,) = need("TYPESAFE_API_KEY")
    r, dt = post(JEV_URL, key, {"model": JEV_MODEL, "state": state, "questions": QUESTIONS})
    return {"model": r.get("model"), "latency_s": dt, "usage": r.get("usage"), "raw": r, "answer": _decision(r["answers"])}


def cf_run(model, body):
    """Cloudflare REST. Docs show no envelope; the REST API normally wraps in {result,success,errors}, so accept both."""
    token, acct = need("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")
    r, dt = post(CF.format(acct, model), token, {"model": model, **body})
    if "result" in r and "answers" not in r:
        r = r["result"]
    return r, dt


def decide_clef(model):
    def f(state):
        r, dt = cf_run(model, {"state": state, "questions": QUESTIONS})
        return {"model": r.get("model"), "latency_s": dt, "usage": r.get("usage"), "raw": r, "answer": _decision(r["answers"])}
    return f


def extract_clairic(model):
    def f(state):
        r, dt = cf_run(model, {"state": state, "fields": FIELDS})
        a = {k: v.get("value") for k, v in r["answers"].items()}
        return {"model": r.get("model"), "latency_s": dt, "usage": r.get("usage"), "raw": r, "answer": a}
    return f


def claude_cli(prompt, model="haiku"):
    """Haiku via the CLI, no tools or settings. Latency includes CLI start-up; duration_api_ms is stored too."""
    t0, j = time.time(), {}
    for attempt in range(1, 4):
        p = subprocess.run(["claude", "-p", "--model", model, "--output-format", "json", "--tools", "",
                            "--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands",
                            "--setting-sources", "", "--system-prompt", "You answer with JSON only."],
                           input=prompt, capture_output=True, text=True, cwd=tempfile.gettempdir(), timeout=300)
        try:
            j = json.loads(p.stdout)
            if not j.get("is_error"):
                break
        except json.JSONDecodeError:
            pass
        if attempt == 3:
            raise ApiError(f"claude cli failed: {p.stdout[:300]} {p.stderr[:300]}")
        time.sleep(2 ** attempt)
    txt = j["result"].strip()
    if txt.startswith("```"):
        txt = txt.strip("`").removeprefix("json").strip()
    usage = dict(j.get("usage") or {})
    usage.update(total_cost_usd=j.get("total_cost_usd"), duration_ms=j.get("duration_ms"), duration_api_ms=j.get("duration_api_ms"))
    return {"model": next(iter(j.get("modelUsage") or {}), model), "latency_s": time.time() - t0, "usage": usage,
            "raw": j, "answer": json.loads(txt[txt.index("{"):txt.rindex("}") + 1])}


def decide_claude(state):
    routes = "\n".join(f"- {k}: {v}" for k, v in ROUTES.items())
    prompt = (f"Customer complaint email:\n\n{state}\n\n{ROUTE_Q} Pick exactly one:\n{routes}\n\n{RELIEF_Q} "
              "Give the probability from 0 to 1.\n\nAnswer with JSON only: {\"route\": \"<key>\", \"relief_probability\": <0-1>}")
    r = claude_cli(prompt)
    a = r["answer"]
    r["answer"] = {"route": a["route"], "route_probs": None, "relief": float(a["relief_probability"])}
    return r


def extract_claude(state):
    prompt = (f"Customer complaint email:\n\n{state}\n\nExtract these fields. Use null if absent.\n"
              "- company: name of the company the complaint is about\n- amount: amount in dispute, USD number\n"
              "- incident_date: ISO date YYYY-MM-DD\n- account_last4: last 4 digits of the account or card\n"
              "- state: customer's US state, 2-letter code\n\n"
              "Answer with JSON only: {\"company\":..., \"amount\":..., \"incident_date\":..., \"account_last4\":..., \"state\":...}")
    return claude_cli(prompt)
