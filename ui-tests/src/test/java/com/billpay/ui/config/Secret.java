package com.billpay.ui.config;

/** A value that must not reach a log or the Allure report: printing it shows only dots. */
public final class Secret {

    private final String value;

    private Secret(String value) {
        this.value = value;
    }

    public static Secret of(String value) {
        return new Secret(value);
    }

    public String reveal() {
        return value;
    }

    @Override
    public String toString() {
        return "••••••";
    }
}
