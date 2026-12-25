"""Bug hunt: do the tests notice when the bank breaks?

Coverage says which lines ran, not whether a test would notice a wrong result. So this script plants the bugs of
ci/bugs.json one at a time into a temporary copy of app/, runs the API suite against that copy, and writes down which
tests failed. A bug that no test notices is a hole in the suite. Then the quality gate judges the same report: a bug that
is caught and released anyway is a hole in the gate. The real code is never touched.

  python ci/bug_hunt.py                          all bugs
  python ci/bug_hunt.py --only B03 --only B07    some bugs
  python ci/bug_hunt.py --check                  only look whether every bug still fits the code

Exit code 0: every bug was caught and blocked. 1: at least one was missed or released. 2: the hunt itself is broken, for example when a `find`
text is no longer in the code, when the healthy app does not pass its own tests, or when a broken copy does not start.
"""
import argparse
import datetime
import json
import os
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ci"))
import quality_gate  # noqa: E402  (the path must be set first)


class HuntBroken(Exception):
    pass


def locate(bug, root):
    """Finds the one place the bug goes. Returns path, text, position and line number, or stops the hunt."""
    path = os.path.join(root, *bug["file"].split("/"))
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        raise HuntBroken(f"{bug['id']}: file not found: {bug['file']}") from None
    if "\n" in bug["find"] or bug["find"] == bug["replace"]:
        raise HuntBroken(f"{bug['id']}: `find` must be on one line and differ from `replace`")
    start = 0
    if bug.get("after"):      # the same line can be there twice: look only behind this text
        if text.count(bug["after"]) != 1:
            raise HuntBroken(f"{bug['id']}: `after` is {text.count(bug['after'])} times in {bug['file']}, not once: {bug['after']}")
        start = text.index(bug["after"])
    where = text.find(bug["find"], start)
    if where < 0:
        raise HuntBroken(f"{bug['id']}: `find` is no longer in {bug['file']}: {bug['find']}")
    if not bug.get("after") and text.count(bug["find"]) != 1:
        raise HuntBroken(f"{bug['id']}: `find` is {text.count(bug['find'])} times in {bug['file']}, not once: {bug['find']}")
    return path, text, where, text.count("\n", 0, where) + 1


def fresh_copy(work):
    app = os.path.join(work, "app")
    shutil.rmtree(app, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "app"), app, ignore=shutil.ignore_patterns("*.db*", "__pycache__"))


def plant(bug, work):
    path, text, where, _ = locate(bug, work)
    text = text[:where] + bug["replace"] + text[where + len(bug["find"]):]
    try:
        compile(text, bug["file"], "exec")
    except SyntaxError as e:
        raise HuntBroken(f"{bug['id']}: the planted bug is not valid Python: {e}") from None
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def run_suite(work, port, maven):
    """Starts the copy, runs the API suite against it, stops it. Returns the counts of the JUnit report."""
    env = dict(os.environ, BILLPAY_HOST="127.0.0.1", BILLPAY_PORT=str(port), BILLPAY_URL=f"http://127.0.0.1:{port}",
               BILLPAY_DB=os.path.join(work, "hunt.db"), BILLPAY_DATA=os.path.join(work, "test-data"),
               BILLPAY_PASSWORD=secrets.token_hex(12), BILLPAY_TEST_KEY=secrets.token_hex(12), PYTHONUNBUFFERED="1")
    reports = os.path.join(work, "api-tests", "target", "surefire-reports")
    shutil.rmtree(reports, ignore_errors=True)
    with open(os.path.join(work, "app.log"), "w", encoding="utf-8") as log:
        app = subprocess.Popen([sys.executable, os.path.join(work, "app", "server.py")], cwd=work, env=env, stdout=log, stderr=log)
        try:
            for _ in range(60):
                if app.poll() is not None:
                    raise HuntBroken(f"the app stopped at once, see {log.name}")
                try:
                    with urllib.request.urlopen(f"{env['BILLPAY_URL']}/api/health", timeout=2):
                        break
                except OSError:
                    time.sleep(0.5)
            else:
                raise HuntBroken(f"the app did not come up, see {log.name}")
            with open(os.path.join(work, "maven.log"), "w", encoding="utf-8") as out:
                subprocess.run([*maven, "-B", "-ntp", "-f", os.path.join(work, "api-tests", "pom.xml").replace("\\", "/"), "test",
                                "-Dmaven.test.failure.ignore=true"], env=env, stdout=out, stderr=out, check=False)
        finally:
            app.terminate()
            app.wait(10)
    counts = quality_gate.read_junit(os.path.join(reports, "junitreports"))
    if not counts["tests"]:
        raise HuntBroken(f"the suite wrote no JUnit report, see {os.path.join(work, 'maven.log')}")
    return counts


def verdict(counts, limits):
    """What the quality gate says about this API report: the percentage alone, and all its rules for the suite together."""
    only_api = {**limits, "min_tests": {}, "must_pass": {"API": limits["must_pass"]["API"]}}
    rate, critical = quality_gate.judge({"API": counts}, None, only_api)["rules"][:2]
    return {"pass_rate": round(rate["value"], 2), "rate_blocks": not rate["ok"], "critical_failed": critical["limit"] - critical["value"],
            "blocked": not (rate["ok"] and critical["ok"])}


def names(failures):
    every = {f["test"].split("[")[0].split("(")[0] for f in failures}
    return sorted({n for n in every if not n.endswith(".")} or every)      # a setup that broke has no name, the tests say more


