"""The quality gate. Exit code 0 lets the pipeline go on, exit code 1 stops it.

  python ci/quality_gate.py --suite API=reports/api --suite UI=reports/ui --coverage coverage.json

Rules, with the limits in ci/gate.json:
  1. Each suite passes at least 95% of its tests. The suites are judged one by one, because in a shared
     percentage a big suite hides the failures of a small one.
  2. The critical tests all pass: sign in, access and everything that moves money. A bank that pays twice breaks
     3 of 83 tests, which is 96.4%, so the percentage alone would release it.
  3. No test got lost. A suite with fewer tests than planned is blocked, even when the rest passes.
  4. The suites together run at least 70% of the app's code.
  5. Every --check NAME=OUTCOME is "success", for example the scan for raw personal data in the reports.
A missing, empty or broken report counts as a failure: no evidence, no release.
"""
import argparse
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET


def read_junit(folder):
    """Counts the tests in every JUnit XML file under a folder, and notes for each one if it passed."""
    out = {"tests": 0, "failed": 0, "skipped": 0, "failures": [], "cases": []}
    for path in sorted(glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True)):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as e:      # a suite that was killed half way leaves a cut file
            return {"tests": 0, "failed": 0, "skipped": 0, "cases": [],
                    "failures": [{"test": os.path.basename(path), "message": f"broken report: {e}"}]}
        if root.tag not in ("testsuites", "testsuite"):
            continue
        for case in root.iter("testcase"):
            name = f"{(case.get('classname') or '').split('.')[-1]}.{case.get('name')}".lstrip(".")
            bad = case.find("failure") if case.find("failure") is not None else case.find("error")
            skipped = bad is None and case.find("skipped") is not None
            out["tests"] += 1
            out["cases"].append({"test": name, "passed": bad is None and not skipped})
            if bad is not None:
                out["failed"] += 1
                text = (bad.get("message") or bad.text or "").strip()
                out["failures"].append({"test": name, "message": text.splitlines()[0][:200] if text else ""})
            elif skipped:
                out["skipped"] += 1
    return out


