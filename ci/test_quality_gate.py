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


def suite(tests, failed=0, skipped=0):
    return {"tests": tests, "failed": failed, "skipped": skipped, "failures": []}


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

    def junit(self, name, good, bad=0):
        cases = "".join(f'<testcase classname="a.B" name="ok{i}"/>' for i in range(good))
        cases += "".join(f'<testcase classname="a.B" name="bad{i}"><failure message="m"/></testcase>' for i in range(bad))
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

    def test_a_cut_report_counts_as_no_report(self):
        self.write("cut/r.xml", '<testsuite><testcase name="a"/>')
        self.assertEqual(gate.read_junit(os.path.join(self.tmp.name, "cut"))["tests"], 0)

    def test_the_command_lets_a_good_build_through(self):
        code, _, page = self.run_gate(self.junit("api", 100), self.junit("ui", 20), 88.2)
        self.assertEqual(code, 0)
        self.assertIn("Quality gate: PASSED", page)

    def test_the_command_stops_a_bad_build(self):
        code, out, page = self.run_gate(self.junit("api", 949, 51), self.junit("ui", 20), 69.9)
        self.assertEqual(code, 1)
        self.assertIn("Deploy to SIT is skipped", page)
        self.assertIn("::error title=Quality gate blocked::API pass rate: 94.9%, needs at least 95%", out)
        self.assertIn("::error title=Quality gate blocked::Code coverage: 69.9%, needs at least 70%", out)

    def test_the_command_stops_when_a_file_is_missing(self):
        code, out, _ = self.run_gate(self.junit("api", 100), os.path.join(self.tmp.name, "nothing"), None)
        self.assertEqual(code, 1)
        self.assertEqual(out.count("::error"), 2)


if __name__ == "__main__":
    unittest.main()
