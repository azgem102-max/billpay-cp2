package com.billpay.api.tests;

import org.testng.ITestResult;
import org.testng.reporters.JUnitReportReporter;

/** The JUnit XML that TestNG writes, with the sentence and the case of a test instead of its method name. */
public class SentenceReport extends JUnitReportReporter {

    @Override
    protected String getTestName(ITestResult result) {
        String sentence = result.getMethod().getDescription();
        Object[] arguments = result.getParameters();
        return arguments.length == 0 ? sentence : sentence + ": " + arguments[0];
    }
}
