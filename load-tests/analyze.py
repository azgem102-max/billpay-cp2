"""Turns a JMeter results file into a verdict: summary.json, summary.md and exit code 1 when a limit is broken.

    python load-tests/analyze.py load-tests/results/results.jtl

Right after the run, with the app still up, it also asks GET /api/test/ledger whether all the money is still there.
BILLPAY_URL and BILLPAY_TEST_KEY say where. --no-ledger skips that check, for example for an old results file.
"""
import argparse
import csv
import json
import math
import os
import sys
import urllib.request
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

LOGIN = "POST /api/login (not measured)"
TRANSFER = "POST /api/transfers"
BUCKET_SECONDS = 2
BUCKETS = 40


def percentile(ordered, p):
    """The method of JMeter's dashboard: position p * (n + 1), then a straight line between the two neighbours."""
    position = p / 100 * (len(ordered) + 1)
    if position < 1:
        return ordered[0]
    if position >= len(ordered):
        return ordered[-1]
    low = ordered[int(position) - 1]
    return low + (position - int(position)) * (ordered[int(position)] - low)


def read_samples(path):
    with open(path, encoding="utf-8", newline="") as f:
        return [
            {
                "label": r["label"],
                "start": int(r["timeStamp"]),
                "ms": int(r["elapsed"]),
                "end": int(r["timeStamp"]) + int(r["elapsed"]),
                "ok": r["success"] == "true",
                "code": r["responseCode"],
                "why": r["failureMessage"] or r["responseMessage"],
                "user": r["threadName"],
            }
            for r in csv.DictReader(f)
        ]


def stats(samples):
    times = sorted(s["ms"] for s in samples)
    errors = sum(not s["ok"] for s in samples)
    seconds = (max(s["end"] for s in samples) - min(s["start"] for s in samples)) / 1000
    return {
        "requests": len(times),
        "seconds": round(seconds, 1),
        "errors": errors,
        "error_percent": round(100 * errors / len(times), 3),
        "throughput_rps": round(len(times) / max(seconds, 0.001), 2),
        "mean_ms": round(sum(times) / len(times), 1),
        "min_ms": times[0],
        **{f"p{p}_ms": round(percentile(times, p), 1) for p in (50, 90, 95, 99)},
        "max_ms": times[-1],
    }


def bucket_edges(top):
    """About 40 steps that grow by the same factor. Times are whole milliseconds, so no step is smaller than 1 ms."""
    def build(factor):
        edges = [0, 1]
        while len(edges) <= BUCKETS:
            edges.append(max(edges[-1] + 1, round(edges[-1] * factor)))
        return edges

    factor = 1.0
    while build(factor)[-1] <= top:
        factor += 0.005
    return build(factor)


