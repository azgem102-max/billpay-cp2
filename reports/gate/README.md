# Proof that the gate stops the pipeline

Two runs were blocked. The first below stopped a real bug, with one failing test. The second shows the rule of 95% on its own.

## A real bug, stopped by one test

[Run 51812603993 on GitHub](https://github.com/azgem102-max/billpay-cp2/actions/runs/51812603993), commit `01794c2`

A customer types 10.555 SAR in a transfer. The app refused it, which is right, but it said "Enter an amount above zero, like 250.00." The amount *is* above zero, so the customer does not learn what to change. I found this when I made the UI tests compare the exact words on the page, not only the place of the message.

![The transfer page with the wrong message](wrong-words.png)

The page of the run on GitHub. The gate is red, Deploy to SIT never started, and the table says why:

![GitHub page of the blocked run: Quality gate failed, Deploy to SIT skipped, UI critical tests 16 of 17](blocked-run.png)

| Job | Result |
|---|---|
| Check code and data | success |
| API tests | success |
| UI tests | success |
| Quality gate | **failure** |
| Deploy to SIT | **skipped** |

The UI job itself is green, because it only hands over its report. The gate reads the reports and decides. What it wrote is in [blocked-run.txt](blocked-run.txt) and [blocked-run.json](blocked-run.json):

```
QUALITY GATE BLOCKED

  ok    API pass rate               100.0%   needs at least 95%   69 of 69 passed, 0 failed, 0 skipped
  ok    UI pass rate                 96.5%   needs at least 95%   28 of 29 passed, 1 failed, 0 skipped
  ok    API critical tests        51 of 51   needs all of them    sign in and money, one failure is enough to block
  FAIL  UI critical tests         16 of 17   needs all of them    TransferTests: 10 of 11
  ok    Code coverage                93.1%   needs at least 70%   lines and branches of app/ that both suites ran together
  ok    No raw personal data         clean   needs clean          checked, nothing found

  All tests in one percentage: 98.9% (for information, not a rule)

  UI: TransferTests.mistakeIsShownAtTheRightPlace
      What the customer reads expected [The amount can have at most 2 decimals.] but found [Enter an amount above zero, like 250.00.]
##[error]UI critical tests: 16 of 17, needs all of them (TransferTests: 10 of 11)
##[error]Process completed with exit code 1.
```

28 of 29 is 96.5%, so the pass rate alone would have let this out. The rule about the critical tests did not: a transfer is money, and every one of those tests has to pass.

## The passing run after the fix

[Run 51813608372 on GitHub](https://github.com/azgem102-max/billpay-cp2/actions/runs/51813608372), commit `520fa01`. The fix is commit `bc87d4b`: the page now says "The amount can have at most 2 decimals."

![GitHub page of the passing run: every job is green, also Deploy to SIT](passing-run.png)

| Job | Result |
|---|---|
| Check code and data | success |
| API tests | success |
| UI tests | success |
| Quality gate | success |
| Deploy to SIT | success |

The words of the gate are in [passing-run.txt](passing-run.txt) and [passing-run.json](passing-run.json).

## The rule of 95% on its own

[Run 51786474131 on GitHub](https://github.com/azgem102-max/billpay-cp2/actions/runs/51786474131), commit `966e88d`

![GitHub page of the run with two broken tests: Quality gate failed, UI pass rate 93.1%](rate-rule-run.png)

This one is older. The gate had no critical tests then, so I broke two UI tests on purpose with `Assert.fail("Deliberate gate test")` and took them out again in the next commit. It had to be two: one failure of 29 is still above 95%. That is how I saw that a percentage is not enough for a bank, and why I added the other rule.

```
QUALITY GATE BLOCKED

  ok    API pass rate               100.0%   needs at least 95%   69 of 69 passed, 0 failed, 0 skipped
  FAIL  UI pass rate                 93.1%   needs at least 95%   27 of 29 passed, 2 failed, 0 skipped
  ok    Code coverage                92.9%   needs at least 70%   lines and branches of app/ that both suites ran together
  ok    No raw personal data         clean   needs clean          checked, nothing found

  All tests in one percentage: 97.9% (for information, not a rule)

  UI: SignInTests.signInShowsTheRightBalance
      Deliberate gate test

  UI: TransferTests.transferShowsReceiptBalanceAndRow
      Deliberate gate test
##[error]UI pass rate: 93.1%, needs at least 95% (27 of 29 passed, 2 failed, 0 skipped)
##[error]Process completed with exit code 1.
```

The files are [rate-rule-run.txt](rate-rule-run.txt) and [rate-rule-run.json](rate-rule-run.json). The suite takes a picture at the moment a test fails: [the first](rate-rule-failure-1.png) and [the second](rate-rule-failure-2.png). Both pages look right, because the app was fine and only the tests were broken.
