# Sample reports

Every number here comes from a run on GitHub Actions, and each row links to its run.

**Start with [billpay-report.html](billpay-report.html):** the whole project on one interactive page.

| Folder | What is in it | From |
|---|---|---|
| [ui](ui) | Allure report of the UI suite in one file, and the JUnit files | [run 51834170814](https://github.com/azgem102-max/billpay-cp2/actions/runs/51834170814) |
| [api](api) | Allure report of the API suite in one file, and the JUnit files | [run 51834170814](https://github.com/azgem102-max/billpay-cp2/actions/runs/51834170814) |
| [gate](gate/README.md) | Proof that the gate blocks: a real bug that it stopped, and the passing run after the fix | [blocked](https://github.com/azgem102-max/billpay-cp2/actions/runs/51812603993), [passing](https://github.com/azgem102-max/billpay-cp2/actions/runs/51813608372) |
| [coverage](coverage) | Which lines of the app both suites ran together, 94.8%. Download the folder and open `index.html` | [run 51834170814](https://github.com/azgem102-max/billpay-cp2/actions/runs/51834170814) |
| [load](load/README.md) | Load test report with the limits, percentiles, findings and advice | [run 51787562833](https://github.com/azgem102-max/billpay-cp2/actions/runs/51787562833) |
| [bug-hunt](bug-hunt/README.md) | 26 planted bugs, the tests that caught them, and what the gate said | [run 51834165525](https://github.com/azgem102-max/billpay-cp2/actions/runs/51834165525) |

GitHub does not open HTML pages. Download the file and open it in a browser.
