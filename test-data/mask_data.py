"""Masks customer data before it reaches a test environment, and proves that nothing raw got through.

  python test-data/mask_data.py mask                  customers.raw.csv -> customers.masked.csv
  python test-data/mask_data.py compare [ID ...]      writes before-after.md and .json (customers 1 2 5)
  python test-data/mask_data.py scan PATH [PATH ...]  exit 1 if personal data is found in files or folders

Every replacement comes from HMAC-SHA256 with a random key. The key lives only in memory: when the
program ends nobody can work the originals back out, or repeat the same masking. Within one run the
same value always gets the same replacement, and two different values never share one.
Python 3.11+, standard library only.
"""
import argparse
import base64
import csv
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import sys
import zipfile
from urllib.parse import quote

from make_customers import iban_ok, luhn_ok

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "customers.raw.csv")
MASKED = os.path.join(HERE, "customers.masked.csv")
FIELDS = {   # field: (technique, what the tests still need from it)
    "full_name": ("Replaced with a neutral name and a keyed number", "A readable name that is different for every customer"),
    "national_id": ("Replaced with keyed digits, check digit broken", "10 digits, first digit kept (1 citizen, 2 resident)"),
    "mobile": ("Replaced: 4 digits hidden, 4 keyed digits", "10 characters starting with 05; cannot receive an SMS"),
    "email": ("Replaced with a keyed address", "A valid address on a domain that never delivers"),
    "iban": ("Replaced with keyed digits, check digits 00", "SA and 24 characters; never valid, so no real transfer"),
}


# ---------------------------------------------------------------- mask

class Masker:
    """One masking run. The key is made here and is never written or printed."""

    def __init__(self):
        self._key = secrets.token_bytes(32)
        self._given, self._used = {}, set()

    def _digits(self, field, value, n, attempt):
        h = hmac.new(self._key, f"{field}:{attempt}:{value}".encode(), hashlib.sha256).hexdigest()
        return str(int(h, 16))[-n:]

    def _candidate(self, field, value, attempt):
        d = lambda n: self._digits(field, value, n, attempt)
        if field == "full_name":
            return "Customer " + d(4)
        if field == "national_id":
            out = value[0] + d(9)
            # A real Saudi ID ends in a check digit. Break it, so the result can never be a person's ID.
            return out if not luhn_ok(out) else out[:-1] + str((int(out[-1]) + 1) % 10)
        if field == "mobile":
            return "05XXXX" + d(4)
        if field == "email":
            return "user" + d(6) + "@example.com"
        # Banks only use check digits 02 to 98, so 00 is never a real account. One in 97 would still pass a
        # simple mod-97 check, so those get another last digit.
        out = "SA00" + d(20)
        return out if not iban_ok(out) else out[:-1] + str((int(out[-1]) + 1) % 10)

    def mask(self, field, value):
        if field not in FIELDS or not value:
            return value
        if (field, value) not in self._given:
            for attempt in range(1000):          # taken already? try again, so two people never become one
                new = self._candidate(field, value, attempt)
                if (field, new) not in self._used:
                    break
            else:
                sys.exit(f"MASKING FAILED: too many different values in {field} for its masked format.")
            self._given[field, value] = new
            self._used.add((field, new))
        return self._given[field, value]


def read(path):
    if not os.path.exists(path):
        sys.exit(f"{path} is missing. Make it with: python test-data/make_customers.py")
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def mask_rows(raw):
    m = Masker()
    return [{k: m.mask(k, v) for k, v in row.items()} for row in raw]


def problems(raw, masked):
    """Checks the result itself, instead of trusting the code above."""
    found = []
    if len(raw) != len(masked) or not raw:
        found.append("the number of customers changed, or there are none")
    for field in FIELDS:
        before, after = [r[field] for r in raw], [r[field] for r in masked]
        if len(set(before)) != len(set(after)):
            found.append(f"different customers got the same {field}")
        if set(filter(None, before)) & set(after):
            found.append(f"an original {field} is still there")
    return found


