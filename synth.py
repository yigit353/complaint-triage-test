"""Rewrite each real narrative as a customer email with planted values (name, amount, date, last4)."""
import hashlib, json, os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

FIRST = "James Mary Robert Patricia Michael Jennifer William Linda David Elizabeth Richard Barbara Joseph Susan Thomas Jessica Daniel Karen Matthew Nancy Anthony Lisa Mark Betty Paul Sandra Steven Ashley Andrew Emily Kenneth Donna Joshua Michelle Kevin Carol Brian Amanda George Melissa Edward Deborah Ronald Stephanie Timothy Rebecca Jason Laura Jeffrey Sharon Ryan Cynthia Gary Kathleen Nicholas Amy Eric Angela Jacob Shirley Larry Anna Scott Brenda Frank Pamela Raymond Nicole Gregory Ruth Samuel Katherine Patrick Samantha Jack Christine Dennis Emma Jerry Rachel".split()
LAST = "Smith Johnson Williams Brown Jones Garcia Miller Davis Rodriguez Martinez Hernandez Lopez Gonzalez Wilson Anderson Thomas Taylor Moore Jackson Martin Lee Perez Thompson White Harris Sanchez Clark Ramirez Lewis Robinson Walker Young Allen King Wright Scott Torres Nguyen Hill Flores Green Adams Nelson Baker Hall Rivera Campbell Mitchell Carter Roberts Gomez Phillips Evans Turner Diaz Parker Cruz Edwards Collins Reyes Stewart Morris Morales Murphy Cook Rogers Gutierrez Ortiz Morgan Cooper Peterson Bailey Reed Kelly Howard Ramos Kim Cox Ward Richardson Watson Brooks Chavez Wood James Bennett Gray Mendoza Ruiz Hughes Price Alvarez Castillo Sanders Patel Myers Long Ross Foster".split()
AMOUNT = {"credit_reporting": (40, 900), "debt_collection": (80, 4500), "credit_card": (35, 2800), "checking_savings": (60, 3500),
          "mortgage": (250, 9000), "student_loan": (150, 7500), "vehicle_loan": (200, 6500), "money_transfer": (80, 3800)}
STATES = {}
for kv in "AL=Alabama|AK=Alaska|AZ=Arizona|AR=Arkansas|CA=California|CO=Colorado|CT=Connecticut|DE=Delaware|DC=Washington, D.C.|FL=Florida|GA=Georgia|HI=Hawaii|ID=Idaho|IL=Illinois|IN=Indiana|IA=Iowa|KS=Kansas|KY=Kentucky|LA=Louisiana|ME=Maine|MD=Maryland|MA=Massachusetts|MI=Michigan|MN=Minnesota|MS=Mississippi|MO=Missouri|MT=Montana|NE=Nebraska|NV=Nevada|NH=New Hampshire|NJ=New Jersey|NM=New Mexico|NY=New York|NC=North Carolina|ND=North Dakota|OH=Ohio|OK=Oklahoma|OR=Oregon|PA=Pennsylvania|RI=Rhode Island|SC=South Carolina|SD=South Dakota|TN=Tennessee|TX=Texas|UT=Utah|VT=Vermont|VA=Virginia|WA=Washington|WV=West Virginia|WI=Wisconsin|WY=Wyoming|PR=Puerto Rico".split("|"):
    STATES[kv[:2]] = kv[3:]
SUFFIX = r"\b(inc|incorporated|llc|l\.l\.c|corp|corporation|co|company|n\.?a|national association|ltd|lp|holdings?|group|the)\b\.?"

def rng_for(cid):
    return random.Random(int(hashlib.sha256(f"planted-{cid}".encode()).hexdigest(), 16))

def plant(row):
    r = rng_for(row["complaint_id"])
    lo, hi = AMOUNT[row["route"]]
    amount = f"{round(r.uniform(lo, hi), 2):,.2f}"
    rec = date.fromisoformat(row["date_received"])
    d = rec - timedelta(days=r.randint(5, 120))
    return {"name": f"{r.choice(FIRST)} {r.choice(LAST)}", "amount": amount,
            "incident_date": d.isoformat(), "date_text": f"{d:%B} {d.day}, {d.year}",
            "account_last4": f"{r.randrange(10000):04d}"}

