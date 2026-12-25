package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.http.ContentType;
import io.restassured.http.Method;
import org.testng.annotations.Test;

import static org.hamcrest.Matchers.equalTo;

@Feature("HTTP rules")
public class HttpRulesTest extends BaseTest {

    @Test(description = "Health tells that the app and its database are up")
    public void healthIsUp() {
        BillPay.signedOut().health().then().statusCode(200)
                .body("version", equalTo("2.0.0"))
                .body("business_date", equalTo("2026-11-01"));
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
