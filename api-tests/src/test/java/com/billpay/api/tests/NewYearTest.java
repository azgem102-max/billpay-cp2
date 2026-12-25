package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;

/** It moves the business date into January, so it has a class of its own: the bank starts again after each class. */
@Feature("Recurring payments, over the new year")
public class NewYearTest extends BaseTest {

    @Test(description = "A bill is paid once in every month, from November into January")
    public void everyMonthIsPaidOnce() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        api.schedule(Bodies.recurring(customer, saveElectricityBill(api), "100", 5)).then().statusCode(201);

        Response run = TestDesk.runTo("2027-01-31");

        run.then().statusCode(200);
        assertEquals(run.jsonPath().getList("payments.date"), List.of("2026-11-05", "2026-12-03", "2027-01-05"),
                "5 December 2026 is a Saturday, so that one is paid on Thursday");
        assertEquals(balanceOf(customer), "99700.00");
        assertEquals(api.recurringPayments().path("[0].next_run_date"), "2027-02-04", "5 February is a Friday");
    }
}