def company_forms(company):
    c = re.sub(r"\s+", " ", company.replace(",", " ")).strip()
    full = c.lower()
    short = re.sub(SUFFIX, "", full, flags=re.I)
    short = re.sub(r"[.,]", "", short); short = re.sub(r"\s+", " ", short).strip()
    forms = [full, short]
    w = short.split()
    if len(w) > 2: forms.append(" ".join(w[:2]))
    if w and len(w[0]) >= 4: forms.append(w[0])
    return [f for f in dict.fromkeys(forms) if f]

def prompt(row, p):
    st = STATES.get(row["state"], row["state"])
    return f"""Rewrite the real consumer complaint below as an email that the customer writes to the support inbox of the company {row['company']}.

Rules:
- Keep every fact and the whole story. Use new wording, not the original sentences.
- The customer describes the situation in their own words. Never use these label words or phrases: "{row['product']}", "{row['sub_product']}", "{row['issue']}", "{row['sub_issue']}", or the phrases "credit reporting", "debt collection". Plain everyday speech only.
- The customer is {p['name']}, and signs with that name. The customer lives in {st} (say it naturally, for example where they live or where a branch is).
- Name the company {row['company']} naturally in the text (the short everyday name is fine).
- Replace every XXXX or XX/XX/XXXX redaction with a plausible detail, or leave the detail out. Never leave XX in the text.
- Include these three values exactly once each, written exactly like this: the amount ${p['amount']} (the one amount at the center of the problem; use no other dollar figures), the date {p['date_text']} (the day the problem happened), and the words "account ending in {p['account_last4']}".
- Do not say how the company handled the complaint after it was filed, and do not say what the outcome was. The email ends with the customer asking for help or a fix.
- Output only the email: an optional "Subject:" line, then the body. No commentary, no markdown.

Real complaint:
{row['complaint_what_happened']}"""

def validate(row, p, email):
    low = email.lower()
    if p["name"].lower() not in low: return "name"
    if f"${p['amount']}" not in email and p["amount"] not in email: return "amount"
    if p["date_text"].lower() not in low: return "date"
    if low.count(f"account ending in {p['account_last4']}") != 1: return "last4"
    if re.search(r"\bXX", email): return "xx"
    for lab in (row["sub_product"], row["issue"], row["sub_issue"], "credit reporting", "debt collection"):
        if lab and lab.lower() in low: return "label"
    forms = [f for f in company_forms(row["company"]) if re.search(r"\b" + re.escape(f) + r"\b", low)]
    if not forms: return "company"
    st = STATES.get(row["state"])
    if st and st.lower() not in low: return "state"
    return forms[0]  # longest form found (forms are ordered long -> short)

def attempt(row, p):
    res = subprocess.run(["claude", "-p", "--model", "sonnet", "--output-format", "json", prompt(row, p)],
                         capture_output=True, text=True, timeout=300)
    if res.returncode: return None, "cli:" + res.stderr[:100]
    email = json.loads(res.stdout).get("result", "").strip()
    return email, validate(row, p, email)

def work(row):
    p = plant(row)
    why = []
    for _ in range(2):
        try: email, v = attempt(row, p)
        except Exception as e: email, v = None, f"err:{e}"[:100]
        if email and v in company_forms(row["company"]):
            return {"id": row["complaint_id"], "route": row["route"], "relief": row["company_response"] == "Closed with monetary relief",
                    "company": row["company"], "state": row["state"],
                    "gold": {"company": v, "amount": p["amount"], "incident_date": p["incident_date"],
                             "account_last4": p["account_last4"], "state": row["state"], "customer_name": p["name"]},
                    "email": email, "source": {k: row[k] for k in ("complaint_id", "date_received", "product", "sub_product", "issue", "sub_issue", "company_response", "complaint_what_happened")}}
        why.append(v)
    return {"drop": row["complaint_id"], "why": why}

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else None
    out = "data/emails.jsonl"
    done = {json.loads(l)["id"] for l in open(out)} if os.path.exists(out) else set()
    drops = "data/synth_drops.jsonl"
    rows = [json.loads(l) for l in open("data/sample.jsonl")]
    todo = [r for r in rows if r["complaint_id"] not in done][:n]
    with ThreadPoolExecutor(6) as ex, open(out, "a") as f, open(drops, "a") as fd:
        for res in ex.map(work, todo):
            (fd if "drop" in res else f).write(json.dumps(res) + "\n"); (fd if "drop" in res else f).flush()
            if "drop" in res: print("DROP", res)
