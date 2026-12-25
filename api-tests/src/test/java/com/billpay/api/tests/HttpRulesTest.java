package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.http.ContentType;
import io.restassured.http.Method;
import org.testng.annotations.Test;

import java.util.List;
import java.util.Map;

import static org.hamcrest.Matchers.equalTo;

@Feature("HTTP rules")
public class HttpRulesTest extends BaseTest {

    private static final Map<Method, List<String>> PRIVATE_ROUTES = Map.of(
            Method.GET, List.of("/api/accounts", "/api/accounts/1001/balance", "/api/accounts/1001/transactions",
                    "/api/transfers/TR0000000001", "/api/billers", "/api/saved-billers", "/api/recurring-payments"),
            Method.POST, List.of("/api/logout", "/api/transfers", "/api/saved-billers", "/api/bill-payments",
                    "/api/recurring-payments"),
            Method.PATCH, List.of("/api/recurring-payments/1"),
            Method.DELETE, List.of("/api/saved-billers/1", "/api/recurring-payments/1"));

    @Test(description = "Health tells that the app and its database are up")
    public void healthIsUp() {
        BillPay.signedOut().health().then().statusCode(200)
                .body("version", equalTo("2.0.0"))
                .body("business_date", equalTo("2026-11-01"));
    }

    @Test(description = "Every private route refuses a caller without a token or with a made-up one")
    public void privateRoutesNeedAToken() {
        for (BillPay caller : List.of(BillPay.signedOut(), BillPay.withToken("made-up-token"))) {
            PRIVATE_ROUTES.forEach((method, paths) -> paths.forEach(path ->
                    assertRefused(caller.refused(method, path), 401, "UNAUTHORIZED")));
        }
    }

    @Test(description = "The test routes stay closed without the test key")
    public void testRoutesNeedTheKey() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        api.refused(Method.POST, "/api/test/reset");
        api.balance(customer.account()).then().statusCode(200);
    }

    @Test(description = "Broken JSON and a body of another type are refused")
    public void onlyJsonIsAccepted() {
        BillPay api = BillPay.signIn(Customers.fresh());
        assertRefused(api.transferText("{\"from_account\": 9001,", ContentType.JSON), 400, "MALFORMED_JSON");
        assertRefused(api.transferText("amount=100", ContentType.URLENC), 415, "UNSUPPORTED_MEDIA_TYPE");
    }

    @Test(description = "An unknown address and a wrong method each get their own error")
    public void unknownAddressAndWrongMethod() {
        BillPay api = BillPay.signIn(Customers.fresh());
        assertRefused(api.refused(Method.GET, "/api/loans"), 404, "NOT_FOUND");
        assertRefused(api.refused(Method.DELETE, "/api/accounts"), 405, "METHOD_NOT_ALLOWED");
    }
}
