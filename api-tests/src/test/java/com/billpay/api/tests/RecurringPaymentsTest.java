package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Cases;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import com.billpay.api.data.Row;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.util.Map;

import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.empty;
import static org.hamcrest.Matchers.equalTo;
import static org.testng.Assert.assertEquals;

/** Setting up, changing and cancelling. The business date stays at Sunday 2026-11-01 in this class. */
@Feature("Recurring payments")
public class RecurringPaymentsTest extends BaseTest {

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class, description = "Next payment date")
    public void worksOutTheNextDate(Row row) {
        schedule(Customers.fresh(), row.number("pay_day")).then().statusCode(201)
                .body("status", equalTo("active"))
                .body("next_run_date", equalTo(row.get("next_run_date")));
    }

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class, description = "Bad payment day")
    public void refusesBadPayDay(Row row) {
        Customer customer = Customers.fresh();
        assertRefused(schedule(customer, row.number("pay_day")), 400, "INVALID_FIELD", "pay_day");
        BillPay.signIn(customer).recurringPayments().then().statusCode(200).body("", empty());
    }

    @Test(description = "A new amount and day are saved and move the next payment, and no other payment")
    public void changesAmountAndDay() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int electricity = saveElectricityBill(api);
        api.schedule(Bodies.recurring(customer, electricity, "60", 23)).then().statusCode(201);
        int id = api.schedule(Bodies.recurring(customer, electricity, "50", 10)).path("schedule_id");

        api.changeSchedule(id, Map.of("amount", 75.5, "pay_day", 16)).then().statusCode(200)
                .body("schedule_id", equalTo(id));
        Response list = api.recurringPayments();
        list.then().statusCode(200)
                .body("pay_day", contains(23, 16))
                .body("next_run_date", contains("2026-11-23", "2026-11-16"));
        assertEquals(money(list, "[0].amount"), "60.00", "the other payment");
        assertEquals(money(list, "[1].amount"), "75.50");
        assertRefused(api.changeSchedule(id, Map.of("note", "nothing to change")), 400, "INVALID_FIELD");
    }

    @Test(description = "A cancelled payment stays cancelled")
    public void cancelIsFinal() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int id = schedule(customer, 10).path("schedule_id");

        api.cancelSchedule(id).then().statusCode(204);
        api.recurringPayments().then().statusCode(200).body("status", contains("cancelled"));
        assertRefused(api.changeSchedule(id, Map.of("amount", 75)), 409, "CANCELLED");
        assertRefused(api.cancelSchedule(id), 409, "CANCELLED");
    }

    @Test(description = "A customer cannot change or cancel someone else's payment")
    public void otherCustomersPaymentIsOutOfReach() {
        Customer owner = Customers.fresh();
        int id = schedule(owner, 10).path("schedule_id");
        BillPay stranger = BillPay.signIn(Customers.fresh());

        assertRefused(stranger.changeSchedule(id, Map.of("amount", 1)), 404, "NOT_FOUND");
        assertRefused(stranger.cancelSchedule(id), 404, "NOT_FOUND");
        BillPay.signIn(owner).recurringPayments().then().body("status", contains("active"));
    }

    @Test(description = "Nobody can plan a payment from someone else's account")
    public void otherAccountCannotBeTheSource() {
        BillPay thief = BillPay.signIn(Customers.fresh());
        Customer owner = Customers.fresh();
        assertRefused(thief.schedule(Bodies.recurring(owner, saveElectricityBill(thief), "50", 10)),
                403, "NOT_YOUR_ACCOUNT");
        thief.recurringPayments().then().statusCode(200).body("", empty());
    }

    @Test(description = "Someone else's saved biller cannot be planned")
    public void otherCustomersBillerCannotBePlanned() {
        int notMine = saveElectricityBill(BillPay.signIn(Customers.fresh()));
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        assertRefused(api.schedule(Bodies.recurring(customer, notMine, "50", 10)), 404, "BILLER_NOT_FOUND");
        api.recurringPayments().then().statusCode(200).body("", empty());
    }

    @Test(description = "A suspended account cannot plan a payment")
    public void suspendedAccountCannotPlan() {
        Customer customer = Customers.number(Customers.SUSPENDED);
        assertRefused(schedule(customer, 10), 422, "ACCOUNT_NOT_ACTIVE");
        BillPay.signIn(customer).recurringPayments().then().statusCode(200).body("", empty());
    }

    @Test(description = "20000 can be planned, one halala more cannot, neither new nor as a change")
    public void amountHasALimit() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int electricity = saveElectricityBill(api);
        assertRefused(api.schedule(Bodies.recurring(customer, electricity, "20000.01", 10)),
                400, "INVALID_FIELD", "amount");

        Response planned = api.schedule(Bodies.recurring(customer, electricity, "20000", 10));
        planned.then().statusCode(201);
        assertRefused(api.changeSchedule(planned.path("schedule_id"), Map.of("amount", 20000.01)),
                400, "INVALID_FIELD", "amount");
        assertEquals(money(api.recurringPayments(), "[0].amount"), "20000.00");
    }

    private static Response schedule(Customer customer, int payDay) {
        BillPay api = BillPay.signIn(customer);
        return api.schedule(Bodies.recurring(customer, saveElectricityBill(api), "50", payDay));
    }
}
