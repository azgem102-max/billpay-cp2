package com.billpay.api.client;

import com.billpay.api.config.Config;
import io.restassured.http.Method;
import io.restassured.response.Response;

import java.util.Map;

/** The routes under /api/test: start again, move the business date, read the books of the whole bank. */
public final class TestDesk {

    private TestDesk() {
    }

    public static void reset() {
        http().send(Method.POST, "/api/test/reset", null, "reset").then().statusCode(200);
    }

    public static Response runTo(String date) {
        return http().send(Method.POST, "/api/test/run-to", Map.of("date", date), "run-to");
    }

    public static Response ledger() {
        Response ledger = http().send(Method.GET, "/api/test/ledger", null, "ledger");
        ledger.then().statusCode(200);
        return ledger;
    }

    private static Http http() {
        return new Http(Map.of("X-Test-Key", Config.testKey()));
    }
}
