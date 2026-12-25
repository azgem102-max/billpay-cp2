# BillPay 2.0 contract

One source of truth for the app and every suite. If code and this file disagree, the code is wrong.

## Setup

Python 3.11+ standard library, SQLite, no packages. Start: `python app/server.py`

| Variable | Meaning | Default |
|---|---|---|
| `BILLPAY_HOST` / `BILLPAY_PORT` | Where it listens | `127.0.0.1` / `8085` |
| `BILLPAY_DB` | SQLite file | `app/billpay.db` |
| `BILLPAY_DATA` | Folder with `customers.masked.csv` and `seed.sql` | `../test-data` from `app/` |
| `BILLPAY_PASSWORD` | Password of every test customer. No default: the app refuses to start without it | |
| `BILLPAY_TEST_KEY` | Turns on `/api/test/*`, which then needs header `X-Test-Key`. Not set: those routes answer 404 | |
| `BILLPAY_URL` | Read by the test suites only | `http://127.0.0.1:8085` |

The database is rebuilt at every start and by `POST /api/test/reset`.

## Test customers

`test-data/customers.masked.csv`: `customer_id,username,full_name,national_id,mobile,email,iban`, 200 rows, usernames `customer001` to `customer200`.
The app loads only username, full_name, mobile and iban. Main account id = `customer_id * 1000 + 1`, with the customer's IBAN.

| Customer | Account | Balance SAR | Used for |
|---|---|---|---|
| 1 | 1001 main, 1002 savings (IBAN `SA00` + 20 digits, set in seed.sql) | 10000.00, 2500.00 | happy paths |
| 2 | 2001 | 300.00 | exact balance |
| 3 | 3001 | 299.00 | one riyal short |
| 4 | 4001 | 1000.00 | billers, cancel |
| 5 | 5001 | 1000.00 | payment day 31 |
| 6 | 6001, suspended | 5000.00 | blocked account |
| 7 | 7001 | 1000.00 | login lock |
| 8 | 8001 | 200000.00 | transfer limits |
| 9 to 200 | n001 | 100000.00 | load test |

Billers: 1 Electricity Co. (Utilities), 2 Water Co. (Utilities), 3 Telecom Co. (Telecom), 4 Internet Co. (Telecom), 5 Municipality Fees (Government).
Saved billers: customer 1 to 5 have one each, ids 1 to 5: `E-100001` Home electricity, `W-200002` Home water, `T-300003` My mobile, `I-400004` Home internet, `E-500005` Office electricity.
Business date after reset: `2026-11-01` (a Sunday).

## API

JSON in and out. All routes except health and login need `Authorization: Bearer <token>`. Money is a JSON number in SAR with at most 2 decimals; stored as whole halalas.
Every error: `{"error": {"code": "INSUFFICIENT_FUNDS", "message": "...", "field": "amount"}}` (`field` only when one field is wrong). Every answer has header `X-App-Version: 2.0.0`.

General errors: 400 `MALFORMED_JSON`, 401 `UNAUTHORIZED`, 403 `NOT_YOUR_ACCOUNT`, 404 `NOT_FOUND`, 405 `METHOD_NOT_ALLOWED`, 415 `UNSUPPORTED_MEDIA_TYPE`, 400 `INVALID_FIELD` (missing or wrong type or bad format, with `field`).

