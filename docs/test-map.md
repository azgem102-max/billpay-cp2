# What is tested, and what is not

One row for each rule of the bank: what can go wrong, which tests watch it, and which planted bug proved that they do. The bugs B01 to B26 are explained in the [bug hunt](../reports/bug-hunt/README.md).

| Rule | What can go wrong | API tests | UI tests | Planted bug |
|---|---|---|---|---|
| A customer sees only their own accounts | A stranger reads a balance | `AccessTest`, `AccountsTest` | `customerSeesOnlyTheirOwnAccounts` | B03 |
| Only the owner pays from an account, and only for their own billers | A stranger pays with my money, or a deleted biller still gets paid | `TransfersTest`, `BillPaymentsTest`, `RecurringPaymentsTest` | none | B13, B14, B22, B23 |
| A suspended account stands still | It pays bills, or money goes in and nobody can use it | `TransfersTest`, `BillPaymentsTest`, `RecurringPaymentsTest` | none | B16, B17 |
| A session ends with sign out | The next person at the computer is still inside | `LoginTest` | `signOutAndBackShowsNoBalance`, `deadSessionReturnsToSignIn` | B07 |
| Three wrong passwords lock the sign in of this customer | Somebody guesses until it fits, or locks everybody out | `LoginTest` | `threeWrongPasswordsLockTheSignIn` | B09, B26 |
| Money is exact to the halala, on both sides | A halala gets lost, or money leaves and never arrives | `TransfersTest`, `BillPaymentsTest` | `transferShowsReceiptBalanceAndRow`, `beneficiarySeesTheMoney` | B02, B08 |
| No account goes below zero | Ten transfers at once spend the same money | `TransfersTest`, `ParallelTransfersTest` | row "one riyal short", `billLargerThanTheBalanceIsRefused` | B01 |
| 20,000 SAR in one payment, 50,000 SAR in one day | The limit is one step too early or too late, or it forgets bills and monthly payments | `TransferLimitsTest`, `ParallelTransfersTest`, `BillPaymentsTest`, `RecurringPaymentsTest` | row "over the limit of one transfer" | B05, B15, B21 |
| The same order is paid once | A double click pays twice, or the key of a stranger blocks my transfer | `IdempotencyTest`, `ParallelTransfersTest` | `doubleClickOnConfirmPaysOnce` | B04, B19 |
| A monthly bill is paid on the right day, once, with its own amount | Day 31 skips November, a payment lands on a Friday, a saved change pays again, or December is skipped | `RecurringPaymentsTest`, `RecurringRunTest`, `NewYearTest` | `nextDateFollowsTheCalendar`, `paymentLeavesTheAccountOnItsDay` | B06, B10, B20, B24, B25 |
| Too little money: one more try on the next business day | A bill is silently never paid | `RecurringRunTest` | none | B11 |
| Names are masked on receipts and statements | The other side learns a full name | `TransfersTest`, `IdempotencyTest`, `AccountsTest` | none | B12, B18 |
| A mistake is explained in the right words, at the right field | The customer does not know what to change | error code and field in `TransfersTest` | seven rows in `transfer_mistakes.csv` | none, but it found a [real bug](../reports/gate/README.md) |
| The page works on a phone | A button is out of sight | none | `transferWorksOnAPhone` | none |

## What I did not test

- **That a session ends after 15 minutes.** The app uses the real clock, so a test would have to wait. It needs a clock that a test can move, like the one for the business date.
- **Safari and Firefox, and a real phone.** The UI suite runs in Chrome only. The phone is Chrome with the size and the touch of a phone.
- **The daily limit in the browser.** The API suite covers it, and the page shows the bank's own message.
- **Known holes in other people's code.** Nothing scans the libraries or the Docker images yet. That would be my next step in the pipeline.
