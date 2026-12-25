# Load test report

## Executive summary

**Every limit is met.** With up to 50 customers at the same time, BillPay answered 12,255 requests in 391 seconds. 95% of the answers came within 2 ms, 0% were errors, and after 4,085 transfers the ledger still balances.

I wrote the limits down before the first run, in [criteria.json](../../load-tests/criteria.json).

| Limit | Must be | Measured | Result |
|---|---|---|---|
| p95 response time | at most 2000 ms | 2 ms | **PASS** |
| Error rate | at most 1 % | 0 % | **PASS** |
| Throughput | at least 20 requests/s | 31.32 requests/s | **PASS** |

[Run on GitHub](https://github.com/azgem102-max/billpay-cp2/actions/runs/51787562833), JMeter 5.6.3, JMeter and the app on the same machine.

## Load profile

From 0 to 50 users in 60 seconds, 50 users for 5 minutes, back to 0 in 30 seconds. Each user signs in once, then reads the balance, sends money and reads the balance again, with pauses like a person.

**Why 50.** It is salary day. I assume 1,000 customers in the busiest hour who stay 3 minutes each: 1,000 / 60 x 3 = 50 inside the app at the same moment. This is my assumption, not a number from the bank.

## Response times

| Endpoint | Requests | Per second | p50 | p90 | p95 | p99 | Slowest | Errors |
|---|---|---|---|---|---|---|---|---|
| `GET /api/accounts/{id}/balance` | 8,170 | 20.9 | 1 ms | 1 ms | 1 ms | 2 ms | 9 ms | 0% |
| `POST /api/transfers` | 4,085 | 10.5 | 1 ms | 2 ms | 2 ms | 4 ms | 34 ms | 0% |
| **Both together** | 12,255 | 31.3 | 1 ms | 1 ms | 2 ms | 3 ms | 34 ms | 0% |

JMeter counts whole milliseconds, so 1 ms can also mean a little less. There is no real network in these numbers. A customer on a phone would wait longer.

## What the results show

1. **50 customers are no work for this app.** In the full minutes the users spent almost all of the time reading and typing, not waiting. This run alone cannot say where the edge is, so I made a second one.
2. **Transfers queue for one lock.** In the second run nobody pauses and 192 users join one by one. With 191 users a typical transfer waits 535 ms, while a balance is there after 1 ms. The app writes one transfer at a time, so that no balance can go wrong, and reading does not need that lock.
3. **The app is full at about 1,292 requests per second.** With 25 users it is already within 10% of that, and the peak is at 49. After that it slows down a little, to 1,076 per second with 191 users, and everybody waits longer.
4. **No money got lost.** 0 errors in 221,283 requests, and after 73,761 transfers at full pressure the ledger still balances.

## What looked odd

| What I saw | Why |
|---|---|
| In the normal run most transfers take 1 ms, but about every ten seconds one takes around 30 ms, 34 ms at worst. 34 of 4,085 transfers took more than 10 ms, too few to move the p99. | SQLite collects new data in a log and moves it into the main file when the log is full. The customer who fills it waits for that. I checked this by hand on my own computer, so there is no report of it here: I sent 1,500 transfers one by one and read the counter in the log. The log was full 11 times, every 125 transfers or so, and those were the slow ones. |
| In the run without pauses the speed drops to 1,021 per second at 43 users, between 1,235 and 1,292 on both sides. The slowest answer of the whole run, 810 ms, is from there. | In that second the app hardly used the processor, so it was waiting for something, probably the disk. It happened once, on a machine that GitHub shares between many users. I cannot prove the reason. |
| Without pauses the memory of the app grows from 28 MB to 455 MB with 192 users. | SQLite keeps a cache of up to 2 MB for every open connection, and every user has one. When the users leave it falls to 101 MB, so this is not a leak. |

## What I recommend

* Make the locked part of a transfer as short as possible, or lock only the two accounts of the transfer. SQLite cannot do that, a database like PostgreSQL can. Then run the second test again and compare.
* Let a background thread move SQLite's log into the main file, so that no customer waits for it.
* Share a small pool of connections instead of one per user. That saves most of the memory.
* Watch how long transfers wait for the lock, and raise an alarm long before 2,000 ms.
* Run the normal profile for an hour or more. 6.5 minutes cannot show a slow memory leak.
* Measure again over a real network, with JMeter on another machine.

## Files

| File | What it is |
|---|---|
| [summary.json](summary.json) | Everything about the normal run, second by second |
| [limit.md](limit.md), [limit.json](limit.json) | The run without pauses, step by step |
| `dashboard/index.html` | JMeter's own report. Download the folder and open the page |
