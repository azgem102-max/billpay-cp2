"""Tests for the masking tool.   python -m unittest discover -s test-data -p "test_*.py" -v

The planted values are made while the tests run, so this file holds nothing for the scan to find.
"""
import base64
import contextlib
import csv
import io
import json
import os
import re
import sys
import tempfile
import time
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_customers as gen
import mask_data as tool

FORMATS = {
    "full_name": r"Customer \d{4}",
    "national_id": r"[12]\d{9}",
    "mobile": r"05XXXX\d{4}",
    "email": r"user\d{6}@example\.com",
    "iban": r"SA00\d{20}",
}


class RawFile(unittest.TestCase):
    """The invented customers must look real enough, or masking them proves nothing."""

    def setUp(self):
        self.raw = gen.make_customers()

    def test_same_200_customers_every_time(self):
        self.assertEqual(200, len(self.raw))
        self.assertEqual(self.raw, gen.make_customers())

    def test_ids_and_ibans_have_right_check_digits(self):
        for r in self.raw:
            self.assertTrue(gen.luhn_ok(r["national_id"]), r)
            self.assertTrue(gen.iban_ok(r["iban"]), r)

    def test_values_come_from_ranges_that_belong_to_nobody(self):
        for r in self.raw:
            self.assertRegex(r["national_id"], r"^[12]9\d{8}$")
            self.assertRegex(r["mobile"], r"^052\d{7}$")
            self.assertRegex(r["iban"], r"^SA\d{2}99\d{18}$")
            self.assertRegex(r["email"], r"@example\.com$")

    def test_some_names_are_in_arabic(self):
        self.assertEqual(40, sum(bool(re.search(r"[\u0600-\u06ff]", r["full_name"])) for r in self.raw))


class Masking(unittest.TestCase):
    def setUp(self):
        self.raw = gen.make_customers()
        self.masked = tool.mask_rows(self.raw)

    def test_no_raw_value_is_left(self):
        text = json.dumps(self.masked, ensure_ascii=False)
        for r in self.raw:
            for field in FORMATS:
                self.assertNotIn(r[field], text)

    def test_nobody_becomes_somebody_else(self):
        for _ in range(25):                    # the key is random, so once would prove little
            masked = tool.mask_rows(self.raw)
            for field in FORMATS:
                self.assertEqual(200, len({r[field] for r in masked}), field)

    def test_format_is_kept(self):
        for before, after in zip(self.raw, self.masked):
            for field, pattern in FORMATS.items():
                self.assertRegex(after[field], f"^{pattern}$")
            self.assertEqual(before["national_id"][0], after["national_id"][0])
            for field in ("national_id", "mobile", "iban"):
                self.assertEqual(len(before[field]), len(after[field]))

    def test_masked_ids_and_ibans_can_never_be_real(self):
        for _ in range(25):                    # one IBAN in 97 passed mod-97 before this was fixed
            for r in tool.mask_rows(self.raw):
                self.assertFalse(gen.luhn_ok(r["national_id"]), r)
                self.assertFalse(gen.iban_ok(r["iban"]), r)

    def test_keys_that_join_the_tables_do_not_change(self):
        for before, after in zip(self.raw, self.masked):
            self.assertEqual((before["customer_id"], before["username"]), (after["customer_id"], after["username"]))

    def test_same_value_gets_the_same_mask_within_a_run(self):
        rows = [dict(self.raw[0]), dict(self.raw[0], customer_id="201")]
        a, b = tool.mask_rows(rows)
        self.assertEqual([a[f] for f in FORMATS], [b[f] for f in FORMATS])

    def test_a_second_run_cannot_be_matched_with_the_first(self):
        again = tool.mask_rows(self.raw)
        self.assertNotEqual([r["iban"] for r in self.masked], [r["iban"] for r in again])

    def test_the_check_notices_a_bad_result(self):
        self.assertEqual([], tool.problems(self.raw, self.masked))
        merged = [dict(r, iban=self.masked[0]["iban"]) for r in self.masked]
        self.assertIn("different customers got the same iban", tool.problems(self.raw, merged))
        leaked = [dict(self.masked[0], email=self.raw[0]["email"])] + self.masked[1:]
        self.assertIn("an original email is still there", tool.problems(self.raw, leaked))

    def test_full_format_stops_instead_of_repeating_a_name(self):
        m = tool.Masker()
        m._used = {("full_name", f"Customer {n:04d}") for n in range(10000)}
        with self.assertRaises(SystemExit):
            m.mask("full_name", "One too many")


