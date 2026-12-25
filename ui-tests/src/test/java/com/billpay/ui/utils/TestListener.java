package com.billpay.ui.utils;

import com.billpay.ui.config.Config;
import org.openqa.selenium.BuildInfo;
import org.testng.IInvokedMethod;
import org.testng.IInvokedMethodListener;
import org.testng.ISuite;
import org.testng.ISuiteListener;
import org.testng.ITestResult;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Names the evidence folder before each test and collects the evidence after a failed one.
 * It uses afterInvocation, not onTestFailure: Allure closes its test in onTestFailure first, and a
 * picture attached later would be missing from the report. Registered in META-INF/services.
 */
public class TestListener implements IInvokedMethodListener, ISuiteListener {

    @Override
    public void beforeInvocation(IInvokedMethod method, ITestResult result) {
        if (method.isTestMethod()) {
            Evidence.begin(testName(result));
        }
    }

    @Override
    public void afterInvocation(IInvokedMethod method, ITestResult result) {
        if (method.isTestMethod() && result.getStatus() == ITestResult.FAILURE) {
            Evidence.failure();
            System.out.println("[FAILED] " + testName(result) + ": " + result.getThrowable().getMessage());
        }
    }

    /** Method name, plus the name of the data row when there is one. */
    private static String testName(ITestResult result) {
        String name = result.getMethod().getMethodName();
        Object[] row = result.getParameters();
        return row.length == 0 ? name : name + "-" + Evidence.slug(String.valueOf(row[0]));
    }

    @Override
    public void onFinish(ISuite suite) {
        Path results = Path.of(System.getProperty("allure.results.directory", "target/allure-results"));
        Map<String, String> env = new LinkedHashMap<>();
        env.put("Environment", Config.env());
        env.put("Page", Config.pageUrl());
        env.put("Browser", DriverFactory.lastBrowser());
        env.put("Selenium", new BuildInfo().getReleaseLabel());
        env.put("Java", System.getProperty("java.version"));
        env.put("OS", System.getProperty("os.name"));
        StringBuilder out = new StringBuilder();
        env.forEach((k, v) -> out.append(k).append('=').append(v.replace(":", "\\:")).append('\n'));
        try (InputStream categories = getClass().getClassLoader().getResourceAsStream("allure/categories.json")) {
            Files.createDirectories(results);
            Files.writeString(results.resolve("environment.properties"), out, StandardCharsets.UTF_8);
            if (categories != null) {
                Files.copy(categories, results.resolve("categories.json"), StandardCopyOption.REPLACE_EXISTING);
            }
        } catch (IOException e) {
            System.err.println("[TestListener] could not write the Allure environment: " + e.getMessage());
        }
    }
}
