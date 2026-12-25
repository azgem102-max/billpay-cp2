"""The gate decides about every release, so it is tested too: python -m unittest discover -s ci -v"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quality_gate as gate  # noqa: E402  (the path must be set first)

LIMITS = {"min_pass_rate": 95, "min_coverage": 70}
with open(os.path.join(HERE, "gate.json"), encoding="utf-8") as file:
    REAL = json.load(file)      # the real limits, for the tests that run the real command
MUST_PASS = REAL["must_pass"]


def suite(tests, failed=0, skipped=0):
    return {"tests": tests, "failed": failed, "skipped": skipped, "failures": [], "cases": []}


class GateRules(unittest.TestCase):
    def passed(self, api, ui, coverage, checks=None):
        return gate.judge({"API": api, "UI": ui}, coverage, LIMITS, checks)["passed"]

    def test_everything_good_passes(self):
        self.assertTrue(self.passed(suite(141), suite(14), 90.8, {"Raw personal data": "success"}))

    def test_exactly_on_the_limits_passes(self):
        self.assertTrue(self.passed(suite(100, failed=5), suite(20, failed=1), 70))

    def test_just_below_the_pass_rate_is_blocked(self):
        self.assertFalse(self.passed(suite(1000, failed=51), suite(14), 90))

    def test_just_below_the_coverage_is_blocked(self):
        self.assertFalse(self.passed(suite(141), suite(14), 69.9))

    def test_a_big_suite_cannot_hide_a_small_one(self):
        r = gate.judge({"API": suite(141, failed=2), "UI": suite(14, failed=1)}, 90, LIMITS)
        self.assertGreater(r["pooled_pass_rate"], 95)
        self.assertFalse(r["passed"])

    def test_skipped_tests_do_not_count_as_passed(self):
        self.assertFalse(self.passed(suite(141), suite(14, skipped=1), 90))

    def test_a_missing_report_is_blocked(self):
        self.assertFalse(self.passed(suite(141), suite(0), 90))
        self.assertFalse(self.passed(suite(141), suite(14), None))

    def test_a_check_that_failed_or_never_ran_is_blocked(self):
        for outcome in ("failure", "skipped", "cancelled", ""):
            self.assertFalse(self.passed(suite(141), suite(14), 90, {"Raw personal data": outcome}), outcome)

    def test_a_rate_is_never_rounded_up(self):
        self.assertEqual(gate.shown(94.96), "94.9%")
        self.assertEqual(gate.shown(95.0), "95.0%")


class CriticalTests(unittest.TestCase):
    """One broken money test is 98.7% of 78, so the percentage alone would let it through."""
    LIMITS = dict(LIMITS, must_pass={"API": ["TransfersTest", "LoginTest", "BillersTest.payIt"]})

    def judge(self, **changed):
        """20 transfer tests, 9 login tests, 40 about billers and one of those that pays. A test can break or remove some."""
        good = {**{f"TransfersTest.t{i}": 1 for i in range(20)}, **{f"LoginTest.t{i}": 1 for i in range(9)},
                **{f"BillersTest.t{i}": 1 for i in range(40)}, "BillersTest.payIt: small": 1, "BillersTest.payIt: big": 1}
        good.update({k.replace("__", ".").replace("_row_", ": "): v for k, v in changed.items()})
        cases = [{"test": name, "passed": bool(v)} for name, v in good.items() if v is not None]
        bad = sum(not c["passed"] for c in cases)
        return gate.judge({"API": {"tests": len(cases), "failed": bad, "skipped": 0, "failures": [], "cases": cases}}, 90, self.LIMITS)

    def test_all_critical_tests_pass(self):
        self.assertTrue(self.judge()["passed"])

    def test_one_broken_money_test_blocks_although_the_rate_is_fine(self):
        r = self.judge(TransfersTest__t3=0)
        self.assertGreater(r["rules"][0]["value"], 98)
        self.assertTrue(r["rules"][0]["ok"])
        self.assertFalse(r["passed"])
        self.assertEqual((gate.result_text(r["rules"][1]), r["rules"][1]["detail"]), ("30 of 31", "TransfersTest: 19 of 20"))

    def test_the_same_failure_in_another_class_is_left_to_the_percentage(self):
        self.assertTrue(self.judge(BillersTest__t7=0)["passed"])

    def test_one_named_test_can_be_critical_with_each_of_its_rows(self):
        r = self.judge(BillersTest__payIt_row_big=0)
        self.assertFalse(r["passed"])
        self.assertEqual(r["rules"][1]["detail"], "BillersTest.payIt: 1 of 2")

    def test_a_critical_class_that_never_ran_blocks(self):
        r = self.judge(**{f"LoginTest__t{i}": None for i in range(9)})
        self.assertFalse(r["passed"])
        self.assertEqual(r["rules"][1]["detail"], "LoginTest did not run")

    def test_a_lost_test_blocks_although_all_others_pass(self):
        limits = dict(LIMITS, min_tests={"API": 78})
        self.assertTrue(gate.judge({"API": suite(78)}, 90, limits)["passed"])
        r = gate.judge({"API": suite(77)}, 90, limits)
        self.assertFalse(r["passed"])
        self.assertEqual((gate.result_text(r["rules"][1]), gate.needs_text(r["rules"][1]), r["rules"][1]["detail"]), ("77", "at least 78", "1 missing"))

    def test_every_critical_name_is_a_real_test(self):
        for name, folder in (("API", "api-tests/src/test/java/com/billpay/api/tests"), ("UI", "ui-tests/src/test/java/com/billpay/ui/tests")):
            for critical in MUST_PASS[name]:
                group, _, test = critical.partition(".")
                with open(os.path.join(HERE, "..", *folder.split("/"), f"{group}.java"), encoding="utf-8") as f:
                    self.assertIn(f"public void {test}(" if test else "@Test(", f.read(), critical)


class Reports(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def junit(self, name, good, bad=0, bad_class="Other"):
        """A report in which every critical class ran. The failures are in another class unless the test asks for more."""
        critical = [c.partition(".") for c in MUST_PASS[name.upper()]]
        cases = "".join(f'<testcase classname="a.{c}" name="{test or "ok"}: {i}"/>' for i in range(good) for c, _, test in [critical[i % len(critical)]])
        cases += "".join(f'<testcase classname="a.{bad_class}" name="bad{i}"><failure message="m"/></testcase>' for i in range(bad))
        self.write(f"{name}/TEST-{name}.xml", f'<testsuite name="{name}">{cases}</testsuite>')
        return os.path.join(self.tmp.name, name)

    def run_gate(self, api, ui, percent):
        """Runs the real command, the way the pipeline does, and returns exit code, output and job summary."""
        cover = self.write("coverage.json", json.dumps({"totals": {"percent_covered": percent}})) if percent else "missing.json"
        page = os.path.join(self.tmp.name, "summary.md")
        env = dict(os.environ, GITHUB_STEP_SUMMARY=page, GITHUB_ACTIONS="true")
        done = subprocess.run([sys.executable, os.path.join(HERE, "quality_gate.py"), "--suite", f"API={api}", "--suite", f"UI={ui}",
                               "--coverage", cover, "--check", "Raw personal data=success"], capture_output=True, text=True, env=env)
        with open(page, encoding="utf-8") as f:
            return done.returncode, done.stdout, f.read()

    def test_counts_junit_results(self):
        self.write("r/r.xml", '<testsuites><testsuite><testcase name="a"/><testcase classname="x.Y" name="b"><failure message="m"/></testcase>'
                              '<testcase name="c"><skipped/></testcase></testsuite></testsuites>')
        got = gate.read_junit(os.path.join(self.tmp.name, "r"))
        self.assertEqual((got["tests"], got["failed"], got["skipped"]), (3, 1, 1))
        self.assertEqual(got["failures"], [{"test": "Y.b", "message": "m"}])
        self.assertEqual([c["passed"] for c in got["cases"]], [True, False, False])

    def test_a_cut_report_counts_as_no_report(self):
        self.write("cut/r.xml", '<testsuite><testcase name="a"/>')
        self.assertEqual(gate.read_junit(os.path.join(self.tmp.name, "cut"))["tests"], 0)

    def test_the_command_lets_a_good_build_through(self):
        code, _, page = self.run_gate(self.junit("api", 100), self.junit("ui", 29), 88.2)
        self.assertEqual(code, 0)
        self.assertIn("Quality gate: PASSED", page)

    def test_the_command_stops_a_bad_build(self):
        code, out, page = self.run_gate(self.junit("api", 949, 51), self.junit("ui", 29), 69.9)
        self.assertEqual(code, 1)
        self.assertIn("Deploy to SIT is skipped", page)
        self.assertIn("::error title=Quality gate blocked::API pass rate: 94.9%, needs at least 95%", out)
        self.assertIn("::error title=Quality gate blocked::Code coverage: 69.9%, needs at least 70%", out)

    def test_the_command_stops_for_one_critical_test(self):
        code, out, _ = self.run_gate(self.junit("api", 100), self.junit("ui", 28, 1, "TransferTests"), 88.2)
        self.assertEqual(code, 1)
        self.assertIn("ok    UI pass rate                 96.5%", out)      # the percentage alone is happy
        self.assertEqual(out.count("::error"), 1)
        self.assertIn("::error title=Quality gate blocked::UI critical tests: 28 of 29, needs all of them (TransferTests: 5 of 6)", out)

    def test_the_command_stops_when_a_file_is_missing(self):
        code, out, _ = self.run_gate(self.junit("api", 100), os.path.join(self.tmp.name, "nothing"), None)
        self.assertEqual(code, 1)
        self.assertEqual(out.count("::error"), 4)      # pass rate, critical tests, number of tests and coverage


if __name__ == "__main__":
    unittest.main()
