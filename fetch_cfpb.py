"""Stream the HF mirror of the CFPB bulk CSV and keep rows with a narrative.
Public CFPB data no longer ships narratives (checked 2026-12-13), so the text
comes from vivekkopthsd/cfpb-consumer-complaints (CC0, as of 2026-08-11).
Reads data/mirror/complaints.csv.zip as data only."""
import csv, json, sys, zipfile, collections, io
csv.field_size_limit(10**8)
MIN_DATE = "2025-01-01"  # 2025: latest full year with enough monetary-relief narratives in every group
GROUP = [  # (product prefix, route group)
    ("Credit reporting", "credit_reporting"),
    ("Debt collection", "debt_collection"),
    ("Credit card", "credit_card"),
    ("Checking or savings account", "checking_savings"),
    ("Bank account or service", "checking_savings"),
    ("Mortgage", "mortgage"),
    ("Student loan", "student_loan"),
    ("Vehicle loan or lease", "vehicle_loan"),
    ("Consumer Loan", "vehicle_loan"),  # old label for vehicle loans, only with sub_product Vehicle
    ("Money transfer", "money_transfer"),
]
def group(p, sub):
    for pre, g in GROUP:
        if p.startswith(pre):
            if pre == "Consumer Loan" and not sub.startswith("Vehicle"):
                return None
            return g
KEEP = {"Complaint ID": "complaint_id", "Date received": "date_received", "Product": "product",
        "Sub-product": "sub_product", "Issue": "issue", "Sub-issue": "sub_issue", "Company": "company",
        "State": "state", "Company response to consumer": "company_response",
        "Consumer complaint narrative": "complaint_what_happened"}
per_year = collections.Counter(); kept = collections.Counter(); prods = collections.Counter()
with zipfile.ZipFile("data/mirror/complaints.csv.zip") as z, z.open("complaints.csv") as f, \
        open("data/cfpb_raw.jsonl", "w") as out:
    for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline="")):
        n = r["Consumer complaint narrative"]
        if not n: continue
        y = r["Date received"][:4]; per_year[y] += 1
        if not MIN_DATE <= r["Date received"] <= "2025-12-31": continue
        g = group(r["Product"], r["Sub-product"])
        prods[(r["Product"], g)] += 1
        if not g or not 400 <= len(n) <= 4000: continue
        row = {v: r[k] for k, v in KEEP.items()}; row["route"] = g
        out.write(json.dumps(row) + "\n"); kept[(y, g)] += 1
print("narratives per year:", dict(sorted(per_year.items())))
print("product -> group (rows with narrative, since", MIN_DATE + ")")
for (p, g), c in sorted(prods.items(), key=lambda x: -x[1]): print(f"  {c:8d} {g or 'DROPPED':17s} {p}")
for y in sorted({k[0] for k in kept}):
    print(y, {g: c for (yy, g), c in kept.items() if yy == y})