def read_coverage(path):
    """Percent of covered lines from `coverage json`, or None when the report is missing or broken."""
    try:
        with open(path, encoding="utf-8") as f:
            return float(json.load(f)["totals"]["percent_covered"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def passed(counts):
    return counts["tests"] - counts["failed"] - counts["skipped"]      # a skipped test proves nothing, so it is not passed


def critical_rule(name, cases, wanted):
    """Every wanted test must pass. "TransferTests" means the whole class, "BillsTests.payIt" one test with all its
    data rows. A name that did not run at all is a failure too."""
    tests = good = 0
    trouble = []
    for w in wanted:
        results = [c["passed"] for c in cases if c["test"] == w or c["test"].startswith((w + ".", w + ": "))]
        tests, good = tests + len(results), good + sum(results)
        if not results:
            trouble.append(f"{w} did not run")
        elif not all(results):
            trouble.append(f"{w}: {sum(results)} of {len(results)}")
    return {"rule": f"{name} critical tests", "value": good, "limit": tests, "kind": "all", "ok": not trouble,
            "detail": ", ".join(trouble) or "sign in and money, one failure is enough to block"}


def judge(suites, coverage, limits, checks=None):
    """suites: {name: counts}. coverage: percent or None. checks: {name: outcome of the step}."""
    rules = []
    for name, s in suites.items():
        good = passed(s)
        rate = 100 * good / s["tests"] if s["tests"] else None
        rules.append({"rule": f"{name} pass rate", "value": rate, "limit": limits["min_pass_rate"],
                      "ok": rate is not None and rate >= limits["min_pass_rate"],
                      "detail": f"{good} of {s['tests']} passed, {s['failed']} failed, {s['skipped']} skipped" if s["tests"] else "no report"})
    for name, wanted in limits.get("must_pass", {}).items():
        rules.append(critical_rule(name, suites.get(name, {}).get("cases", []), wanted))
    for name, planned in limits.get("min_tests", {}).items():
        found = suites.get(name, {}).get("tests", 0)
        rules.append({"rule": f"{name} tests in the report", "value": found, "limit": planned, "kind": "count", "ok": found >= planned,
                      "detail": "no test got lost" if found >= planned else f"{planned - found} missing"})
    rules.append({"rule": "Code coverage", "value": coverage, "limit": limits["min_coverage"],
                  "ok": coverage is not None and coverage >= limits["min_coverage"],
                  "detail": "lines and branches of app/ that both suites ran together" if coverage is not None else "no report"})
    for name, outcome in (checks or {}).items():
        rules.append({"rule": name, "value": None, "limit": None, "ok": outcome == "success",
                      "detail": "checked, nothing found" if outcome == "success" else f"the check ended as: {outcome or 'not run'}"})
    tests = sum(s["tests"] for s in suites.values())
    good = sum(passed(s) for s in suites.values())
    return {"passed": all(r["ok"] for r in rules), "rules": rules,
            "pooled_pass_rate": 100 * good / tests if tests else None}


def shown(v):
    return "none" if v is None else f"{int(v * 10 + 1e-9) / 10:.1f}%"      # cut, not rounded: 94.96 must not look like 95.0


def result_text(rule):
    if rule.get("kind") == "all":
        return f"{rule['value']} of {rule['limit']}"
    if rule.get("kind") == "count":
        return str(rule["value"])
    return shown(rule["value"]) if rule["limit"] is not None else ("clean" if rule["ok"] else "not clean")


def needs_text(rule):
    if rule.get("kind") == "all":
        return "all of them"
    if rule.get("kind") == "count":
        return f"at least {rule['limit']}"
    return f"at least {rule['limit']}%" if rule["limit"] is not None else "clean"


def summary(result, suites):
    """The Markdown page that GitHub shows on the run."""
    word = "PASSED" if result["passed"] else "BLOCKED"
    after = "The pipeline goes on to Deploy to SIT." if result["passed"] else "The pipeline stops here. Deploy to SIT is skipped."
    lines = [f"## Quality gate: {word}", "", after, "",
             "| Rule | Result | Needed | Verdict | Detail |", "|---|---|---|---|---|"]
    for r in result["rules"]:
        lines.append(f"| {r['rule']} | {result_text(r)} | {needs_text(r)} | {'pass' if r['ok'] else '**FAIL**'} | {r['detail']} |")
    lines += ["", f"All tests in one percentage: {shown(result['pooled_pass_rate'])}. For information only, it is not a rule."]
    failures = [(n, f) for n, s in suites.items() for f in s["failures"]]
    if failures:
        lines += ["", f"### Failed tests ({len(failures)})", "", "| Suite | Test | Message |", "|---|---|---|"]
        for name, f in failures:
            message = f["message"].replace("|", "\\|").replace("<", "&lt;")
            lines.append(f"| {name} | {f['test']} | {message} |")
    return "\n".join(lines) + "\n"


def pair(text):
    name, _, value = text.partition("=")
    return name, value


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--suite", action="append", required=True, metavar="NAME=FOLDER")
    p.add_argument("--coverage", required=True)
    p.add_argument("--check", action="append", default=[], metavar="NAME=OUTCOME")
    p.add_argument("--limits", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.json"))
    p.add_argument("--out", default="")
    a = p.parse_args()
    with open(a.limits, encoding="utf-8") as f:
        limits = json.load(f)
    suites = {n: read_junit(folder) for n, folder in map(pair, a.suite)}
    result = judge(suites, read_coverage(a.coverage), limits, dict(map(pair, a.check)))
    result["suites"] = suites

    print(f"QUALITY GATE {'PASSED' if result['passed'] else 'BLOCKED'}\n")
    for r in result["rules"]:
        print(f"  {'ok  ' if r['ok'] else 'FAIL'}  {r['rule']:<25}{result_text(r):>9}   needs {needs_text(r):<14} {r['detail']}")
    print(f"\n  All tests in one percentage: {shown(result['pooled_pass_rate'])} (for information, not a rule)")
    for name, s in suites.items():
        for f in s["failures"]:
            print(f"\n  {name}: {f['test']}\n      {f['message']}")
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary(result, suites))
    if os.environ.get("GITHUB_ACTIONS"):
        for r in result["rules"]:
            if not r["ok"]:
                print(f"::error title=Quality gate blocked::{r['rule']}: {result_text(r)}, needs {needs_text(r)} ({r['detail']})")
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