def cmd_mask(args):
    raw = read(args.raw)
    masked = mask_rows(raw)
    if problems(raw, masked):
        sys.exit("MASKING FAILED: " + "; ".join(problems(raw, masked)))
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(raw[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(masked)
    print(f"Masked {len(raw)} customers, {len(FIELDS)} personal fields each: {os.path.basename(args.out)}")


# ---------------------------------------------------------------- compare

def cmd_compare(args):
    raw = {r["customer_id"]: r for r in read(args.raw)}
    masked = {r["customer_id"]: r for r in read(args.masked)}
    ids = args.ids or ["1", "2", "5"]
    if any(i not in raw or i not in masked for i in ids):
        sys.exit("COMPARE FAILED: no such customer.")
    data = {
        "note": "The 'before' values are invented by make_customers.py. They belong to nobody.",
        "customers_masked": len(masked),
        "fields": [{"field": k, "technique": t, "kept_for_tests": n} for k, (t, n) in FIELDS.items()],
        "customers": [{"customer_id": int(i), "values": [
            {"field": k, "before": raw[i][k], "after": masked[i][k]} for k in FIELDS]} for i in ids],
    }
    with open(os.path.join(args.out, "before-after.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    md = ["# Before and after masking", "",
          f"{len(ids)} of the {len(masked)} customers. {data['note']}",
          "Written by `python test-data/mask_data.py compare`.", ""]
    for c in data["customers"]:
        md += [f"## Customer {c['customer_id']}", "", "| Field | Before | After |", "|---|---|---|"]
        md += [f"| {v['field']} | {v['before']} | {v['after']} |" for v in c["values"]] + [""]
    md += ["## How each field is masked", "", "| Field | Technique | What the tests still get |", "|---|---|---|"]
    md += [f"| {k} | {t} | {n} |" for k, (t, n) in FIELDS.items()]
    with open(os.path.join(args.out, "before-after.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md) + "\n")
    print(f"Wrote before-after.md and before-after.json for customers {', '.join(ids)}")


# ---------------------------------------------------------------- scan

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", ".allure", ".ruff_cache", "__pycache__"}
SKIP_FILES = (".jar", ".exe")                                                  # downloaded programs
SHOWN = ("before-after.md", "before-after.json")
ZIP_IN_HTML = re.compile(r"data:application/zip;base64,([A-Za-z0-9+/=]+)")     # Playwright reports
DIGIT_RUN = re.compile(r"(?<!\d)\d{10,24}(?!\d)")
SEPARATED = re.compile(r"(?<=\d)[ \-](?=\d)")
AT = re.compile(r"@|%40")
IBAN = re.compile(r"(?<![A-Za-z0-9])SA\d{2}(?:[ -]?\d{4}){5}(?![A-Za-z0-9])", re.I)
MOBILE = re.compile(r"(?<![\w.+-])(?:(?:\+|00)?966[ -]?|0)5\d(?:[ -]?\d{3}[ -]?\d{4}|\.\d{3}\.\d{4})(?![\w-]|\.\d)")
# 15 to 19 is left out: those ten digits are nearly always a time in seconds (years 2017 to 2033).
NATIONAL_ID = re.compile(r"(?<![\w.+-])(?:1[0-4]|2\d)\d{8}(?![\w-]|\.\d)")


def decode(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):          # PowerShell writes logs in UTF-16
        return data.decode("utf-16", "ignore")
    return data.decode("utf-8", "ignore")


def texts_in(name, data):
    """The text of one file, and of everything inside it when it is a zip or a report that holds one."""
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                yield from texts_in(f"{name}!{n}", z.read(n))
        return
    text = decode(data)
    yield name, text
    for i, m in enumerate(ZIP_IN_HTML.finditer(text), start=1):
        yield from texts_in(f"{name}!embedded{i}", base64.b64decode(m.group(1) + "=="))


def texts(path, skip):
    if os.path.isdir(path):
        for base, dirs, names in os.walk(path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for n in sorted(names):
                if not n.endswith(SKIP_FILES):
                    yield from texts(os.path.join(base, n), skip)
    elif os.path.realpath(path) not in skip:
        try:
            with open(path, "rb") as f:
                data = f.read()
        except FileNotFoundError:          # a running test removed it since the folder was listed
            return
        yield from texts_in(path, data)


class Finder:
    """Looks for the raw values themselves, and for anything shaped like a real one."""

    def __init__(self, raw):
        self.raw = {f: {r[f] for r in raw if r[f]} for f in FIELDS}
        self.emails = {e.lower() for e in self.raw["email"]}
        self.numbers = {v: ("national_id", v) for v in self.raw["national_id"]}
        for v in self.raw["mobile"]:
            self.numbers.update({v: ("mobile", v), "966" + v[1:]: ("mobile", v), "00966" + v[1:]: ("mobile", v)})
        for v in self.raw["iban"]:
            self.numbers.update({v[2:]: ("iban", v), v[4:]: ("iban", v)})
        # Arabic letters are often written as \u0639 in JSON, %D8%B9 in links and &#1593; in XML.
        self.names = [(v, spelled.lower()) for v in self.raw["full_name"]
                      for spelled in {v, json.dumps(v)[1:-1], quote(v), v.replace(" ", "+"),
                                  v.encode("ascii", "xmlcharrefreplace").decode()}]

    def find(self, text):
        small = text.lower()
        hits = {("full_name", v) for v, spelled in self.names if spelled in small}
        # Only the letters around each @ are read: a pattern for a whole address needs minutes for a picture written as text.
        for m in AT.finditer(text):
            near = f"{text[max(0, m.start() - 64):m.start()]}@{text[m.end():m.end() + 64]}".lower()
            hits |= {("email", e) for e in self.emails if e in near}
        for t in (text, SEPARATED.sub("", text)):
            hits |= {self.numbers[m] for m in DIGIT_RUN.findall(t) if m in self.numbers}
        known = {v for _, v in hits}
        plain = lambda v: re.sub(r"[ .+-]", "", v).upper()
        for m in map(plain, IBAN.findall(text)):
            if iban_ok(m) and m not in known:
                hits.add(("shaped like a real iban", m))
        for m in NATIONAL_ID.findall(text):
            if luhn_ok(m) and m not in known:
                hits.add(("shaped like a real national_id", m))
        for m in map(plain, MOBILE.findall(text)):
            if "0" + m[-9:] not in known:
                hits.add(("shaped like a real mobile", m))
        return hits


def shown_values(path):
    """The few invented 'before' values that the comparison prints on purpose."""
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {v["before"] for c in json.load(f)["customers"] for v in c["values"]}


def cmd_scan(args):
    raw = [] if args.shape_only else read(args.raw)
    finder, shown = Finder(raw), shown_values(args.comparison)
    files, found = 0, []
    for p in args.paths:
        if not os.path.exists(p):
            sys.exit(f"SCAN FAILED: {p} does not exist.")
        for name, text in texts(p, {os.path.realpath(args.raw)}):
            files += 1
            hits = finder.find(text)
            if os.path.basename(name) in SHOWN + tuple(args.shows_comparison):
                hits = {h for h in hits if h[1] not in shown}
            found += [(name, field, value) for field, value in sorted(hits)]
    print(f"Scanned {files} files for {len(raw) * len(FIELDS)} raw values and for anything shaped like a real "
          f"ID, mobile or IBAN: {len(found)} found.")
    for name, field, value in found[:50]:
        print(f"  {name}: {field} {value[:4]}...")     # never print the whole value into a log
    if not files:
        sys.exit("SCAN FAILED: there was nothing to scan.")
    if found:
        sys.exit("SCAN FAILED: personal data got out.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--raw", default=RAW, help="the raw file (default: customers.raw.csv next to this script)")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("mask")
    s.add_argument("--out", default=MASKED)
    s.set_defaults(run=cmd_mask)
    s = sub.add_parser("compare")
    s.add_argument("ids", nargs="*")
    s.add_argument("--masked", default=MASKED)
    s.add_argument("--out", default=HERE, help="folder")
    s.set_defaults(run=cmd_compare)
    s = sub.add_parser("scan")
    s.add_argument("paths", nargs="+")
    s.add_argument("--comparison", default=os.path.join(HERE, SHOWN[1]))
    s.add_argument("--shape-only", action="store_true",
                   help="for a machine that may not have the raw file: look only for real-looking values")
    s.add_argument("--shows-comparison", action="append", default=[], metavar="FILENAME",
                   help="another file, such as a report page, that may show the values in before-after.json")
    s.set_defaults(run=cmd_scan)
    args = p.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")      # Arabic names must not break a Windows console
    main()
