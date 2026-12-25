# API tests of BillPay 2.0

REST Assured, TestNG and JSON Schema on Java 21. The spec is [`docs/contract.md`](../docs/contract.md).

## Run

Start the app first, then use the same password and test key here:

```bash
export BILLPAY_URL=http://127.0.0.1:8085   # this is also the default
export BILLPAY_PASSWORD=...                # the password the app was started with
export BILLPAY_TEST_KEY=...                # the test key the app was started with
mvn test
```

JUnit XML is in `target/surefire-reports`. `mvn allure:report` makes the Allure page with every request and answer.

## How it is built

- `client/`: `BillPay` is the API as one customer sees it, `TestDesk` the `/api/test` routes. Both send through `Http`, which holds every answer, good or bad, to its JSON schema and checks the version header. A test cannot skip that.
- `config/`: settings from environment variables. A missing password or key stops the run with a message that names it.
- `data/`: customers from `../test-data/customers.masked.csv`, request bodies, and the CSV data provider. A test named `refusesBadTransfer` runs once for each line of `data/refusesBadTransfer.csv`; to add a case, add a line. In the `value` column `'100'` is text and `100` is a number.
- `tests/`: one class for each part of the bank. The data is reset before a class, and almost every test takes customers that no other test uses, so the order does not matter.
- `RecurringRunTest` lives through one November before its tests and then looks at what happened to each customer.
