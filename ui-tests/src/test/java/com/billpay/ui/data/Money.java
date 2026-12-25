package com.billpay.ui.data;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Amounts in SAR with two decimals, read from the page ("10,000.00") or written in a test. */
public final class Money {

    private static final Pattern ON_PAGE = Pattern.compile("([-\u2212\u2013])?\\s*(?:SAR\\s*)?(\\d{1,3}(?:,\\d{3})*\\.\\d{2})(?!\\d)");

    private Money() {
    }

    public static BigDecimal sar(String amount) {
        return new BigDecimal(amount).setScale(2, RoundingMode.UNNECESSARY);
    }

    /** Fails on "10000.0" or "10000.00": the contract asks for "10,000.00". */
    public static BigDecimal fromPage(String text) {
        Matcher m = ON_PAGE.matcher(text);
        if (!m.find() || (m.start(2) > 0 && Character.isDigit(text.charAt(m.start(2) - 1)))) {
            throw new IllegalArgumentException("No amount like 10,000.00 in the page text: '" + text + "'");
        }
        BigDecimal value = sar(m.group(2).replace(",", ""));
        return m.group(1) == null ? value : value.negate();
    }
}