def time_series(measured, everyone, t0, seconds, cpu):
    """One row per second. A user is active from the start of their sign in to the end of their last answer."""
    stay = {}
    for s in everyone:
        first, last = stay.get(s["user"], (s["start"], s["end"]))
        stay[s["user"]] = (min(first, s["start"]), max(last, s["end"]))
    by_second = defaultdict(list)
    for s in measured:
        by_second[(s["start"] - t0) // 1000].append(s)
    rows = []
    for t in range(seconds):
        now, here = t0 + t * 1000, by_second[t]
        times = sorted(s["ms"] for s in here)
        row = {
            "t": t,
            "users": sum(a < now + 1000 and b >= now for a, b in stay.values()),
            "requests": len(here),
            "p50": round(percentile(times, 50), 1) if times else None,
            "p95": round(percentile(times, 95), 1) if times else None,
            "errors": sum(not s["ok"] for s in here),
        }
        if cpu:
            row["cpu_percent"] = cpu.get(t)
        rows.append(row)
    return rows


def histogram(measured, t0, seconds):
    edges = bucket_edges(max(s["ms"] for s in measured))
    columns = math.ceil(seconds / BUCKET_SECONDS)
    counts = defaultdict(lambda: [[0] * (len(edges) - 1) for _ in range(columns)])
    for s in measured:
        row = next(i for i, edge in enumerate(edges[1:]) if s["ms"] < edge)
        counts[s["label"]][(s["start"] - t0) // 1000 // BUCKET_SECONDS][row] += 1
    return {
        "about": "counts[endpoint][time bucket][response time bucket]; bucket i holds edges_ms[i] <= ms < edges_ms[i + 1]",
        "bucket_seconds": BUCKET_SECONDS,
        "edges_ms": edges,
        "counts": dict(sorted(counts.items())),
    }


def read_cpu(path, t0):
    """Lines of `time in ms, processor time in ms, memory in KB`, one per second, written by the workflow."""
    lines = [line.split(",") for line in Path(path).read_text().split()]
    rows = [[int(x) for x in line] for line in lines if len(line) == 3 and all(line)]
    cpu = {
        (now[0] - t0) // 1000: round(100 * (now[1] - before[1]) / max(now[0] - before[0], 1), 1)
        for before, now in pairwise(rows)
    }
    return cpu, {"memory_first_mb": round(rows[0][2] / 1024, 1), "memory_last_mb": round(rows[-1][2] / 1024, 1)}


def judge(rule, limit, value):
    return "PASS" if (value <= limit if rule == "at most" else value >= limit) else "FAIL"


def check_ledger(samples):
    url = os.environ.get("BILLPAY_URL", "http://127.0.0.1:8085").rstrip("/") + "/api/test/ledger"
    request = urllib.request.Request(url, headers={"X-Test-Key": os.environ.get("BILLPAY_TEST_KEY", "")})  # noqa: S310 (own test app)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:  # noqa: S310
            ledger = json.load(answer, parse_float=Decimal)
    except OSError as error:
        return {"error": f"{url} did not answer: {error}"}
    now = Decimal(ledger["total_balance"]) + Decimal(ledger["paid_to_billers"])
    lost = Decimal(ledger["opening_total"]) - now
    transfers = [s for s in samples if s["label"] == TRANSFER]
    good = sum(s["ok"] for s in transfers)
    extra = ledger["transfers"] - good
    if extra == 0:
        note = "Every transfer in the ledger has its successful request, and the other way round."
    elif 0 < extra <= len(transfers) - good:
        note = (f"The ledger has {extra} more. JMeter marked {len(transfers) - good} transfers as failed, "
                "and the app had already booked these before the answer was rejected or lost.")
    else:
        note = f"Not explained: {abs(extra)} {'more' if extra > 0 else 'fewer'} in the ledger than JMeter saw."
    return {
        **{k: float(v) if isinstance(v, Decimal) else v for k, v in ledger.items()},
        "money_lost": float(lost),
        "money_verdict": "PASS" if lost == 0 else "FAIL",
        "successful_transfer_requests": good,
        "count_difference": extra,
        "count_note": note,
        "count_verdict": "PASS" if 0 <= extra <= len(transfers) - good else "FAIL",
    }


def hold_window(series):
    top = max(r["users"] for r in series)
    full = [r["t"] for r in series if r["users"] == top]
    return top, full[0], full[-1] + 1


def write_findings(result, measured, t0):
    """Plain sentences made from the numbers of this run, so that they can never disagree with the tables."""
    total, endpoints, hold = result["total"], result["endpoints"], result["hold"]
    found = []

    if len(endpoints) > 1:
        slow, fast = sorted(endpoints, key=lambda k: -endpoints[k]["p95_ms"])[:2]
        a, b = endpoints[slow], endpoints[fast]
        times = a["p95_ms"] / max(b["p95_ms"], 1)
        found.append({
            "title": f"{slow} is the slower endpoint" if times >= 1.2 else "Both endpoints cost about the same",
            "detail": f"p95 is {a['p95_ms']:g} ms for {slow} and {b['p95_ms']:g} ms for {fast}.",
            "recommendation": f"Look at {slow} first when the app has to become faster." if times >= 1.2
            else "Look at what they share, such as the server and the database connection, before one endpoint.",
        })

    slice_s = max((hold["to_s"] - hold["from_s"]) // 5, 1)

    def part(a, b):
        times = sorted(s["ms"] for s in measured if a <= (s["start"] - t0) / 1000 < b)
        return percentile(times, 95) if times else 0

    first, last = part(hold["from_s"], hold["from_s"] + slice_s), part(hold["to_s"] - slice_s, hold["to_s"])
    noise = abs(last - first) < max(5, first / 4)      # a few milliseconds up or down mean nothing
    word = "steady" if noise else "slower" if last > first else "faster"
    result["hold"].update(p95_first_part_ms=round(first, 1), p95_last_part_ms=round(last, 1), part_s=slice_s)
    found.append({
        "title": "The app stayed steady under full load" if word == "steady" else f"The app became {word} during the full load",
        "detail": f"p95 was {first:.0f} ms in the first {slice_s} s with all users and {last:.0f} ms in the last {slice_s} s.",
        "recommendation": "Run it longer and check the growing tables for a missing index." if word == "slower"
        else "A run of an hour or more is still needed to rule out a slow leak.",
    })

    limit = percentile(sorted(s["ms"] for s in measured), 99)
    tail = [s for s in measured if s["ms"] > limit]
    if len(tail) >= 20:
        busy = Counter((s["start"] - t0) // 1000 for s in tail)
        few = sum(n for _, n in busy.most_common(5))
        share = 100 * few / len(tail)
        found.append({
            "title": "The slowest answers come in bursts" if share >= 50 else "The slowest answers are spread over the run",
            "detail": f"p99 is {total['p99_ms']:g} ms against a p50 of {total['p50_ms']:g} ms, and the slowest answer took "
                      f"{total['max_ms']} ms. The five worst seconds hold {few} of the {len(tail)} answers above p99, "
                      f"the worst of them second {busy.most_common(1)[0][0]}.",
            "recommendation": "Compare those seconds with the app's log: a burst means that all requests waited for one thing."
            if share >= 50 else "No single event explains them, so look at waiting for the database lock.",
        })

    app = f" The app used {hold['cpu_percent']:g}% of one processor core at full load." if hold.get("cpu_percent") else ""
    waiting = 100 * total["mean_ms"] * hold["throughput_rps"] / 1000 / result["max_users"]
    found.append({
        "title": "The users set the pace, not the app" if waiting < 20 else "The app sets the pace",
        "detail": f"At full load a user spent {waiting:.1f}% of the time waiting for an answer and the rest reading or typing. "
                  f"The app answered {hold['throughput_rps']:g} requests per second.{app}",
        "recommendation": "This run does not show where the app breaks. Raise -Jusers in steps (up to 192) to find it."
        if waiting < 20 else "More users will only wait longer. Remove the bottleneck before adding load.",
    })

    login = result["login"]
    if login:
        times = login["p50_ms"] / max(total["p50_ms"], 1)
        if times >= 3:
            found.append({
                "title": "Signing in is the most expensive request",
                "detail": f"A typical sign in took {login['p50_ms']:g} ms, {times:.0f} times a typical measured request. "
                          "Part of that is the new connection and the password hash, which is slow on purpose. "
                          "Each user signs in once, so it is outside the criteria.",
                "recommendation": "Test a sign in rush on its own, with everybody arriving in the same minute.",
            })
    return found


def markdown(r):
    t = r["total"]
    out = [f"# BillPay load test: {r['verdict']}", "", r["executive_summary"], "", "## Pass criteria", "",
           "| Criterion | Limit | Measured | Result |", "|---|---|---|---|"]
    out += [f"| {c['label']} | {c['rule']} {c['limit']} {c['unit']} | {c['value']:g} {c['unit']} | **{c['verdict']}** |" for c in r["criteria"]]
    out += ["", "## Response times", "",
            "| | Requests | Requests/s | Errors | p50 | p90 | p95 | p99 | Slowest |", "|---|---|---|---|---|---|---|---|---|"]
    rows = [*r["endpoints"].items(), ("**Total**", t)] + ([(LOGIN, r["login"])] if r["login"] else [])
    out += [f"| {name} | {s['requests']} | {s['throughput_rps']:g} | {s['error_percent']:g}% | {s['p50_ms']:g} ms | {s['p90_ms']:g} ms "
            f"| {s['p95_ms']:g} ms | {s['p99_ms']:g} ms | {s['max_ms']} ms |" for name, s in rows]
    if r["failures"]:
        out += ["", "## Failed requests", "", "| Count | Request | Reason |", "|---|---|---|"]
        out += [f"| {f['count']} | {f['label']} | {f['code']}: {f['reason']} |".replace("\n", " ") for f in r["failures"]]
    out += ["", "## Is all the money still there?", ""]
    ledger = r["ledger"]
    if ledger and "error" in ledger:
        out += [f"**FAIL.** {ledger['error']}"]
    elif ledger:
        out += ["| Check | Result |", "|---|---|",
                f"| Balances {ledger['total_balance']:,.2f} + paid to billers {ledger['paid_to_billers']:,.2f} = opening total "
                f"{ledger['opening_total']:,.2f} | **{ledger['money_verdict']}** |",
                f"| {ledger['transfers']} transfers in the ledger, {ledger['successful_transfer_requests']} successful requests. "
                f"{ledger['count_note']} | **{ledger['count_verdict']}** |"]
    else:
        out += ["Not checked (`--no-ledger`)."]
    out += ["", "## Findings", ""]
    out += [f"{i}. **{f['title']}.** {f['detail']} {f['recommendation']}" for i, f in enumerate(r["findings"], 1)]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("jtl")
    parser.add_argument("--out", help="folder for the summary, normally the folder of the results file")
    parser.add_argument("--server-stats", help="processor and memory of the app, one line per second")
    parser.add_argument("--no-ledger", action="store_true")
    args = parser.parse_args()

    samples = read_samples(args.jtl)
    measured = [s for s in samples if s["label"] != LOGIN]
    logins = [s for s in samples if s["label"] == LOGIN]
    if not measured:
        sys.exit("No measured request in this file. Look at jmeter.log: did the sign in work?")

    t0 = min(s["start"] for s in samples)
    seconds = (max(s["start"] for s in samples) - t0) // 1000 + 1
    cpu, memory = read_cpu(args.server_stats, t0) if args.server_stats else ({}, {})
    series = time_series(measured, samples, t0, seconds, cpu)
    top, begin, end = hold_window(series)
    during = [s for s in measured if begin <= (s["start"] - t0) / 1000 < end]
    busy = [cpu[t] for t in range(begin, end) if t in cpu]

    total = stats(measured)
    config = json.loads((Path(__file__).resolve().parent / "criteria.json").read_text(encoding="utf-8"))
    criteria = [{**c, "value": total[c["id"]], "verdict": judge(c["rule"], c["limit"], total[c["id"]])} for c in config["criteria"]]
    reasons = Counter((s["label"], s["code"], s["why"]) for s in samples if not s["ok"])
    result = {
        "started_at_ms": t0,
        "seconds": seconds,
        "max_users": top,
        "criteria": criteria,
        "total": total,
        "endpoints": {k: stats([s for s in measured if s["label"] == k]) for k in sorted({s["label"] for s in measured})},
        "login": stats(logins) if logins else None,
        "hold": {"from_s": begin, "to_s": end, "requests": len(during), "throughput_rps": round(len(during) / (end - begin), 2),
                 **({"cpu_percent": round(sum(busy) / len(busy), 1), **memory} if busy else {})},
        "failures": [{"count": n, "label": k[0], "code": k[1], "reason": k[2]} for k, n in reasons.most_common(10)],
        "ledger": None if args.no_ledger else check_ledger(samples),
    }
    result["findings"] = write_findings(result, measured, t0)

    broken = [c["label"] for c in criteria if c["verdict"] == "FAIL"]
    ledger = result["ledger"]
    if ledger:
        for check, name in (("money_verdict", "Money in the ledger"), ("count_verdict", "Transfers in the ledger")):
            if ledger.get(check) != "PASS":
                broken.append(name)
    if failed := sum(not s["ok"] for s in logins):
        broken.append(f"Sign in ({failed} failed)")
    result["verdict"] = "FAIL" if broken else "PASS"
    if not ledger or "error" in ledger:
        money = " The ledger was not checked."
    elif ledger["money_verdict"] == "PASS":
        money = f" All the money is still there after {ledger['transfers']} transfers."
    else:
        money = f" {ledger['money_lost']:,.2f} SAR is missing from the ledger."
    result["executive_summary"] = (
        f"With up to {top} customers at the same time, BillPay answered {total['requests']} requests in {total['seconds']:.0f} seconds: "
        f"{total['throughput_rps']:g} per second, 95% of them within {total['p95_ms']:g} ms, {total['error_percent']:g}% errors. "
        + ("It meets every criterion." if not broken else "It does not pass: " + ", ".join(broken) + ".") + money)
    result["series"] = series
    result["histogram"] = histogram(measured, t0, seconds)

    out = Path(args.out or Path(args.jtl).parent)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    (out / "summary.md").write_text(markdown(result), encoding="utf-8")
    print(markdown(result))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