| Route | Success | Errors of its own |
|---|---|---|
| `GET /api/health` | 200 `{status:"UP", version, business_date, checks:{database:"UP"}}` | 503 `DOWN` |
| `POST /api/login` `{username, password}` | 200 `{token, customer_id, full_name, expires_in: 900}` | 401 `INVALID_CREDENTIALS`, 423 `LOCKED` (from the 4th try on, after 3 wrong passwords in a row, until reset; even with the right password) |
| `POST /api/logout` | 204, token dead | |
| `GET /api/accounts` | 200 `[{account_id, name, iban, currency:"SAR", balance, status}]` own accounts only | |
| `GET /api/accounts/{id}/balance` | 200 `{account_id, currency, balance, as_of}` (`as_of` ISO UTC) | 403, 404 |
| `GET /api/accounts/{id}/transactions?limit=20` | 200 `[{transaction_id, type, amount, balance_after, description, reference, posted_at}]` newest first; `type` = `transfer_out`, `transfer_in`, `bill`; amount negative when money leaves | 400 limit not 1 to 100 |
| `POST /api/transfers` `{from_account, to_iban, amount, note?}` | 201 `{reference, status:"completed", from_account, to_iban, to_name, amount, currency, note, balance_after, created_at}`; reference `TR` + 10 digits; `to_name` masked like `C******* 4138` | 400 `INVALID_FIELD`, 400 `SAME_ACCOUNT`, 404 `BENEFICIARY_NOT_FOUND`, 422 `INSUFFICIENT_FUNDS`, 422 `ACCOUNT_NOT_ACTIVE`, 422 `TRANSFER_LIMIT` (over 20000 in one), 422 `DAILY_LIMIT` (over 50000 in one business day from one account), 409 `KEY_REUSED` |
| header `Idempotency-Key` on transfers | Same key and body again: 200 with the first answer, money moves once. Same key, other body: 409 | |
| `GET /api/transfers/{reference}` | 200, same shape without `balance_after` | 404 also when it is another customer's |
| `GET /api/billers` | 200 `[{biller_id, name, category}]` | |
| `GET /api/saved-billers` | 200 `[{saved_biller_id, biller_id, biller_name, bill_account_no, nickname}]` | |
| `POST /api/saved-billers` `{biller_id, bill_account_no, nickname}` | 201 same item | 400 (number must look like `E-123456`), 404 `BILLER_NOT_FOUND`, 409 `ALREADY_SAVED` |
| `DELETE /api/saved-billers/{id}` | 204 | 404, 409 `IN_USE` (active recurring payment) |
| `POST /api/bill-payments` `{from_account, saved_biller_id, amount}` | 201 `{reference, status:"paid", from_account, saved_biller_id, biller_name, amount, currency, balance_after, created_at}`; reference `BP` + 10 digits | like transfers, 404 `BILLER_NOT_FOUND` |
| `GET /api/recurring-payments` | 200 `[{schedule_id, from_account, saved_biller_id, biller_name, nickname, amount, pay_day, next_run_date, status}]` | |
| `POST /api/recurring-payments` `{from_account, saved_biller_id, amount, pay_day}` | 201 same item, `status:"active"` | 400 (`pay_day` 1 to 31), 404 `BILLER_NOT_FOUND`, 422 `ACCOUNT_NOT_ACTIVE` |
| `PATCH /api/recurring-payments/{id}` `{amount?, pay_day?}` | 200 | 409 `CANCELLED` |
| `DELETE /api/recurring-payments/{id}` | 204, status becomes `cancelled` | 409 `CANCELLED` |
| `POST /api/test/reset` | 200 `{status:"reset", business_date}`; clears tokens too | |
| `POST /api/test/run-to` `{date}` | 200 `{business_date, payments:[{schedule_id, date, status}]}`; runs recurring payments day by day | 400 when the date is in the past |
| `GET /api/test/ledger` | 200 `{accounts, total_balance, transfers, bill_payments, opening_total, paid_to_billers}`; always `total_balance + paid_to_billers == opening_total` | |

Rules: a payment day that does not exist in a month moves to the last day; Friday and Saturday move to the business day before. A recurring payment with too little money fails and is tried once more on the next business day. Money moves in one database transaction: both sides or nothing.

## Web page

One page at `/`, files in `app/web/`. Every element a test needs has `data-testid`. Page Objects use only these.

| Screen | data-testid |
|---|---|
| Sign in | `login-page`, `login-username`, `login-password`, `login-submit`, `login-error` |
| Shell | `user-name`, `nav-home`, `nav-transfer`, `nav-bills`, `nav-recurring`, `logout`, `toast` |
| Home | `home-page`, `total-balance`, `account-card` (+ `data-account`), `account-balance`, `tx-row`, `tx-amount`, `tx-empty` |
| Transfer, step 1 | `transfer-page`, `transfer-from` (select, value = account id), `transfer-iban`, `transfer-amount`, `transfer-note`, `transfer-continue`, `error-to_iban`, `error-amount`, `form-error` |
| Transfer, step 2 | `review-page`, `review-to`, `review-amount`, `review-confirm`, `review-back` |
| Transfer, step 3 | `receipt-page`, `receipt-reference`, `receipt-amount`, `receipt-balance`, `receipt-done` |
| Bills | `bills-page`, `biller-select`, `biller-account`, `biller-nickname`, `biller-save`, `error-bill_account_no`, `saved-biller` (+ `data-id`), `biller-delete`, `biller-pay`; pay box: `pay-amount`, `pay-from`, `pay-confirm`, `pay-error` |
| Recurring | `recurring-page`, `recurring-biller`, `recurring-from`, `recurring-amount`, `recurring-day`, `recurring-save`, `error-pay_day`, `recurring-row` (+ `data-id`), `recurring-next`, `recurring-status`, `recurring-cancel`, `cancel-confirm` |

Amounts on the page look like `10,000.00`. While a request runs, the button has `aria-busy="true"` and is disabled. The page shows server errors from `error.message` next to the field named in `error.field`, else in `form-error`.
