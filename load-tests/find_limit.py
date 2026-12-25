"""Reads a run without pauses, in which the users join one by one, and shows where the app stops getting faster.

    python load-tests/find_limit.py load-tests/results/results.jtl

The pass criteria belong to the normal run with 50 customers. This run looks for the edge, so it has no verdict,
except that no money may be lost. Writes limit.json and limit.md next to the results file.
"""
import argparse
import json
import sys
from bisect import bisect_right
from collections import Counter
from pathlib import Path

from analyze import LOGIN, TRANSFER, check_ledger, percentile, read_samples

STEPS = 32                                            # slices of the ramp, each with a few more users than the last
# JMeter counts whole milliseconds: single ones at the start, then boxes about 25% wider than the last.
EDGES = [0, 1, 2, 3, 4, 5, 6, 8] + [round(10 ** (i / 10)) for i in range(10, 36)]


def picture_of(samples):
    times = sorted(s["ms"] for s in samples)
    boxes = Counter(min(len(EDGES) - 1, bisect_right(EDGES, ms)) - 1 for ms in times)
    return {**{f"p{p}_ms": round(percentile(times, p), 1) for p in (50, 95, 99)}, "counts": [boxes[j] for j in range(len(EDGES) - 1)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path)
    parser.add_argument("--no-ledger", action="store_true")
    args = parser.parse_args()

    samples = sorted(read_samples(args.results), key=lambda s: s["start"])
    joined = [s["start"] for s in samples if s["label"] == LOGIN]
    measured = [s for s in samples if s["label"] != LOGIN]
    begin, width = joined[0], (joined[-1] - joined[0]) / STEPS          # after the last one nobody joins any more
    steps = []
    for i in range(STEPS):
        start = begin + i * width
        part = [s for s in measured if start <= s["start"] < start + width]
        if not part:
            continue
        steps.append({
            "users": sum(t < start + width for t in joined), "requests": len(part), "errors": sum(not s["ok"] for s in part),
            "rps": round(len(part) / width * 1000, 1),
            "transfers": picture_of([s for s in part if s["label"] == TRANSFER] or part),
            "balances": picture_of([s for s in part if s["label"] != TRANSFER] or part),
        })
    best = max(s["rps"] for s in steps)
    knee = next(s for s in steps if s["rps"] >= 0.9 * best)
    last, failed = steps[-1], [s for s in measured if not s["ok"]]
    ledger = None if args.no_ledger else check_ledger(samples)
    result = {
        "users": len(joined), "seconds": round((measured[-1]["end"] - begin) / 1000), "requests": len(measured),
        "errors": len(failed), "why": Counter(s["why"] for s in failed).most_common(3), "best_rps": best, "knee": knee, "last": last,
        "slowest_ms": max(s["ms"] for s in measured), "ledger": ledger, "edges_ms": EDGES, "steps": steps,
    }
    args.results.with_name("limit.json").write_text(json.dumps(result) + "\n", encoding="utf-8")

    text = [
        "# How far can BillPay go?", "",
        f"I took out every pause and let {len(joined)} users join one by one. {len(measured):,} requests, {len(failed):,} errors.", "",
        f"* **Speed.** The app comes within 10% of its best speed with {knee['users']} users. The best was {best:,.0f} requests per second.",
        f"* **Waiting.** With {last['users']} users, half of the transfers wait {last['transfers']['p50_ms']:g} ms and more, "
        f"while half of the balances are there after {last['balances']['p50_ms']:g} ms.",
        "* **Why.** Transfers are written one after the other, because one lock protects the balances. "
        "Reading does not need the lock, so it stays fast.", "",
    ]
    if ledger:
        safe = "Nothing is missing from the ledger." if ledger.get("money_verdict") == "PASS" else "FAIL, money is missing from the ledger."
        text[-1:] = [f"* **Money.** {ledger.get('error') or safe}", ""]
    text += ["| Users | Requests/s | Balance p50 | Balance p95 | Transfer p50 | Transfer p95 | Errors |", "|---|---|---|---|---|---|---|"]
    text += [f"| {s['users']} | {s['rps']:,.0f} | {s['balances']['p50_ms']:g} ms | {s['balances']['p95_ms']:g} ms | "
             f"{s['transfers']['p50_ms']:g} ms | {s['transfers']['p95_ms']:g} ms | {s['errors']} |" for s in steps]
    args.results.with_name("limit.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    print("\n".join(text[:8]))
    if ledger and ("error" in ledger or ledger["money_verdict"] != "PASS"):
        sys.exit("The ledger is not in balance, or it could not be read.")


if __name__ == "__main__":
    main()
