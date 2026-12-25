package com.billpay.ui.data;

import com.billpay.ui.config.Config;

import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

/** The test customers by the role they play (table "Test customers" in docs/contract.md). */
public final class Customers {

    private static final Map<Integer, Customer> ALL = Csv.file(Config.customersCsv()).stream()
            .map(row -> new Customer(Integer.parseInt(row.get("customer_id")), row.get("username"),
                    row.get("full_name"), row.get("iban")))
            .collect(Collectors.toMap(Customer::id, Function.identity()));

    /** 10,000.00 in the main account and 2,500.00 in savings. */
    public static final Customer HAPPY = number(1);
    /** Exactly 300.00. */
    public static final Customer EXACT_300 = number(2);
    /** Exactly 299.00. */
    public static final Customer HAS_299 = number(3);
    /** 1,000.00 and a saved Internet Co. bill. */
    public static final Customer BILLS = number(4);
    /** 1,000.00, used for payment days that a month does not have. */
    public static final Customer DAY_31 = number(5);
    /** 5,000.00 in a suspended account. */
    public static final Customer SUSPENDED = number(6);
    /** Used only to lock the sign in. */
    public static final Customer LOCKED = number(7);

    private Customers() {
    }

    public static Customer number(int id) {
        Customer customer = ALL.get(id);
        if (customer == null) {
            throw new IllegalStateException("Customer " + id + " is not in " + Config.customersCsv());
        }
        return customer;
    }
}
