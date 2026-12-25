package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.hamcrest.Matchers.equalTo;
import static org.testng.Assert.assertEquals;

/** A phone that loses the answer sends the same transfer again. The money must move once. */
@Feature("Idempotency key")
public class IdempotencyTest extends BaseTest {

    @Test(description = "The same key and body twice move the money once")
    public void sameKeyMovesMoneyOnce() {
        Customer sender = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        Map<String, Object> body = Bodies.transfer(sender, Customers.fresh(), "500");
        String key = UUID.randomUUID().toString();

        Response first = api.transfer(body, key);
        first.then().statusCode(201);
        Response again = api.transfer(body, key);
        again.then().statusCode(200).body("", equalTo(first.path("")));
        assertEquals(balanceOf(sender), "99500.00");

        api.transfer(body, UUID.randomUUID().toString()).then().statusCode(201);   // a new key is a new transfer
        assertEquals(balanceOf(sender), "99000.00");
    }

    @Test(description = "The same key with another amount is refused and moves nothing more")
    public void sameKeyWithAnotherBodyIsRefused() {
        Customer sender = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        Map<String, Object> body = Bodies.transfer(sender, Customers.fresh(), "500");
        String key = UUID.randomUUID().toString();

        api.transfer(body, key).then().statusCode(201);
        assertRefused(api.transfer(Bodies.with(body, "amount", 600), key), 409, "KEY_REUSED");
        assertRefused(api.transfer(body, "k".repeat(101)), 400, "INVALID_FIELD");   // a key has at most 100 letters
        assertEquals(balanceOf(sender), "99500.00");
    }

    @Test(description = "Two customers can use the same key, each one's money moves")
    public void keyBelongsToOneCustomer() {
        String key = UUID.randomUUID().toString();
        for (Customer sender : List.of(Customers.fresh(), Customers.fresh())) {
            BillPay.signIn(sender).transfer(Bodies.transfer(sender, Customers.fresh(), "500"), key)
                    .then().statusCode(201);
            assertEquals(balanceOf(sender), "99500.00", sender.username());
        }
    }
}
