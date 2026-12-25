package com.billpay.api.config;

/** Settings of the suite. They come from environment variables only, so no password can end up in a file. */
public final class Config {

    private Config() {
    }

    public static String url() {
        String url = System.getenv("BILLPAY_URL");
        return url == null || url.isBlank() ? "http://127.0.0.1:8085" : url.strip().replaceAll("/+$", "");
    }

    public static String password() {
        return required("BILLPAY_PASSWORD", "the password the app was started with");
    }

    public static String testKey() {
        return required("BILLPAY_TEST_KEY", "the test key the app was started with");
    }

    private static String required(String name, String meaning) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Set the environment variable " + name + ": " + meaning + ".");
        }
        return value;
    }
}
