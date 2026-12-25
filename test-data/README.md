# Test data

200 invented customers, masked the way real ones would be. No real person's data was used at any point.

| File | What it is |
|---|---|
| `customers.masked.csv` | What the app and the suites load |
| `seed.sql` | Accounts, billers, saved billers and the start date. No personal data |
| `mask_data.py` | The masking tool: `mask`, `compare`, `scan` |
| `make_customers.py` | Makes `customers.raw.csv`, the stand-in for a production export |
| `before-after.md`, `before-after.json` | Three customers before and after |
| `test_masking.py` | Tests of the tool and of the committed files |

`customers.raw.csv` is git-ignored, because in a real project the raw file never enters a repository. The seed is fixed, so anyone can make the same file again.

## Commands

Python 3.11+, no packages. From the project folder:

```
python test-data/make_customers.py                               make the raw file
python test-data/mask_data.py mask                               new masked file, new random key
python test-data/mask_data.py compare                            before-after.md and .json
python test-data/mask_data.py scan . --shows-comparison billpay-report.html    exit 1 if personal data is found
python -m unittest discover -s test-data -p "test_*.py"          the tests
```

After `mask`, run `compare` and `python load-tests/make_users.py` too: every value is new.

## Fields

| Field | Technique | What the tests still need |
|---|---|---|
| `full_name` | `Customer` and 4 keyed digits | A readable name, different for everybody |
| `national_id` | Keyed digits, wrong check digit | 10 digits, first digit kept (1 citizen, 2 resident) |
| `mobile` | `05XXXX` and 4 keyed digits | 10 characters; cannot receive an SMS |
| `email` | `user` and 6 keyed digits at example.com | A valid address that never delivers |
| `iban` | `SA00` and 20 keyed digits | 24 characters; never a real account |

`customer_id` and `username` stay the same, so the tables still join. The app never loads `national_id` or `email`.

The digits come from HMAC-SHA256 with a random key that is never saved. Two customers can never get the same value: the tool tries again, and checks the result before it writes the file.

## Scan

It looks for all 1,000 raw values, also with spaces, with +966, or with Arabic letters written as codes. It also looks for anything shaped like a real Saudi ID, mobile or IBAN with right check digits. It opens zip files, zips inside zips, and HTML reports that hold a zip.

- `before-after.md` and `.json` may show the customers they compare, and nobody else. If another page shows them too, name it: `--shows-comparison report.html`.
- With real data the raw file may not leave the bank. There the full scan runs inside, and a runner outside uses `--shape-only`, which needs no raw file but cannot find names or e-mails.
- It cannot read text inside pictures, videos or PDFs, and it skips `.git`, `node_modules`, downloaded tools and `.jar` files.
- IDs that start with 15 to 19 are found only when they are in the raw file, because ten digits like that are nearly always a time in seconds.
