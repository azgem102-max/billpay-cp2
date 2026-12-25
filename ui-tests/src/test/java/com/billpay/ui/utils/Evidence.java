package com.billpay.ui.utils;

import io.qameta.allure.Allure;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.TimeoutException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.logging.LogEntry;
import org.openqa.selenium.logging.LogType;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Locale;

/**
 * Pictures of what the customer saw. Every named step is attached to Allure and saved as
 * target/steps/&lt;TestName&gt;/&lt;nn&gt;-&lt;step&gt;.png; a failure also keeps the address and the console.
 */
public final class Evidence {

    /** True when nothing on the page is moving, so the picture is not taken halfway. */
    private static final String STILL = """
            return document.readyState === 'complete' && document.fonts.status === 'loaded'
                && document.getAnimations().every(a => a.playState !== 'running'
                    || !isFinite(a.effect.getComputedTiming().endTime));""";

    private static final ThreadLocal<String> TEST = ThreadLocal.withInitial(() -> "unknown");
    private static final ThreadLocal<Integer> COUNT = ThreadLocal.withInitial(() -> 0);

    private Evidence() {
    }

    static void begin(String testName) {
        TEST.set(testName);
        COUNT.set(0);
    }

    public static void shot(String step) {
        WebDriver driver = DriverFactory.get();
        waitUntilStill(driver);
        byte[] png = png(driver);
        int number = COUNT.get() + 1;
        COUNT.set(number);
        Allure.addAttachment(step, "image/png", new ByteArrayInputStream(png), "png");
        save(Path.of("target", "steps", TEST.get(), String.format("%02d-%s.png", number, slug(step))), png);
    }

    static void failure() {
        WebDriver driver = DriverFactory.get();
        if (driver == null) {
            return;
        }
        attempt("screenshot", () -> {
            byte[] png = png(driver);
            Allure.addAttachment("Failure screenshot", "image/png", new ByteArrayInputStream(png), "png");
            save(Path.of("target", "screenshots", TEST.get() + ".png"), png);
        });
        attempt("page address", () -> Allure.addAttachment("Page address", "text/plain", driver.getCurrentUrl()));
        attempt("browser console", () -> Allure.addAttachment("Browser console", "text/plain", console(driver)));
    }

    static String slug(String text) {
        return text.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-").replaceAll("^-|-$", "");
    }

    private static String console(WebDriver driver) {
        StringBuilder out = new StringBuilder();
        for (LogEntry entry : driver.manage().logs().get(LogType.BROWSER)) {
            out.append(entry.getLevel()).append("  ").append(entry.getMessage()).append('\n');
        }
        return out.isEmpty() ? "(the console is empty)" : out.toString();
    }

    private static void waitUntilStill(WebDriver driver) {
        try {
            new WebDriverWait(driver, Duration.ofSeconds(3), Duration.ofMillis(50))
                    .until(d -> Boolean.TRUE.equals(((JavascriptExecutor) d).executeScript(STILL)));
        } catch (TimeoutException stillMoving) {
            // A picture of a moving page is better than no picture, and it is not what the test checks.
        }
    }

    private static byte[] png(WebDriver driver) {
        return ((TakesScreenshot) driver).getScreenshotAs(OutputType.BYTES);
    }

    private static void save(Path file, byte[] png) {
        try {
            Files.createDirectories(file.getParent());
            Files.write(file, png);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** Collecting evidence must never hide the real reason of a failure. */
    private static void attempt(String what, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException e) {
            System.err.println("[Evidence] no " + what + " for " + TEST.get() + ": " + e.getMessage());
        }
    }
}
