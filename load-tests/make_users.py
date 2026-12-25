"""Writes users.csv, the 192 load customers (9 to 200), from test-data/customers.masked.csv."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "test-data" / "customers.masked.csv"

with SOURCE.open(encoding="utf-8-sig", newline="") as source:
    rows = [r for r in csv.DictReader(source) if int(r["customer_id"]) >= 9]

with (HERE / "users.csv").open("w", encoding="utf-8", newline="") as target:
    out = csv.writer(target, lineterminator="\n")
    out.writerow(["username", "account_id", "iban"])
    out.writerows([r["username"], int(r["customer_id"]) * 1000 + 1, r["iban"]] for r in rows)

print(f"users.csv: {len(rows)} customers")
