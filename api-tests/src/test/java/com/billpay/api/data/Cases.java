package com.billpay.api.data;

import org.testng.annotations.DataProvider;

import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.Iterator;

/** Feeds a test from the CSV file with the name of the test method, one run for each line. */
public final class Cases {

    public static final String FROM_CSV = "csv";

    private Cases() {
    }

    @DataProvider(name = FROM_CSV)
    public static Iterator<Object[]> rows(Method test) {
        return Csv.read(Path.of("src", "test", "resources", "data", test.getName() + ".csv")).stream()
                .map(row -> new Object[]{row})
                .iterator();
    }
}
