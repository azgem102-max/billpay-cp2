package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.time.LocalDate;

import static org.hamcrest.Matchers.containsString;
import static org.testng.Assert.assertEquals;

/** The daily limit: 50000 from one account in one business day. */
@Feature("Transfer limits")
public class TransferLimitsTest extends BaseTest {

    @Test(description = "50000 in a day is allowed, one halala more is not")
    public void dailyLimitIsExact() {
        Customer sender = Customers.fresh();
        Customer friend = Customers.fresh();
        BillPay.signIn(friend).transfer(Bodies.transfer(friend, sender, "5000")).then().statusCode(201);   // no extra room
        send(sender, "20000").then().statusCode(201);
        send(sender, "20000").then().statusCode(201);
        send(sender, "10000").then().statusCode(201);
        assertRefused(send(sender, "0.01"), 422, "DAILY_LIMIT");
        assertEquals(balanceOf(sender), "55000.00");
    }

    @Test(description = "A refused transfer does not use up the daily limit")
    public void refusedTransferDoesNotCount() {
        Customer sender = Customers.fresh();
        send(sender, "20000").then().statusCode(201);
        send(sender, "20000").then().statusCode(201);
        Response refused = send(sender, "10000.01");
        assertRefused(refused, 422, "DAILY_LIMIT");
        refused.then().body("error.message", containsString(" 10,000.00 SAR more today"));
        send(sender, "10000").then().statusCode(201);
    }

    @Test(description = "The daily limit starts again on the next day")
    public void limitStartsAgainNextDay() {
        Customer sender = Customers.fresh();
        send(sender, "20000").then().statusCode(201);
        send(sender, "20000").then().statusCode(201);
        assertRefused(send(sender, "20000"), 422, "DAILY_LIMIT");
        LocalDate today = LocalDate.parse(BillPay.signedOut().health().path("business_date"));
        TestDesk.runTo(today.plusDays(1).toString()).then().statusCode(200);
        send(sender, "20000").then().statusCode(201);
    }

    private static Response send(Customer sender, String amount) {
        return BillPay.signIn(sender).transfer(
                Bodies.transfer(sender, Customers.number(Customers.TWO_ACCOUNTS), amount));
    }
}
