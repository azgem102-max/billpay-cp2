# BillPay 2.0: Capstone CP2

[![BillPay CI](https://github.com/azgem102-max/billpay-cp2/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/azgem102-max/billpay-cp2/actions/workflows/ci.yml)

By Azzam Alkanhal, for the course Automation and Quality Engineering Fundamentals at Al Rajhi Bank.

BillPay is a small banking app that I use as the system under test: accounts, transfers, bills and recurring payments. Around it I built what CP2 asks for: a UI suite, an API suite, a load test, masked test data, and a pipeline that stops a bad build. All customers are invented. The rules of the app are in [docs/contract.md](docs/contract.md), and every suite tests against that file.

**Start here:** [reports/billpay-report.html](reports/billpay-report.html) shows the whole project on one interactive page. GitHub does not open HTML pages, so download it and open it in a browser.

[![The first screen of the project page: the bank building between its four stone towers](docs/report.png)](reports/billpay-report.html)

## Where each requirement is

| CP2 requirement | Proof |
|---|---|
| UI suite with Page Objects | [ui-tests/src/test/java/com/billpay/ui](ui-tests/src/test/java/com/billpay/ui), Page Objects in `pages/`, tests in `tests/` |
| API suite, data driven (27 of the 85 cases come from 7 CSV files) | [api-tests/src/test/java/com/billpay/api](api-tests/src/test/java/com/billpay/api), test data in [api-tests/src/test/resources](api-tests/src/test/resources) |
| Both suites run on every commit | [.github/workflows/ci.yml](.github/workflows/ci.yml): push to main, every pull request, 02:00 Riyadh time, by hand |
| Quality gate that stops the pipeline | [ci/quality_gate.py](ci/quality_gate.py), limits in [ci/gate.json](ci/gate.json), its own tests in [ci/test_quality_gate.py](ci/test_quality_gate.py) |
| Evidence of a blocked run | [Run 51812603993](https://github.com/azgem102-max/billpay-cp2/actions/runs/51812603993): one test found a real bug, and the gate stopped the release. The [picture of the blocked run](reports/gate/blocked-run.png), the words of the gate and a picture of the bug are in [reports/gate](reports/gate/README.md) |
| Evidence of the passing run after it | [Run 51813608372](https://github.com/azgem102-max/billpay-cp2/actions/runs/51813608372) with the bug fixed, [picture](reports/gate/passing-run.png) and log in [reports/gate](reports/gate/README.md) |
| Load test of two endpoints or more, with p50, p90, p99, throughput and error rate | **Report: [reports/load/README.md](reports/load/README.md).** Plan: [load-tests/billpay-load.jmx](load-tests/billpay-load.jmx), targets set before the run in [load-tests/criteria.json](load-tests/criteria.json), how to run it in [load-tests/README.md](load-tests/README.md). |
| Masked test data and the tool that masks it | [test-data/mask_data.py](test-data/mask_data.py), result in [test-data/customers.masked.csv](test-data/customers.masked.csv) |
| Before and after of three personal fields or more | [test-data/before-after.md](test-data/before-after.md), five fields |
| One page about the PDPL | [docs/pdpl.md](docs/pdpl.md) |
| Which test watches which rule, and what is not tested | [docs/test-map.md](docs/test-map.md) |
| Sample reports for the evaluator | [reports](reports) |

One extra: coverage shows which lines ran, not whether a test would notice a wrong result. [ci/bug_hunt.py](ci/bug_hunt.py) plants 26 realistic bugs into a copy of the app, one at a time, checks that the API suite catches each one, and asks the gate whether it would block the release. They came in two rounds: my first suite of 69 tests caught the first 12, and I wrote the missing tests for the other 14. The bugs are in [ci/bugs.json](ci/bugs.json).

## Results

| What | Result |
|---|---|
| UI suite | 29 tests, all pass |
| API suite | 85 tests, all pass |
| Code of the app that both suites ran | 94.8% of lines and branches |
| Load test, up to 50 users, 6.5 minutes | 12,255 requests, p95 2 ms, 0% errors, 31.3 requests per second. Every limit is met |
| Run without pauses, 192 users | 1,292 requests per second at best. Balances stay at 1 ms, transfers wait 535 ms for one lock |
| Bug hunt | 26 of 26 planted bugs caught by the API suite and blocked by the gate. The pass rate alone would block 4. See [reports/bug-hunt](reports/bug-hunt/README.md) |

## Folders

| Folder | What is in it |
|---|---|
| `/app` | The app: Python standard library, SQLite, one web page |
| `/ui-tests` | Selenium, TestNG, Maven, Allure |
| `/api-tests` | RestAssured, TestNG, Maven, Allure |
| `/load-tests` | JMeter plan, targets, the script that writes the report |
| `/test-data` | Masked customers, seed data, the masking tool and its tests |
| `/ci` | Quality gate, smoke check, bug hunt |
| `/reports` | Sample reports from runs on GitHub Actions, and the page that shows the project |
| `/docs` | The contract of the app, the test map, and the page about the PDPL |
| `/.github/workflows` | `ci.yml` for every commit, `bug-hunt.yml` and `load-test.yml` once a week and by hand |

## Tool versions

| Tool | Version |
|---|---|
| Java, Maven | 21, 3.9 |
| Python | 3.11 or newer, 3.13 in the pipeline |
| Selenium, RestAssured, TestNG, Allure | 4.55.0, 7.0.1, 7.12.0, 2.46.2 |
| JMeter | 5.6.3 |
| Docker | with Compose v2 |
| ruff, coverage.py | 0.17.8, 7.18.0 |

## Setup

Install Java 21, Maven, Python and Chrome. Docker is needed only for the Docker commands. The app and the suites read the password and the test key from the environment. There is no default password, and none is in the repository.

Windows PowerShell:

```powershell
$env:BILLPAY_PASSWORD = python -c "import secrets; print(secrets.token_hex(16))"
$env:BILLPAY_TEST_KEY = python -c "import secrets; print(secrets.token_hex(16))"
```

Linux:

```bash
export BILLPAY_PASSWORD=$(openssl rand -hex 16)
export BILLPAY_TEST_KEY=$(openssl rand -hex 16)
```

## Run it

Start the app in the terminal where the two variables are set, and run the tests in a second terminal with the same two values. To copy them, print both in the first terminal (`$env:BILLPAY_PASSWORD; $env:BILLPAY_TEST_KEY` on Windows, `echo $BILLPAY_PASSWORD $BILLPAY_TEST_KEY` on Linux) and set the same values in the second. The commands are the same on Windows PowerShell and on Linux (write `python3` where `python` is not found).

| What | Command |
|---|---|
| Start the app on http://127.0.0.1:8085 | `python app/server.py` |
| Or start it in Docker | `docker compose up -d --build --wait app` |
| API suite | `mvn -f api-tests/pom.xml test` |
| UI suite, Chrome on this computer | `mvn -f ui-tests/pom.xml test` |
| Allure report of a suite | `mvn -f ui-tests/pom.xml allure:serve` |
| Load test | see [load-tests/README.md](load-tests/README.md) |
| Make the raw customers, mask them, check | `python test-data/make_customers.py`, then `python test-data/mask_data.py mask`, then `python test-data/mask_data.py scan . --shows-comparison billpay-report.html` |
| Tests of the masking and of the gate | `python -m unittest discover -s test-data` and `python -m unittest discover -s ci` |
| Bug hunt | `python ci/bug_hunt.py` |

The UI suite against Chrome in Docker, exactly like the pipeline. Windows PowerShell:

```powershell
docker compose --profile ui up -d --build --wait
$env:BILLPAY_PAGE_URL = "http://billpay:8085"
mvn -f ui-tests/pom.xml test "-Denv=ci"
docker compose --profile ui down -v
```

Linux:

```bash
docker compose --profile ui up -d --build --wait
BILLPAY_PAGE_URL=http://billpay:8085 mvn -f ui-tests/pom.xml test -Denv=ci
docker compose --profile ui down -v
```

## The pipeline and its gate

1. **Check code and data.** Python compiles, ruff finds no real mistakes, the masking tests and the gate's own tests pass, and no raw personal data is in the repository.
2. **API tests** and **UI tests** run side by side in Docker with a random password. A failing test does not stop them. They publish the JUnit report, the Allure report, the pictures and the coverage.
3. **Quality gate** reads those reports and decides.
4. **Deploy to SIT** builds the release image, starts it alone, signs in, moves money once, checks that the ledger balances, and publishes the image.

The gate blocks when one of these is not true:

* Each suite passes at least 95% of its tests. I judge the suites one by one, because in one shared percentage a big API suite would hide failures of the small UI suite.
* Every critical test passes: 74 API tests and 21 UI tests about sign in, access and money. They are listed in [ci/gate.json](ci/gate.json). One failure is enough to block, because a percentage does not know what matters: a bank that pays twice breaks only 3 of 85 tests, and that is still 96.4%.
* No test got lost: 85 API tests and 29 UI tests at least. A suite that quietly runs half of its tests also passes 100% of them.
* Both suites together run at least 70% of the app code, lines and branches.
* The published reports hold no raw personal data.

A skipped test does not count as passed, and a missing report blocks. When the gate blocks, its job ends with exit code 1, the run is failed (GitHub has no "unstable"), and Deploy to SIT is skipped. The job summary shows a table of the rules and the failed tests.

To see it block without GitHub, point it at a folder with no report:

```
python ci/quality_gate.py --suite API=nothing --suite UI=nothing --coverage nothing.json
```

## Branches and commits

I work on `feature/cp2-implementation` and open a pull request to `main`. The pipeline runs on the pull request, and I merge only when the gate is green. That is my own rule: GitHub enforces it only for public repositories and paid plans, and this one is private and free. Commit messages follow Conventional Commits, for example `feat:`, `test:`, `ci:`, `docs:`. The first version went in as one block of commits, one for each part of the project. Since then every commit is one change.
