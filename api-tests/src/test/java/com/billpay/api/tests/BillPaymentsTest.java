package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.math.BigDecimal;

import static org.hamcrest.Matchers.equalTo;
import static org.testng.Assert.assertEquals;

@Feature("Bill payments")
public class BillPaymentsTest extends BaseTest {

    @Test(description = "A paid bill leaves the account and arrives at the biller, to the halala")
    public void billAgreesWithTheLedger() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int water = api.saveBiller(Bodies.biller(2, "W-123456")).path("saved_biller_id");
        int electricity = saveElectricityBill(api);

        Response before = TestDesk.ledger();
        Response receipt = api.payBill(Bodies.bill(customer, electricity, "245.75"));
        Response after = TestDesk.ledger();

        receipt.then().statusCode(201).body("biller_name", equalTo("Electricity Co."));
        assertEquals(money(receipt, "balance_after"), "99754.25", "balance on the receipt");
        assertEquals(balanceOf(customer), "99754.25", "account");
        assertEquals(change(before, after, "paid_to_billers"), new BigDecimal("245.75"), "paid to billers");
        assertEquals(change(before, after, "total_balance"), new BigDecimal("-245.75"), "total of all accounts");
        assertEquals(after.<Integer>path("bill_payments"), before.<Integer>path("bill_payments") + 1, "bill payments");
        api.payBill(Bodies.bill(customer, water, "10")).then().statusCode(201).body("biller_name", equalTo("Water Co."));
    }

    @Test(description = "A bill over the balance is refused and nothing is paid")
    public void billOverTheBalanceIsRefused() {
        Customer customer = Customers.number(Customers.HAS_1000);
        BillPay api = BillPay.signIn(customer);
        int internet = api.savedBillers().path("[0].saved_biller_id");
        assertRefused(api.payBill(Bodies.bill(customer, internet, "1000.01")), 422, "INSUFFICIENT_FUNDS");
        assertEquals(balanceOf(customer), "1000.00");
    }

    @Test(description = "Someone else's saved biller cannot be paid")
    public void otherCustomersBillerCannotBePaid() {
        int notMine = saveElectricityBill(BillPay.signIn(Customers.fresh()));
        Customer customer = Customers.fresh();
        assertRefused(BillPay.signIn(customer).payBill(Bodies.bill(customer, notMine, "100")),
                404, "BILLER_NOT_FOUND");
        assertEquals(balanceOf(customer), "100000.00");
    }

    @Test(description = "A deleted biller cannot be paid any more")
    public void deletedBillerCannotBePaid() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int electricity = saveElectricityBill(api);
        api.deleteSavedBiller(electricity).then().statusCode(204);
        assertRefused(api.payBill(Bodies.bill(customer, electricity, "100")), 404, "BILLER_NOT_FOUND");
        assertEquals(balanceOf(customer), "100000.00");
    }

    @Test(description = "Nobody can pay a bill from someone else's account")
    public void otherAccountCannotPay() {
        BillPay thief = BillPay.signIn(Customers.fresh());
        Customer owner = Customers.fresh();
        assertRefused(thief.payBill(Bodies.bill(owner, saveElectricityBill(thief), "100")), 403, "NOT_YOUR_ACCOUNT");
        assertEquals(balanceOf(owner), "100000.00");
    }

    @Test(description = "A suspended account cannot pay a bill")
    public void suspendedAccountCannotPay() {
        Customer customer = Customers.number(Customers.SUSPENDED);
        BillPay api = BillPay.signIn(customer);
        assertRefused(api.payBill(Bodies.bill(customer, saveElectricityBill(api), "100")), 422, "ACCOUNT_NOT_ACTIVE");
        assertEquals(balanceOf(customer), "5000.00");
    }

    @Test(description = "Bills and transfers share the limits: 20000 at once, 50000 in a day")
    public void limitsHoldForBillsToo() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int electricity = saveElectricityBill(api);
        assertRefused(api.payBill(Bodies.bill(customer, electricity, "20000.01")), 422, "TRANSFER_LIMIT", "amount");

        api.payBill(Bodies.bill(customer, electricity, "20000")).then().statusCode(201);
        api.transfer(Bodies.transfer(customer, Customers.fresh(), "20000")).then().statusCode(201);
        assertRefused(api.payBill(Bodies.bill(customer, electricity, "10000.01")), 422, "DAILY_LIMIT", "amount");
        assertEquals(balanceOf(customer), "60000.00");
    }

    private static BigDecimal change(Response before, Response after, String total) {
        return new BigDecimal(money(after, total)).subtract(new BigDecimal(money(before, total)));
    }
}
