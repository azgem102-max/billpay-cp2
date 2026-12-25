package com.billpay.ui.data;

import org.testng.annotations.DataProvider;

import java.time.LocalDate;
import java.util.Map;

/** Data rows from src/test/resources/data for the data-driven tests. */
public final class Cases {

    /** A transfer that must be refused, the one place where the message belongs, and its words. */
    public record Mistake(String name, Customer customer, String iban, String amount, String place,
                          String message) {
        @Override
        public String toString() {
            return name;
        }
    }

    public record NextDate(String name, int payDay, LocalDate expected) {
        @Override
        public String toString() {
            return name;
        }
    }

    private Cases() {
    }

    @DataProvider(name = "transferMistakes")
    public static Object[] transferMistakes() {
        return Csv.resource("data/transfer_mistakes.csv").stream().map(row -> new Mistake(row.get("case"),
                Customers.number(Integer.parseInt(row.get("customer"))), iban(row), row.get("amount"),
                row.get("place"), row.get("message"))).toArray();
    }

    @DataProvider(name = "nextDates")
    public static Object[] nextDates() {
        return Csv.resource("data/next_dates.csv").stream().map(row -> new NextDate(row.get("case"),
                Integer.parseInt(row.get("pay_day")), LocalDate.parse(row.get("next_date")))).toArray();
    }

    /** "customer002" stands for the IBAN of that customer, so no IBAN is copied by hand. */
    private static String iban(Map<String, String> row) {
        String to = row.get("to");
        return to.startsWith("customer") ? Customers.number(Integer.parseInt(to.substring(8))).iban() : to;
    }
}
