# How far can BillPay go?

I took out every pause and let 192 users join one by one. 221,283 requests, 0 errors.

* **Speed.** The app comes within 10% of its best speed with 25 users. The best was 1,292 requests per second.
* **Waiting.** With 191 users, half of the transfers wait 535 ms and more, while half of the balances are there after 1 ms.
* **Why.** Transfers are written one after the other, because one lock protects the balances. Reading does not need the lock, so it stays fast.
* **Money.** Nothing is missing from the ledger.

| Users | Requests/s | Balance p50 | Balance p95 | Transfer p50 | Transfer p95 | Errors |
|---|---|---|---|---|---|---|
| 8 | 492 | 4 ms | 8 ms | 5 ms | 18.2 ms | 0 |
| 14 | 1,055 | 4 ms | 9 ms | 15 ms | 51 ms | 0 |
| 20 | 1,142 | 3 ms | 8 ms | 32 ms | 71 ms | 0 |
| 25 | 1,237 | 1 ms | 6.5 ms | 44 ms | 84 ms | 0 |
| 31 | 1,197 | 1 ms | 7 ms | 55 ms | 104 ms | 0 |
| 37 | 1,235 | 1 ms | 4 ms | 68 ms | 113 ms | 0 |
| 43 | 1,021 | 1 ms | 2 ms | 79 ms | 128 ms | 0 |
| 49 | 1,292 | 1 ms | 2 ms | 94 ms | 136 ms | 0 |
| 55 | 1,272 | 1 ms | 2 ms | 107 ms | 150 ms | 0 |
| 61 | 1,257 | 1 ms | 2 ms | 147 ms | 166 ms | 0 |
| 67 | 1,202 | 1 ms | 3 ms | 168 ms | 190 ms | 0 |
| 73 | 1,232 | 1 ms | 2 ms | 181 ms | 196 ms | 0 |
| 79 | 1,196 | 1 ms | 2 ms | 195 ms | 254 ms | 0 |
| 85 | 1,198 | 1 ms | 2 ms | 211 ms | 224 ms | 0 |
| 91 | 1,192 | 1 ms | 2 ms | 225 ms | 238 ms | 0 |
| 97 | 1,182 | 1 ms | 2 ms | 240 ms | 253 ms | 0 |
| 103 | 1,172 | 1 ms | 2 ms | 258 ms | 269 ms | 0 |
| 108 | 1,172 | 1 ms | 2 ms | 270 ms | 280 ms | 0 |
| 114 | 1,170 | 1 ms | 2 ms | 285 ms | 297 ms | 0 |
| 120 | 1,135 | 1 ms | 2 ms | 301 ms | 394 ms | 0 |
| 126 | 1,120 | 1 ms | 2 ms | 319 ms | 367 ms | 0 |
| 132 | 1,138 | 1 ms | 2 ms | 335 ms | 385 ms | 0 |
| 138 | 1,124 | 1 ms | 2 ms | 350 ms | 398 ms | 0 |
| 144 | 1,120 | 1 ms | 2 ms | 369 ms | 419 ms | 0 |
| 150 | 1,102 | 1 ms | 2 ms | 387 ms | 438 ms | 0 |
| 156 | 1,095 | 1 ms | 2 ms | 408 ms | 469 ms | 0 |
| 162 | 1,086 | 1 ms | 2 ms | 427 ms | 475 ms | 0 |
| 168 | 1,074 | 1 ms | 2 ms | 457 ms | 496 ms | 0 |
| 174 | 1,092 | 0.5 ms | 1 ms | 477 ms | 504 ms | 0 |
| 180 | 1,083 | 0 ms | 1 ms | 495 ms | 521 ms | 0 |
| 186 | 1,042 | 1 ms | 2 ms | 525 ms | 616 ms | 0 |
| 191 | 1,076 | 1 ms | 1 ms | 535 ms | 557 ms | 0 |
