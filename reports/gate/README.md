# Proof that the gate stops the pipeline

I broke two UI tests on purpose with `Assert.fail("Deliberate gate test")`, pushed, and took them out again in the next commit. It had to be two: one failure of 29 is 96.6%, and that is still above the limit of 95%.

## The blocked run

[Run 51786474131 on GitHub](https://github.com/azgem102-max/billpay-cp2/actions/runs/51786474131), commit `966e88d`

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

The suite takes a picture at the moment a test fails: [failure-1-sign-in.png](failure-1-sign-in.png) and [failure-2-transfer.png](failure-2-transfer.png). Both pages look right, because the app was fine and only the tests were broken.

## The passing run after it

[Run 51787074259 on GitHub](https://github.com/azgem102-max/billpay-cp2/actions/runs/51787074259), commit `d4acfc6`

| Job | Result |
|---|---|
| Check code and data | success |
| API tests | success |
| UI tests | success |
| Quality gate | success |
| Deploy to SIT | success |

The words of the gate are in [passing-run.txt](passing-run.txt) and [passing-run.json](passing-run.json).
