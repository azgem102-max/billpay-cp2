# Load test

JMeter 5.6.3, no plugins. Two endpoints are measured: `POST /api/transfers` and `GET /api/accounts/{id}/balance`.

## Profile

| Phase | Length | Users |
|---|---|---|
| Ramp up | 60 s | 0 to 50 |
| Hold | 5 min | 50 |
| Ramp down | 30 s | 50 to 0, one by one |

Each user is a different customer (9 to 200) who signs in once, then repeats: read the balance, send 1 to 25 SAR to another customer, read the balance again. The pauses are 1 to 2 s, 1.5 to 3 s and 0.3 to 0.7 s. Without any waiting for the app, 50 users make about 35 requests per second.

In the ramp down each user finishes the round they are in, so the last one can leave up to 5 s late and no transfer is cut in half.

## Why 50 users

Salary day, the 27th of the month: customers sign in, look for the salary and send money. Assumption: 1,000 customers in the busiest hour, 3 minutes each. 1,000 / 60 × 3 = **50 customers inside the app at the same time**. These are planning figures, not the bank's own numbers. Replace them with real ones when they are known, and change `-Jusers`.

## Pass criteria

Written in `criteria.json` before the first run.

| Criterion | Limit |
|---|---|
| p95 response time | at most 2000 ms |
| Error rate | at most 1% |
| Throughput | at least 20 requests per second |

A run also fails when a sign in fails, when money is missing from the ledger, or when the ledger and JMeter count a different number of transfers without a reason.
A wrong answer is an error even with a good status code: a receipt needs a reference and the amount that was sent, and the new balance may not be below the receipt.

## How far can it go?

The normal run only shows that 50 customers are no problem. So a second run beside it takes out every pause and lets 192 users join, one each second. `find_limit.py` shows where more users stop making the app faster, and what they wait for. This run has no limit to pass, but it fails when money is missing from the ledger.

The same plan does it: `-Jusers=192 -Jrampup=192 -Jhold=5 -Jrampdown=1 -Jpause=0 -Jtop=1`, then `python load-tests/find_limit.py load-tests/results/results.jtl`.

## Run

On GitHub: Actions, **Load test**, Run workflow. It also runs every Sunday at 02:00 Riyadh time.

On your computer, from the project folder, with `BILLPAY_PASSWORD` and `BILLPAY_TEST_KEY` set in both windows:

```
python app/server.py
```
```
jmeter -n -t load-tests/billpay-load.jmx -l load-tests/results/results.jtl
python load-tests/analyze.py load-tests/results/results.jtl
jmeter -g load-tests/results/results.jtl -o load-tests/results/dashboard
```

Restart the app and delete `load-tests/results` before the next run. Change a value with `-Jname=value`: `host`, `port`, `users` (up to 192), `rampup`, `hold`, `rampdown` (seconds).

## Results

The workflow shows `summary.md` on the run page and keeps everything in the artefact `load-test-results`:

| File | What it is |
|---|---|
| `summary.md`, `summary.json` | Verdict, percentiles, findings, one row per second, and the histogram for the 3D chart |
| `dashboard/index.html` | JMeter's own report |
| `results.jtl` | Every single request |
| `server.csv` | Processor time and memory of the app, once a second |

JMeter and the app share one GitHub machine, so the numbers include no real network.

`analyze.py` uses the same percentile method as JMeter. The total in JMeter's dashboard also counts the sign ins, so compare the two reports per endpoint.
