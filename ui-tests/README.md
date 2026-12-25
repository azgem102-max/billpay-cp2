# BillPay 2.0 UI tests

Java 21, Selenium 4, TestNG and Allure. The suite opens the real page in Chrome and checks what only a browser can show. Spec: [`docs/contract.md`](../docs/contract.md).

## Run

Start the app with `BILLPAY_PASSWORD` and `BILLPAY_TEST_KEY` set, give this suite the same two values, then from `ui-tests/`:

| Command | What it does |
|---|---|
| `mvn clean test` | all tests, headless Chrome on this computer (`-Dheadless=false` to watch) |
| `mvn clean test -Denv=ci` | Chrome in the Selenium container at `REMOTE_URL` (default `http://localhost:4444`) |
| `mvn allure:report` | one HTML file in `target/site/allure-maven-plugin` |

`BILLPAY_URL` is the address the tests call (default `http://127.0.0.1:8085`). `BILLPAY_PAGE_URL` is the address the browser opens, for example `http://billpay:8085` in Docker (default: the same).

## Rules

- **Page objects:** locators live only in `pages/`, always `data-testid`. A page object waits for its screen, and its methods return the next page. Assertions live only in `tests/`.
- **Waits:** explicit only, for a state: the screen is visible and no `aria-busy` is left. No sleep, no implicit wait.
- **Data:** every test starts with `POST /api/test/reset` and a new tab, so the order does not matter. IBANs come from `test-data/customers.masked.csv`, the data rows from `src/test/resources/data`.
- **Evidence:** each named step is a picture in Allure and in `target/steps/<TestName>/`. A failure adds a screenshot, the page address and the browser console.
