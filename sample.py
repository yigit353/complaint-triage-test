import json, random, collections
rows = [json.loads(l) for l in open("data/cfpb_raw.jsonl")]
rows = [r for r in rows if r["company_response"] == "Closed with monetary relief" or r["company_response"].startswith("Closed")]
rng = random.Random(13)
groups = sorted({r["route"] for r in rows})
out = []
for i, g in enumerate(groups):
    # 25 per group; 13 relief in the first 4 groups, 12 in the rest -> 100 relief of 200
    nrel = 13 if i < 4 else 12
    for rel, n in ((True, nrel), (False, 25 - nrel)):
        pool = sorted((r for r in rows if r["route"] == g and (r["company_response"] == "Closed with monetary relief") == rel),
                      key=lambda r: r["complaint_id"])
        out += rng.sample(pool, n)
with open("data/sample.jsonl", "w") as f:
    for r in out: f.write(json.dumps(r) + "\n")
c = collections.Counter((r["route"], r["company_response"] == "Closed with monetary relief") for r in out)
print(f"{'group':18s} relief other")
for g in groups: print(f"{g:18s} {c[(g, True)]:6d} {c[(g, False)]:5d}")
print("total", len(out))
