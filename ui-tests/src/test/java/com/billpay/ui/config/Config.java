package com.billpay.ui.config;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Locale;
import java.util.Properties;

/**
 * Single entry point for settings. Browser settings come from config/config.properties and can be
 * overridden with -Dkey or an environment variable. The addresses and the two secrets come only
 * from BILLPAY_* environment variables, so neither the code nor a file ever holds them.
 */
public final class Config {

    private static final Properties FILE = load();

    private Config() {
    }

    /** Address that the test program calls (reset, run-to). */
    public static String apiUrl() {
        return trimSlash(optional("BILLPAY_URL", "http://127.0.0.1:8085"));
    }

    /** Address that the browser opens. Differs from apiUrl() when the browser runs in a container. */
    public static String pageUrl() {
        return trimSlash(optional("BILLPAY_PAGE_URL", apiUrl()));
    }

    public static Secret password() {
        return Secret.of(required("BILLPAY_PASSWORD", "the password of the test customers"));
    }

    public static Secret testKey() {
        return Secret.of(required("BILLPAY_TEST_KEY", "the key that opens /api/test/*"));
    }

    public static String env() {
        String value = System.getProperty("env");
        return isSet(value) ? value.trim() : FILE.getProperty("env", "local");
    }

    public static boolean headless() {
        return Boolean.parseBoolean(get("headless"));
    }

    public static Duration timeout() {
        return Duration.ofSeconds(Long.parseLong(get("timeout.seconds")));
    }

    public static Path customersCsv() {
        return Path.of(get("customers.csv"));
    }

    public static String get(String key) {
        String[] candidates = {
                System.getProperty(key),
                System.getenv(key.toUpperCase(Locale.ROOT).replace('.', '_')),
                FILE.getProperty(env() + "." + key),
                FILE.getProperty(key)};
        for (String value : candidates) {
            if (isSet(value)) {
                return value.trim();
            }
        }
        throw new IllegalStateException("Missing setting '" + key + "' for env '" + env() + "'");
    }

    private static String required(String variable, String meaning) {
        String value = System.getenv(variable);
        if (!isSet(value)) {
            throw new IllegalStateException("Environment variable " + variable + " is not set. It is " + meaning
                    + ". Start the app and this suite with the same value (see ui-tests/README.md).");
        }
        return value;
    }

    private static String optional(String variable, String fallback) {
        String value = System.getenv(variable);
        return isSet(value) ? value.trim() : fallback;
    }

    private static String trimSlash(String url) {
        return url.endsWith("/") ? url.substring(0, url.length() - 1) : url;
    }

    private static boolean isSet(String value) {
        return value != null && !value.isBlank();
    }

    private static Properties load() {
        Properties props = new Properties();
        try (InputStream in = Config.class.getClassLoader().getResourceAsStream("config/config.properties")) {
            if (in == null) {
                throw new IllegalStateException("config/config.properties is missing from the test classpath");
            }
            props.load(new InputStreamReader(in, StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return props;
    }
}