def markdown(result):
    unfinished = result["planned"] - result["total"]
    lines = ["# Bug hunt", "", *([f"**Not finished: {unfinished} bugs were not tried.**", ""] if unfinished else []),
             f"I planted {result['total']} bugs into a copy of the app, one at a time. The API suite caught {result['caught']} of {result['total']}.",
             f"On the healthy app the same {result['healthy']['tests']} tests all pass.", "",
             f"Then the quality gate judged each of these reports. It blocks {result['blocked']} of {result['total']}. The pass rate alone would block "
             f"only {result['blocked_by_rate']}, because most bugs break one, two or three tests. The rule about the critical tests stops the others.", "",
             "| Bug | What goes wrong | Place | Result | Caught by | Pass rate | The rate alone | My gate |", "|---|---|---|---|---|---|---|---|"]
    for b in result["bugs"]:
        by = b["caught_by"]
        shown = ", ".join(f"`{n}`" for n in by[:3]) + (f" and {len(by) - 3} more" if len(by) > 3 else "")
        lines.append(f"| {b['id']} {b['name']} | {b['story']} | `{b['file']}:{b['line']}` | {'caught' if b['caught'] else '**MISSED**'} | {shown or 'no test'} | "
                     f"{quality_gate.shown(b['pass_rate'])} | {'blocks' if b['rate_blocks'] else 'releases it'} | {'**blocks**' if b['blocked'] else '**RELEASES IT**'} |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--bugs", default=os.path.join(ROOT, "ci", "bugs.json"))
    p.add_argument("--only", action="append", default=[], metavar="ID")
    p.add_argument("--check", action="store_true", help="only check that every bug still fits the code")
    p.add_argument("--port", type=int, default=8096)
    p.add_argument("--work", help="folder for the copy (default: a temporary folder)")
    p.add_argument("--out", default=os.path.join(ROOT, "ci", "bug-hunt"))
    p.add_argument("--maven", default="mvn", help="the Maven command, with anything that must stand before it")
    a = p.parse_args()

    with open(a.bugs, encoding="utf-8") as f:
        bugs = json.load(f)
    with open(os.path.join(ROOT, "ci", "gate.json"), encoding="utf-8") as f:
        limits = json.load(f)
    unknown = set(a.only) - {b["id"] for b in bugs}
    if unknown:
        raise HuntBroken(f"no such bug: {', '.join(sorted(unknown))}")
    bugs = [b for b in bugs if not a.only or b["id"] in a.only]
    lines = {b["id"]: locate(b, ROOT)[3] for b in bugs}      # all of them first, so an outdated bug costs no test time
    print(f"{len(bugs)} bugs fit the code", flush=True)
    if a.check:
        return 0

    work = os.path.abspath(a.work or tempfile.mkdtemp(prefix="bug-hunt-"))
    os.makedirs(work, exist_ok=True)
    maven = shlex.split(a.maven)
    maven[0] = shutil.which(maven[0]) or maven[0]      # finds mvn.cmd on Windows
    shutil.copytree(os.path.join(ROOT, "api-tests"), os.path.join(work, "api-tests"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("target", ".allure"))
    shutil.copytree(os.path.join(ROOT, "test-data"), os.path.join(work, "test-data"), dirs_exist_ok=True)

    fresh_copy(work)
    started = time.time()
    healthy = run_suite(work, a.port, maven)
    if healthy["failed"] or healthy["skipped"]:
        raise HuntBroken("the healthy app does not pass its own tests, so the hunt would prove nothing: " + ", ".join(names(healthy["failures"])))
    result = {"date": datetime.date.today().isoformat(), "planned": len(bugs), "total": 0, "caught": 0, "blocked": 0, "blocked_by_rate": 0,
              "healthy": {"tests": healthy["tests"], "failed": 0, "seconds": round(time.time() - started, 1)}, "bugs": []}
    print(f"healthy app: {healthy['tests']} tests pass in {result['healthy']['seconds']} s", flush=True)

    for bug in bugs:
        started = time.time()
        fresh_copy(work)
        plant(bug, work)
        try:
            counts = run_suite(work, a.port, maven)
        except HuntBroken as e:
            raise HuntBroken(f"{bug['id']}: {e}") from None
        caught_by = names(counts["failures"])
        gate = verdict(counts, limits)
        result["total"] += 1
        result["caught"] += bool(caught_by)
        result["blocked"] += gate["blocked"]
        result["blocked_by_rate"] += gate["rate_blocks"]
        result["bugs"].append({"id": bug["id"], "name": bug["name"], "story": bug["story"], "file": bug["file"], "line": lines[bug["id"]],
                               "find": bug["find"], "replace": bug["replace"], "caught": bool(caught_by), "caught_by": caught_by, "failed": counts["failed"], **gate,
                               "seconds": round(time.time() - started, 1)})
        print(f"{bug['id']}  {'caught' if caught_by else 'MISSED'}  {bug['name']}  ({counts['failed']} tests failed, "
              f"{'gate blocks' if gate['blocked'] else 'GATE RELEASES IT'}{'' if gate['rate_blocks'] else ', the pass rate alone would not'})", flush=True)
        os.makedirs(a.out, exist_ok=True)      # after every bug, so a stopped hunt keeps what it found
        with open(os.path.join(a.out, "results.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        with open(os.path.join(a.out, "results.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(markdown(result))

    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(markdown(result))
    print(f"\n{result['caught']} of {result['total']} bugs caught, {result['blocked']} blocked by the gate, "
          f"{result['blocked_by_rate']} by the pass rate alone. Results: {a.out}")
    if not a.work:
        shutil.rmtree(work, ignore_errors=True)
    return 0 if result["caught"] == result["blocked"] == result["total"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except HuntBroken as e:
        print(f"THE HUNT IS BROKEN: {e}", file=sys.stderr)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title=Bug hunt broken::{e}")
        sys.exit(2)
