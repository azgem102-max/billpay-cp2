package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.Test;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.testng.Assert.assertEquals;

/**
 * One November, lived once before the tests: six customers set up a payment, the business date goes to the 30th,
 * and each test looks at one of them.
 */
@Feature("Recurring payments, a month later")
public class RecurringRunTest extends BaseTest {

    private final List<Map<String, Object>> runs = new ArrayList<>();
    private int onDay31;
    private int onFriday;
    private int neverEnough;
    private int toppedUp;
    private int cancelled;
    private int savedAgain;
    private Customer busyCustomer;

    @BeforeClass
    public void liveThroughNovember() {
        onDay31 = schedule(Customers.ALSO_HAS_1000, "50", 31);
        onFriday = schedule(Customers.HAS_1000, "40", 6);
        neverEnough = schedule(Customers.HAS_299, "300", 12);
        toppedUp = schedule(Customers.HAS_300, "400", 17);
        cancelled = schedule(Customers.TWO_ACCOUNTS, "10", 10);
        BillPay.signIn(Customers.number(Customers.TWO_ACCOUNTS)).cancelSchedule(cancelled).then().statusCode(204);

        busyCustomer = Customers.fresh();
        BillPay busy = BillPay.signIn(busyCustomer);
        savedAgain = busy.schedule(Bodies.recurring(busyCustomer, saveElectricityBill(busy), "60", 17))
                .path("schedule_id");

        runTo("2026-11-17");
        busy.changeSchedule(savedAgain, Map.of("pay_day", 17)).then().statusCode(200);
        Customer friend = Customers.fresh();
        BillPay.signIn(friend).transfer(Bodies.transfer(friend, Customers.number(Customers.HAS_300), "100"))
                .then().statusCode(201);
        runTo("2026-11-30");
    }

    @Test(description = "Day 31 is paid on 30 November and then waits for 31 December")
    public void day31IsPaidOnTheLastDay() {
        assertEquals(runsOf(onDay31), List.of("2026-11-30 paid"));
        assertEquals(balanceOf(Customers.number(Customers.ALSO_HAS_1000)), "950.00");
        String next = BillPay.signIn(Customers.number(Customers.ALSO_HAS_1000)).recurringPayments()
                .path("[0].next_run_date");
        assertEquals(next, "2026-12-31");
    }

    @Test(description = "A payment due on Friday is paid once, on Thursday")
    public void fridayIsPaidOnThursday() {
        assertEquals(runsOf(onFriday), List.of("2026-11-05 paid"));
        assertEquals(balanceOf(Customers.number(Customers.HAS_1000)), "960.00");
    }

    @Test(description = "With too little money it is tried again on the next business day, then not any more")
    public void lowBalanceIsTriedOnceMore() {
        assertEquals(runsOf(neverEnough), List.of("2026-11-12 failed", "2026-11-15 failed"));
        assertEquals(balanceOf(Customers.number(Customers.HAS_299)), "299.00");
    }

    @Test(description = "Money that arrives in time lets the second try pass")
    public void secondTryPassesAfterATopUp() {
        assertEquals(runsOf(toppedUp), List.of("2026-11-17 failed", "2026-11-18 paid"));
        assertEquals(balanceOf(Customers.number(Customers.HAS_300)), "0.00");
    }

    @Test(description = "A cancelled payment never runs")
    public void cancelledPaymentNeverRuns() {
        assertEquals(runsOf(cancelled), List.of());
        assertEquals(balanceOf(Customers.number(Customers.TWO_ACCOUNTS)), "10000.00");
    }

    @Test(description = "Saving the plan again on its payment day does not pay twice")
    public void savingAgainDoesNotPayTwice() {
        assertEquals(runsOf(savedAgain), List.of("2026-11-17 paid"));
        assertEquals(balanceOf(busyCustomer), "99940.00");
    }

    @Test(description = "After the month the books still balance")
    public void booksBalance() {
        Response ledger = TestDesk.ledger();
        assertEquals(money(ledger, "paid_to_billers"), "550.00", "50 + 40 + 400 + 60");
        BigDecimal inAccounts = new BigDecimal(money(ledger, "total_balance"));
        BigDecimal atBillers = new BigDecimal(money(ledger, "paid_to_billers"));
        assertEquals(inAccounts.add(atBillers).toString(), money(ledger, "opening_total"), "accounts + billers");
    }

    @Test(description = "The business date cannot go back")
    public void dateCannotGoBack() {
        assertRefused(TestDesk.runTo("2026-11-01"), 400, "INVALID_FIELD", "date");
    }

    private static int schedule(int customerId, String amount, int payDay) {
        Customer customer = Customers.number(customerId);
        BillPay api = BillPay.signIn(customer);
        int savedBiller = api.savedBillers().path("[0].saved_biller_id");
        Response created = api.schedule(Bodies.recurring(customer, savedBiller, amount, payDay));
        created.then().statusCode(201);
        return created.path("schedule_id");
    }

    private void runTo(String date) {
        Response run = TestDesk.runTo(date);
        run.then().statusCode(200);
        runs.addAll(run.jsonPath().getList("payments"));
    }

    private List<String> runsOf(int schedule) {
        return runs.stream()
                .filter(run -> run.get("schedule_id").equals(schedule))
                .map(run -> run.get("date") + " " + run.get("status"))
                .toList();
    }
}
