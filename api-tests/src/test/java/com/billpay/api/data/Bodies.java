package com.billpay.api.data;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

/** Valid request bodies. A test that needs a wrong one changes a single field. */
public final class Bodies {

    private Bodies() {
    }

    public static Map<String, Object> transfer(Customer from, Customer to, String amount) {
        return with(Map.of("from_account", from.account(), "to_iban", to.iban()), "amount", new BigDecimal(amount));
    }

    public static Map<String, Object> biller(int billerId, String billNumber) {
        return new HashMap<>(Map.of("biller_id", billerId, "bill_account_no", billNumber, "nickname", "Test bill"));
    }

    public static Map<String, Object> bill(Customer from, int savedBiller, String amount) {
        return with(Map.of("from_account", from.account(), "saved_biller_id", savedBiller), "amount",
                new BigDecimal(amount));
    }

    public static Map<String, Object> recurring(Customer from, int savedBiller, String amount, int payDay) {
        return with(bill(from, savedBiller, amount), "pay_day", payDay);
    }

    /** A copy with one field changed. */
    public static Map<String, Object> with(Map<String, ?> body, String field, Object value) {
        Map<String, Object> copy = new HashMap<>(body);
        copy.put(field, value);
        return copy;
    }
}
