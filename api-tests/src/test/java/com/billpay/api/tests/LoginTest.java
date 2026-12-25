package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.config.Config;
import com.billpay.api.data.Cases;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import com.billpay.api.data.Row;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.util.HashMap;
import java.util.Map;

import static org.hamcrest.Matchers.equalTo;

@Feature("Login")
public class LoginTest extends BaseTest {

    @Test(description = "The right password opens the customer's own session")
    public void rightPasswordSignsIn() {
        Customer customer = Customers.fresh();
        logIn(customer, Config.password()).then().statusCode(200).body("customer_id", equalTo(customer.id()));
    }

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class, description = "Bad login")
    public void refusesBadLogin(Row row) {
        Map<String, String> body = new HashMap<>(Map.of("username", row.get("username")));
        switch (row.get("password")) {
            case "" -> { }
            case "the right one" -> body.put("password", Config.password());
            default -> body.put("password", row.get("password"));
        }
        Response answer = BillPay.signedOut().login(body);
        assertRefused(answer, row.number("status"), row.get("code"));
    }

    @Test(description = "Three wrong passwords lock this login, even for the right password, and no other login")
    public void threeWrongPasswordsLock() {
        Customer customer = Customers.number(Customers.TO_BE_LOCKED);
        for (int attempt = 1; attempt <= 3; attempt++) {
            assertRefused(logIn(customer, "wrong"), 401, "INVALID_CREDENTIALS");
        }
        assertRefused(logIn(customer, Config.password()), 423, "LOCKED");
        logIn(Customers.fresh(), Config.password()).then().statusCode(200);
        assertRefused(logIn(customer, Config.password()), 423, "LOCKED");
    }

    @Test(description = "A good login clears the count of wrong passwords")
    public void goodLoginClearsTheCount() {
        Customer customer = Customers.fresh();
        for (int round = 1; round <= 2; round++) {
            assertRefused(logIn(customer, "wrong"), 401, "INVALID_CREDENTIALS");
            assertRefused(logIn(customer, "wrong"), 401, "INVALID_CREDENTIALS");
            logIn(customer, Config.password()).then().statusCode(200);
        }
    }

    @Test(description = "After logout the token is dead")
    public void logoutKillsTheToken() {
        BillPay api = BillPay.signIn(Customers.fresh());
        api.logout().then().statusCode(204);
        assertRefused(api.accounts(), 401, "UNAUTHORIZED");
    }

    private static Response logIn(Customer customer, String password) {
        return BillPay.signedOut().login(Map.of("username", customer.username(), "password", password));
    }
}
