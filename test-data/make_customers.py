"""Makes customers.raw.csv: 200 INVENTED customers that look like an export from production.

  python test-data/make_customers.py              writes test-data/customers.raw.csv
  python test-data/make_customers.py OTHER.csv    writes it somewhere else

No real person's data was used. The seed is fixed, so everybody gets the same file.
The values have the right shape and right check digits, because that is what masking has to
deal with, but they are built from ranges that should belong to nobody:
  - names are common first, father and family names put together at random; one in five is in Arabic letters
  - national IDs start with 19 (citizen) or 29 (resident), far above the numbers in use today
  - mobiles start with 052
  - e-mails are on example.com, a domain reserved for examples
  - IBANs use bank code 99 instead of a real bank's code such as 80
"""
import csv
import os
import random
import sys

SEED = 20261101
ROWS = 200
FIELDS = ["customer_id", "username", "full_name", "national_id", "mobile", "email", "iban"]
FIRST = [("Mohammed", "محمد"), ("Abdullah", "عبدالله"), ("Khalid", "خالد"), ("Fahad", "فهد"), ("Saad", "سعد"),
         ("Turki", "تركي"), ("Faisal", "فيصل"), ("Omar", "عمر"), ("Yousef", "يوسف"), ("Majed", "ماجد"),
         ("Noura", "نورة"), ("Sarah", "سارة"), ("Reem", "ريم"), ("Huda", "هدى"), ("Maha", "مها"),
         ("Lama", "لمى"), ("Amal", "أمل"), ("Hessa", "حصة"), ("Abeer", "عبير"), ("Dana", "دانة")]
FATHER = FIRST[:10]
FAMILY = [("Alqahtani", "القحطاني"), ("Alotaibi", "العتيبي"), ("Alharbi", "الحربي"), ("Alghamdi", "الغامدي"),
          ("Alzahrani", "الزهراني"), ("Alshehri", "الشهري"), ("Aldosari", "الدوسري"), ("Almutairi", "المطيري"),
          ("Alshammari", "الشمري"), ("Alanazi", "العنزي"), ("Alsubaie", "السبيعي"), ("Almalki", "المالكي")]


def luhn_ok(number):
    """True when the last digit is the right check digit of a Saudi national ID or resident ID."""
    total = 0
    for i, c in enumerate(reversed(number)):
        d = int(c) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def with_check_digit(first_nine):
    return next(first_nine + str(d) for d in range(10) if luhn_ok(first_nine + str(d)))


def iban_ok(iban):
    """True when the two digits after SA pass the ISO 13616 mod-97 check."""
    return int(iban[4:] + "2810" + iban[2:4]) % 97 == 1       # S = 28, A = 10


def make_iban(bank_and_account):
    return f"SA{98 - int(bank_and_account + '281000') % 97:02d}{bank_and_account}"


def make_customers(rows=ROWS, seed=SEED):
    rnd = random.Random(seed)
    combos = [(a, b, c) for a in FIRST for b in FATHER for c in FAMILY if a != b]
    people = []
    for n, (first, father, family) in enumerate(rnd.sample(combos, rows), start=1):
        script = 1 if n % 5 == 0 else 0
        kind = "29" if rnd.random() < 0.25 else "19"
        digits = lambda k: "".join(rnd.choice("0123456789") for _ in range(k))
        people.append({
            "customer_id": str(n),
            "username": f"customer{n:03d}",
            "full_name": " ".join(part[script] for part in (first, father, family)),
            "national_id": with_check_digit(kind + digits(7)),
            "mobile": "052" + digits(7),
            "email": f"{first[0]}.{family[0]}{n}@example.com".lower(),
            "iban": make_iban("99" + digits(18)),
        })
    return people


def write(path):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(make_customers())


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "customers.raw.csv")
    write(out)
    print(f"Wrote {ROWS} invented customers to {out}")