class Scan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.raw_path = os.path.join(self.dir, "customers.raw.csv")
        gen.write(self.raw_path)
        self.raw = gen.make_customers()
        self.target = os.path.join(self.dir, "reports")
        os.mkdir(self.target)
        self.put("ok.txt", "all fine")

    def put(self, name, content):
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        with open(os.path.join(self.target, name), "wb") as f:
            f.write(data)

    def scan(self, *more, path=None):
        """Returns (exit code, output). The scan leaves with a message when it fails, which is exit code 1."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                tool.main(["--raw", self.raw_path, "scan", path or self.target,
                           "--comparison", os.path.join(self.dir, "before-after.json"), *more])
            except SystemExit as e:
                return (e.code if isinstance(e.code, int) else 1), out.getvalue() + str(e.code)
        return 0, out.getvalue()

    def assertCaught(self, text, what):
        self.put("planted.txt", text)
        code, out = self.scan()
        self.assertEqual(1, code, f"not caught: {what}")
        self.assertIn(what, out)

    def test_clean_folder_passes(self):
        self.assertEqual(0, self.scan()[0])

    def test_every_raw_field_is_caught(self):
        for field in FORMATS:
            with self.subTest(field):
                self.assertCaught(f'{{"x":"{self.raw[7][field]}"}}', field)

    def test_other_spellings_are_caught(self):
        r = self.raw[4]                                            # an Arabic name
        iban = " ".join(r["iban"][i:i + 4] for i in range(0, 24, 4))
        latin = next(c["full_name"] for c in self.raw if c["full_name"].isascii())
        for text, field in [(json.dumps(r["full_name"]), "full_name"), (iban, "iban"), (latin.lower(), "full_name"),
                            (f'{r["mobile"][:3]}.{r["mobile"][3:6]}.{r["mobile"][6:]}', "mobile"),
                            (r["full_name"].encode("ascii", "xmlcharrefreplace").decode(), "full_name"),
                            ("+966 " + r["mobile"][1:3] + " " + r["mobile"][3:6] + " " + r["mobile"][6:], "mobile"),
                            (r["email"].upper(), "email"), (r["email"].replace("@", "%40"), "email")]:
            with self.subTest(text):
                self.assertCaught(text, field)

    def test_raw_value_inside_a_zip_inside_a_zip_is_caught(self):
        def zipped(name, data):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(name, data)
            return b.getvalue()
        inner = zipped("trace.network", self.raw[3]["iban"])
        self.put("trace.zip", zipped("inner.zip", inner))
        code, out = self.scan()
        self.assertEqual(1, code)
        self.assertIn("trace.zip!inner.zip!trace.network", out)
        os.remove(os.path.join(self.target, "trace.zip"))
        self.put("index.html", b'<script>x="data:application/zip;base64,' + base64.b64encode(inner) + b'"</script>')
        self.assertEqual(1, self.scan()[0], "a zip inside an HTML report was missed")

    def test_picture_written_as_text_is_read_quickly(self):
        email = self.raw[2]["email"]
        self.put("report.html", "A" * 600_000 + email + "A" * 600_000)      # also: an e-mail with letters stuck to both sides
        start = time.monotonic()
        self.assertEqual(1, self.scan()[0])
        self.assertLess(time.monotonic() - start, 5)

    def test_utf16_log_is_read(self):
        self.put("log.txt", ("ID " + self.raw[0]["national_id"]).encode("utf-16"))
        self.assertEqual(1, self.scan()[0])

    def test_somebody_who_is_not_in_the_raw_file_is_caught_by_shape(self):
        self.assertCaught("id " + gen.with_check_digit("10" + "4" * 7), "shaped like a real national_id")
        self.assertCaught("id " + gen.with_check_digit("24" + "1" * 7), "shaped like a real national_id")
        self.assertCaught("to " + gen.make_iban("80" + "7" * 18), "shaped like a real iban")
        self.assertCaught("call 05" + "5" * 8, "shaped like a real mobile")
        self.assertCaught("call +9665" + "5" * 8, "shaped like a real mobile")

    def test_shape_only_works_without_the_raw_file(self):
        os.remove(self.raw_path)
        self.assertEqual(1, self.scan()[0], "a missing raw file must not pass quietly")
        self.assertEqual(0, self.scan("--shape-only")[0])
        self.put("planted.txt", self.raw[0]["iban"])
        self.assertEqual(1, self.scan("--shape-only")[0])

    def test_normal_test_output_is_no_false_alarm(self):
        good_id = gen.with_check_digit("10" + "4" * 7)
        wrong_id = good_id[:-1] + str((int(good_id[-1]) + 1) % 10)
        self.put("results.json", "\n".join([
            json.dumps(tool.mask_rows(self.raw)), wrong_id, "TR" + good_id, "BP" + good_id,       # references
            "0." + good_id, good_id + "123", "1766664000", "1766664000123",                      # fractions, times
            "sha256:a" + good_id + "f", "SA00" + "9" * 20, "2026-11-01T05:55:55.555Z", "10,000.00", "055.1234567"]))
        code, out = self.scan()
        self.assertEqual(0, code, out)

    def test_values_are_not_printed_in_full(self):
        self.put("planted.txt", self.raw[0]["iban"])
        self.assertNotIn(self.raw[0]["iban"], self.scan()[1])

    def test_nothing_to_scan_is_a_failure(self):
        empty = os.path.join(self.dir, "empty")
        os.mkdir(empty)
        self.assertEqual(1, self.scan(path=empty)[0])
        self.assertEqual(1, self.scan(path=os.path.join(self.dir, "missing"))[0])

    def test_comparison_may_show_its_own_customers_and_nobody_else(self):
        masked = os.path.join(self.dir, "customers.masked.csv")
        with contextlib.redirect_stdout(io.StringIO()):
            tool.main(["--raw", self.raw_path, "mask", "--out", masked])
            tool.main(["--raw", self.raw_path, "compare", "1", "2", "5", "--masked", masked, "--out", self.dir])
        with open(os.path.join(self.dir, "before-after.md"), encoding="utf-8") as f:
            page = f.read()
        for i in (0, 1, 4):
            for field in FORMATS:
                self.assertIn(self.raw[i][field], page)
        self.put("before-after.md", page)
        self.assertEqual(0, self.scan()[0])
        self.put("before-after.md", page + self.raw[9]["mobile"])
        self.assertEqual(1, self.scan()[0], "another customer was let through")
        self.put("before-after.md", page)
        self.put("other.html", page)
        self.assertEqual(1, self.scan()[0], "the values are allowed in the comparison files only")
        self.assertEqual(0, self.scan("--shows-comparison", "other.html")[0])
        self.assertEqual(0, self.scan("--shows-comparison", "other.html", "--shape-only")[0])


class CommittedFiles(unittest.TestCase):
    """The files that the app and the suites really load."""

    def setUp(self):
        with open(tool.MASKED, encoding="utf-8", newline="") as f:
            self.rows = list(csv.DictReader(f))

    def test_masked_file_follows_the_contract(self):
        self.assertEqual(gen.FIELDS, list(self.rows[0]))
        self.assertEqual([(str(n), f"customer{n:03d}") for n in range(1, 201)],
                         [(r["customer_id"], r["username"]) for r in self.rows])
        self.assertEqual([], tool.problems(gen.make_customers(), self.rows))
        for r in self.rows:
            for field, pattern in FORMATS.items():
                self.assertRegex(r[field], f"^{pattern}$")

    def test_seed_ibans_are_masked_and_not_in_the_csv(self):
        with open(os.path.join(HERE, "seed.sql"), encoding="utf-8") as f:
            ibans = re.findall(r"SA\d+", f.read())
        self.assertEqual(1, len(ibans))
        self.assertRegex(ibans[0], f"^{FORMATS['iban']}$")
        self.assertNotIn(ibans[0], [r["iban"] for r in self.rows])


if __name__ == "__main__":
    unittest.main()
