package com.billpay.ui.utils;

import org.testng.ITestResult;
import org.testng.reporters.JUnitReportReporter;

/** The JUnit XML that TestNG writes, with the data row behind the name, so the gate can say which row failed. */
public class RowReport extends JUnitReportReporter {

    @Override
    protected String getTestName(ITestResult result) {
        String name = result.getMethod().getMethodName();
        Object[] row = result.getParameters();
        return row.length == 0 ? name : name + ": " + row[0];
    }
}
