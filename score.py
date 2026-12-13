#!/usr/bin/env python3
"""python3 score.py  ->  results/summary.md + results/summary.json.   python3 score.py --selftest"""
import json, random, re, statistics, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
# USD per million input tokens, list price. Claude haiku uses the CLI's total_cost_usd instead.
PRICES = {  # source: https://developers.cloudflare.com/workers-ai/platform/pricing/ and each model page; Jev https://docs.typesafe.ai/models
    "jev": 0.042, "clef": 0.24, "clef-flash": 0.038, "clef-2": 0.24, "clef-omni": 0.15, "clairic": 0.24, "clairic-flash": 0.10,
}
FIELDS = ["company", "amount", "incident_date", "account_last4", "state"]
SUFFIX = {"inc", "llc", "na", "corp"}


def norm(field, v):
    if v is None:
        return None
    if field == "amount":
        try:
            return f"{float(str(v).replace('$', '').replace(',', '')):.2f}"
        except ValueError:
            return str(v)
    if field == "incident_date":
        s = str(v).strip()
        for f in ("%Y-%m-%d", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y", "%d %B %Y"):
            try:
                return datetime.strptime(s, f).date().isoformat()
            except ValueError:
                pass
        return s
    if field == "state":
        return str(v).strip().upper()
    if field == "account_last4":
        return re.sub(r"\D", "", str(v))
    w = re.sub(r"[^\w\s]", "", str(v).casefold()).split()
    while len(w) > 1 and w[-1] in SUFFIX:
        w.pop()
    return " ".join(w)


def auc(pairs):
    """Rank-based Mann-Whitney AUC, ties get the mean rank. pairs = [(score, is_pos)]."""
    pairs = sorted(pairs, key=lambda p: p[0])
    ranks, i = {}, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        ranks[pairs[i][0]] = (i + j + 1) / 2
        i = j
    npos = sum(p for _, p in pairs)
    nneg = len(pairs) - npos
    if not npos or not nneg:
        return float("nan")
    return (sum(ranks[s] for s, p in pairs if p) - npos * (npos + 1) / 2) / (npos * nneg)


def median_acc(pairs):
    """Accuracy when the top k scores are called positive, k = the known number of positives in the set
    (its composition by design, not per-item labels). Ties at the cut count as positive."""
    s = sorted((x for x, _ in pairs), reverse=True)
    k = sum(bool(p) for _, p in pairs)
    cut = s[k - 1] if k else float("inf")
    return sum((x >= cut) == bool(p) for x, p in pairs) / len(pairs)


def same(field, a, b):
    """Company: one normalised name's words contain the other's (legal name vs short name). Others: exact."""
    a, b = norm(field, a), norm(field, b)
    if field == "company" and a and b:
        wa, wb = a.split(), b.split()
        return wa[:len(wb)] == wb or wb[:len(wa)] == wa
    return a == b


def boot(items, fn, n=1000, seed=0):
    """Percentile 95% CI of fn(resample), seeded. NaN resamples are skipped."""
    rng = random.Random(seed)
    v = sorted(x for x in (fn([rng.choice(items) for _ in items]) for _ in range(n)) if x == x)
    return (v[int(0.025 * len(v))], v[min(len(v) - 1, int(0.975 * len(v)))]) if v else (float("nan"),) * 2


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


def truth(v):
    return v.strip().lower() in ("true", "yes", "1", "monetary relief") if isinstance(v, str) else bool(v)


def common(rows):
    lat = [r["latency_s"] for r in rows]
    u = [r.get("usage") or {} for r in rows]
    c = {"n": len(rows), "latency_median_s": statistics.median(lat), "latency_p90_s": pct(lat, 0.9),
         "model": rows[0].get("model")}
    if rows[0]["setup"] == "claude-haiku":
        c["mean_input_tokens"] = statistics.mean(x.get("input_tokens", 0) + x.get("cache_creation_input_tokens", 0)
                                                 + x.get("cache_read_input_tokens", 0) for x in u)
        c["cost_per_1000_usd"] = 1000 * statistics.mean(x.get("total_cost_usd") or 0 for x in u)
        c["cli_api_ms_median"] = statistics.median(x.get("duration_api_ms") or 0 for x in u)
    else:
        c["mean_input_tokens"] = statistics.mean(x.get("input_tokens", 0) for x in u)
        c["cost_per_1000_usd"] = c["mean_input_tokens"] * 1000 * PRICES[rows[0]["setup"]] / 1e6
    return c


def score_decide(rows, gold):
    rows = [r for r in rows if r["id"] in gold]
    route = [(r["answer"]["route"] == gold[r["id"]]["route"]) for r in rows]
    rel = [(r["answer"]["relief"], truth(gold[r["id"]]["relief"])) for r in rows]
    out = common(rows)
    out["route_acc"] = sum(route) / len(route)
    out["route_acc_ci"] = boot(route, lambda b: sum(b) / len(b))
    out["relief_auc"] = auc(rel)
    out["relief_auc_ci"] = boot(rel, auc)
    out["relief_acc_median_cut"] = median_acc(rel)
    out["relief_acc_ci"] = boot(rel, median_acc)
    return out


def score_extract(rows, gold):
    rows = [r for r in rows if r["id"] in gold]
    ok = [{f: same(f, r["answer"].get(f), gold[r["id"]]["gold"].get(f)) for f in FIELDS} for r in rows]
    out = common(rows)
    for f in FIELDS:
        out[f] = sum(o[f] for o in ok) / len(ok)
    allok = [all(o.values()) for o in ok]
    out["all_correct"] = sum(allok) / len(allok)
    out["all_correct_ci"] = boot(allok, lambda b: sum(b) / len(b))
    return out


def main():
    gold = {}
    p = HERE / "data/emails.jsonl"
    for l in p.read_text().splitlines():
        if l.strip():
            r = json.loads(l)
            gold[r["id"]] = r
    res = {}
    for task, fn in (("decide", score_decide), ("extract", score_extract)):
        runs = {f: [json.loads(l) for l in f.read_text().splitlines() if l.strip()] for f in sorted((HERE / "runs").glob(f"*_{task}.jsonl"))}
        runs = {f: rows for f, rows in runs.items() if rows}
        # ponytail: score only the ids every setup of this task answered, so all setups share one set
        shared = set(gold).intersection(*({r["id"] for r in rows} for rows in runs.values())) if runs else set()
        print(f"{task}: {len(shared)} shared ids of {len(gold)}")
        for rows in runs.values():
            res[f"{rows[0]['setup']}_{task}"] = fn([r for r in rows if r["id"] in shared], gold)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/summary.json").write_text(json.dumps(res, indent=1))
    ci = lambda v, c: f"{v:.3f} [{c[0]:.3f}, {c[1]:.3f}]"
    md = ["# Summary", "", "Costs: list price on input tokens; claude-haiku uses the CLI's total_cost_usd. "
          "claude-haiku latency includes CLI start-up (see cli_api_ms_median in summary.json).", "",
          "## Decide", "", "| setup | n | route acc [95% CI] | relief AUC [95% CI] | relief acc, prior cut [95% CI] | lat med s | lat p90 s | in tok | USD/1000 |", "|---|---|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        if k.endswith("decide"):
            md.append(f"| {k[:-7]} | {v['n']} | {ci(v['route_acc'], v['route_acc_ci'])} | {ci(v['relief_auc'], v['relief_auc_ci'])} | "
                      f"{ci(v['relief_acc_median_cut'], v['relief_acc_ci'])} | {v['latency_median_s']:.2f} | {v['latency_p90_s']:.2f} | {v['mean_input_tokens']:.0f} | {v['cost_per_1000_usd']:.4f} |")
    md += ["", "## Extract", "", "| setup | n | " + " | ".join(FIELDS) + " | all correct [95% CI] | lat med s | lat p90 s | in tok | USD/1000 |", "|---" * (len(FIELDS) + 7) + "|"]
    for k, v in res.items():
        if k.endswith("extract"):
            md.append(f"| {k[:-8]} | {v['n']} | " + " | ".join(f"{v[f]:.3f}" for f in FIELDS) +
                      f" | {ci(v['all_correct'], v['all_correct_ci'])} | {v['latency_median_s']:.2f} | {v['latency_p90_s']:.2f} | {v['mean_input_tokens']:.0f} | {v['cost_per_1000_usd']:.4f} |")
    # Repeats: run 1 is runs/, run N is runs/repN/. Same shared ids as run 1.
    reps = {}
    for task, fn in (("decide", score_decide), ("extract", score_extract)):
        ids = None
        for k in res:
            if k.endswith("_" + task):
                rows = [json.loads(l) for l in (HERE / f"runs/{k}.jsonl").read_text().splitlines() if l.strip()]
                ids = {r["id"] for r in rows} if ids is None else ids & {r["id"] for r in rows}
        for d in sorted((HERE / "runs").glob("rep*")):
            for f in sorted(d.glob(f"*_{task}.jsonl")):
                rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
                if rows and ids and ids <= {r["id"] for r in rows}:
                    reps.setdefault(f.stem, [res[f.stem]]).append(fn([r for r in rows if r["id"] in ids], gold))
    if reps:
        md += ["", "## Repeats (run 1, 2, 3 on the same emails)", "", "| setup | measure | runs | min | max |", "|---|---|---|---|---|"]
        for k, rs in reps.items():
            for m in (("route_acc", "relief_auc", "relief_acc_median_cut") if k.endswith("decide") else ("amount", "all_correct")):
                v = [r[m] for r in rs]
                md.append(f"| {k} | {m} | {', '.join(f'{x:.3f}' for x in v)} | {min(v):.3f} | {max(v):.3f} |")
        res["repeats"] = {k: rs for k, rs in reps.items()}
        (HERE / "results/summary.json").write_text(json.dumps(res, indent=1))
    (HERE / "results/summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


def selftest():
    assert auc([(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0)]) == 1.0
    assert auc([(0.5, 1), (0.5, 0), (0.5, 1), (0.5, 0)]) == 0.5
    assert abs(auc([(0.9, 1), (0.3, 1), (0.5, 0), (0.1, 0)]) - 0.75) < 1e-9
    assert auc([(1, 1), (2, 1)]) != auc([(1, 1), (2, 1)])  # NaN with one class
    assert median_acc([(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0)]) == 1.0
    assert norm("amount", "$1,234.5") == "1234.50" and norm("amount", 12) == "12.00"
    assert norm("incident_date", "03/04/2026") == "2026-03-04" and norm("incident_date", "2026-03-04") == "2026-03-04"
    assert norm("state", " ca ") == "CA" and norm("account_last4", "x-1234") == "1234"
    assert norm("company", "Wells Fargo Bank, N.A.") == norm("company", "wells fargo bank") == "wells fargo bank"
    assert norm("company", "Acme Corp.") == norm("company", "ACME, Inc") == "acme"
    assert norm("company", None) is None and norm("company", "Inc") == "inc"
    lo, hi = boot([1] * 50 + [0] * 50, lambda b: sum(b) / len(b))
    assert 0.35 < lo < 0.5 < hi < 0.65 and boot([1] * 50 + [0] * 50, lambda b: sum(b) / len(b)) == (lo, hi)
    assert boot([1] * 20, lambda b: sum(b) / len(b)) == (1.0, 1.0)
    gold = {str(i): {"route": "a", "relief": i % 2 == 0, "gold": {"company": "Acme Inc", "amount": 10, "incident_date": "2026-01-02", "account_last4": "1234", "state": "NY"}} for i in range(10)}
    mk = lambda i, **a: {"id": str(i), "setup": "jev", "latency_s": 1 + i, "usage": {"input_tokens": 100}, "model": "m", "answer": a}
    d = score_decide([mk(i, route="a", relief=0.9 if i % 2 == 0 else 0.1) for i in range(10)], gold)
    assert d["route_acc"] == 1 and d["relief_auc"] == 1 and d["relief_acc_median_cut"] == 1
    assert abs(d["cost_per_1000_usd"] - 100 * 1000 * 0.042 / 1e6) < 1e-12 and d["latency_p90_s"] == 10
    e = score_extract([mk(i, company="ACME", amount="$10.00", incident_date="01/02/2026", account_last4="1234", state="ny" if i else "CA") for i in range(10)], gold)
    assert e["state"] == 0.9 and e["company"] == 1 and e["all_correct"] == 0.9
    assert same("company", "BANK OF AMERICA, NATIONAL ASSOCIATION", "bank of america")
    assert same("company", "Navy Federal", "navy federal credit union") 
    assert not same("company", "Wells Fargo", "Bank of America")
    assert median_acc([(0.9, 1), (0.8, 1), (0.7, 1), (0.2, 0)]) == 1.0
    print("selftest OK")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main()
