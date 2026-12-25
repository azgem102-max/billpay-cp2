package com.billpay.api.data;

import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.stream.Collectors;

/** The people in customers.masked.csv, the same file the app loads. */
public final class Customers {

    /** Two accounts, 10000.00 and 2500.00, and a saved electricity bill with id 1. */
    public static final int TWO_ACCOUNTS = 1;
    public static final int HAS_300 = 2;
    public static final int HAS_299 = 3;
    public static final int HAS_1000 = 4;
    public static final int ALSO_HAS_1000 = 5;
    public static final int SUSPENDED = 6;
    public static final int TO_BE_LOCKED = 7;

    private static final int FIRST_SPARE = 9;
    private static final Map<Integer, Customer> ALL = Csv.read(Path.of("..", "test-data", "customers.masked.csv"))
            .stream()
            .map(row -> new Customer(Integer.parseInt(row.get("customer_id")), row.get("username"),
                    row.get("full_name").replace("Customer", "C*******"), row.get("iban")))
            .collect(Collectors.toMap(Customer::id, Function.identity()));
    private static final AtomicInteger NEXT = new AtomicInteger(FIRST_SPARE);

    private Customers() {
    }

    public static Customer number(int id) {
        Customer customer = ALL.get(id);
        if (customer == null) {
            throw new IllegalStateException("There is no customer " + id + " in customers.masked.csv.");
        }
        return customer;
    }

    /** A customer no other test uses, with 100000.00 in the account. */
    public static Customer fresh() {
        return number(NEXT.getAndIncrement());
    }
}
