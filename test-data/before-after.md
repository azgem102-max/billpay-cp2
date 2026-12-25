# Before and after masking

3 of the 200 customers. The 'before' values are invented by make_customers.py. They belong to nobody.
Written by `python test-data/mask_data.py compare`.

## Customer 1

| Field | Before | After |
|---|---|---|
| full_name | Fahad Turki Alqahtani | Customer 0518 |
| national_id | 1955765514 | 1548938930 |
| mobile | 0522088025 | 05XXXX4563 |
| email | fahad.alqahtani1@example.com | user871416@example.com |
| iban | SA8299206595541950329943 | SA0063888577263870382826 |

## Customer 2

| Field | Before | After |
|---|---|---|
| full_name | Saad Fahad Aldosari | Customer 3154 |
| national_id | 1989525645 | 1244878959 |
| mobile | 0526690561 | 05XXXX1200 |
| email | saad.aldosari2@example.com | user025302@example.com |
| iban | SA1499272457397280645203 | SA0047929368461386110850 |

## Customer 5

| Field | Before | After |
|---|---|---|
| full_name | عبدالله فيصل العنزي | Customer 8431 |
| national_id | 2969689740 | 2551779616 |
| mobile | 0529392521 | 05XXXX5749 |
| email | abdullah.alanazi5@example.com | user448639@example.com |
| iban | SA1299169839142480971701 | SA0095149188960058822052 |

## How each field is masked

| Field | Technique | What the tests still get |
|---|---|---|
| full_name | Replaced with a neutral name and a keyed number | A readable name that is different for every customer |
| national_id | Replaced with keyed digits, check digit broken | 10 digits, first digit kept (1 citizen, 2 resident) |
| mobile | Replaced: 4 digits hidden, 4 keyed digits | 10 characters starting with 05; cannot receive an SMS |
| email | Replaced with a keyed address | A valid address on a domain that never delivers |
| iban | Replaced with keyed digits, check digits 00 | SA and 24 characters; never valid, so no real transfer |
