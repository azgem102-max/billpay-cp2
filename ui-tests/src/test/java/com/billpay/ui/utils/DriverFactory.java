package com.billpay.ui.utils;

import com.billpay.ui.config.Config;
import org.openqa.selenium.Capabilities;
import org.openqa.selenium.HasCapabilities;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WindowType;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.logging.LogType;
import org.openqa.selenium.logging.LoggingPreferences;
import org.openqa.selenium.remote.RemoteWebDriver;

import java.net.MalformedURLException;
import java.net.URI;
import java.util.Map;
import java.util.logging.Level;

/**
 * Creates and owns the browser. Without remote.url Selenium Manager finds the local Chrome; with
 * it (-Denv=ci) Chrome runs in the Selenium container. Tests never see a WebDriver.
 */
public final class DriverFactory {

    /** Desktop is the window from config.properties; phone is 390 points wide with touch. */
    public enum Device { DESKTOP, PHONE }

    private static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();
    private static volatile String lastBrowser = "not started";

    private DriverFactory() {
    }

    public static void start(Device device) {
        ChromeOptions options = options(device);
        String remote = Config.get("remote.url");
        WebDriver driver = "none".equals(remote) ? new ChromeDriver(options) : remote(remote, options);
        DRIVER.set(driver);
        if (driver instanceof HasCapabilities browser) {
            Capabilities caps = browser.getCapabilities();
            lastBrowser = caps.getBrowserName() + " " + caps.getBrowserVersion();
        }
    }

    public static WebDriver get() {
        return DRIVER.get();
    }

    /** A new tab has its own history and session storage, so no test inherits a signed-in page. */
    public static void freshTab() {
        WebDriver driver = DRIVER.get();
        String old = driver.getWindowHandle();
        driver.switchTo().newWindow(WindowType.TAB);
        String fresh = driver.getWindowHandle();
        driver.switchTo().window(old).close();
        driver.switchTo().window(fresh);
    }

    public static void quit() {
        WebDriver driver = DRIVER.get();
        if (driver != null) {
            try {
                driver.quit();
            } finally {
                DRIVER.remove();
            }
        }
    }

    /** e.g. "chrome 159.0.8154.113", for the environment box of the Allure report. */
    public static String lastBrowser() {
        return lastBrowser;
    }

    private static WebDriver remote(String url, ChromeOptions options) {
        try {
            return new RemoteWebDriver(URI.create(url).toURL(), options);
        } catch (MalformedURLException e) {
            throw new IllegalArgumentException("remote.url is not a valid address: " + url, e);
        }
    }

    private static ChromeOptions options(Device device) {
        ChromeOptions options = new ChromeOptions();
        if (Config.headless()) {
            options.addArguments("--headless=new");
        }
        options.addArguments("--no-sandbox", "--disable-dev-shm-usage", "--no-first-run",
                "--disable-search-engine-choice-screen", "--force-prefers-reduced-motion", "--hide-scrollbars",
                "--lang=en-US");
        if (device == Device.PHONE) {
            options.setExperimentalOption("mobileEmulation", Map.of("deviceMetrics",
                    Map.of("width", 390, "height", 844, "pixelRatio", 3.0, "touch", true, "mobile", true)));
        } else {
            options.addArguments("--window-size=" + Config.get("window"),
                    "--force-device-scale-factor=" + Config.get("scale"));
        }
        LoggingPreferences logs = new LoggingPreferences();
        logs.enable(LogType.BROWSER, Level.ALL);
        options.setCapability("goog:loggingPrefs", logs);
        String binary = System.getenv("CHROME_BIN");
        if (binary != null && !binary.isBlank() && "none".equals(Config.get("remote.url"))) {
            options.setBinary(binary);
        }
        return options;
    }
}
