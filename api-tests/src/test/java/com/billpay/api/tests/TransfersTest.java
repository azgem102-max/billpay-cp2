package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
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

@Feature("Transfers")
public class TransfersTest extends BaseTest {

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class,
            description = "Both sides change by the same amount")
    public void movesTheExactAmount(Row row) {
        Customer sender = Customers.fresh();
        Customer receiver = Customers.fresh();
        Response receipt = BillPay.signIn(sender).transfer(
                Bodies.with(Bodies.transfer(sender, receiver, row.get("amount")), "note", row.get("note")));

        receipt.then().statusCode(201)
                .body("from_account", equalTo(sender.account()))
                .body("to_iban", equalTo(receiver.iban()))
                .body("note", equalTo(row.get("note")));
        assertEquals(money(receipt, "balance_after"), row.get("sender_has"), "balance on the receipt");
        assertEquals(balanceOf(sender), row.get("sender_has"), "sender");
        assertEquals(balanceOf(receiver), row.get("receiver_has"), "receiver");
        BillPay.signIn(receiver).transactions(receiver.account()).then()
                .body("description", contains("Transfer from " + sender.maskedName()));
    }

    @Test(description = "Ten transfers of 0.10 add up to exactly one riyal")
    public void halalasDoNotDrift() {
        Customer sender = Customers.fresh();
        Customer receiver = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        for (int i = 0; i < 10; i++) {
            api.transfer(Bodies.transfer(sender, receiver, "0.10")).then().statusCode(201);
        }
        assertEquals(balanceOf(sender), "99999.00", "sender");
        assertEquals(balanceOf(receiver), "100001.00", "receiver");
    }

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class,
            description = "Refused transfer changes nothing")
    public void refusesBadTransfer(Row row) {
        Customer sender = Customers.fresh();
        Customer receiver = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        Map<String, Object> body = Bodies.transfer(sender, receiver, "100");

        assertRefused(api.transfer(Bodies.with(body, row.get("field"), row.json("value"))),
                row.number("status"), row.get("code"), row.get("field"));
        assertNothingMoved(sender, "100000.00");
        assertNothingMoved(receiver, "100000.00");
    }

    @Test(description = "A customer can send the whole balance, down to zero")
    public void exactBalanceIsEnough() {
        Customer sender = Customers.number(Customers.HAS_300);
        Response receipt = BillPay.signIn(sender).transfer(Bodies.transfer(sender, Customers.fresh(), "300"));
        receipt.then().statusCode(201);
        assertEquals(money(receipt, "balance_after"), "0.00");
    }

    @Test(description = "One riyal short is refused and no money moves")
    public void oneRiyalShortIsRefused() {
        Customer sender = Customers.number(Customers.HAS_299);
        Customer receiver = Customers.fresh();
        assertRefused(BillPay.signIn(sender).transfer(Bodies.transfer(sender, receiver, "300")),
                422, "INSUFFICIENT_FUNDS");
        assertNothingMoved(sender, "299.00");
        assertNothingMoved(receiver, "100000.00");
    }

    @Test(description = "An account cannot send money to itself")
    public void sameAccountIsRefused() {
        Customer customer = Customers.fresh();
        assertRefused(BillPay.signIn(customer).transfer(Bodies.transfer(customer, customer, "100")),
                400, "SAME_ACCOUNT");
        assertNothingMoved(customer, "100000.00");
    }

    @Test(description = "A suspended account cannot send money")
    public void suspendedAccountCannotSend() {
        Customer sender = Customers.number(Customers.SUSPENDED);
        assertRefused(BillPay.signIn(sender).transfer(Bodies.transfer(sender, Customers.fresh(), "100")),
                422, "ACCOUNT_NOT_ACTIVE");
        assertNothingMoved(sender, "5000.00");
    }

    @Test(description = "A suspended account cannot receive money")
    public void suspendedAccountCannotReceive() {
        Customer sender = Customers.fresh();
        Customer receiver = Customers.number(Customers.SUSPENDED);
        assertRefused(BillPay.signIn(sender).transfer(Bodies.transfer(sender, receiver, "100")),
                422, "ACCOUNT_NOT_ACTIVE", "to_iban");
        assertNothingMoved(sender, "100000.00");
        assertNothingMoved(receiver, "5000.00");
    }

    @Test(description = "Nobody can send money from someone else's account")
    public void otherAccountCannotBeTheSource() {
        Customer thief = Customers.fresh();
        Customer owner = Customers.fresh();
        assertRefused(BillPay.signIn(thief).transfer(Bodies.transfer(owner, thief, "100")),
                403, "NOT_YOUR_ACCOUNT");
        assertNothingMoved(owner, "100000.00");
        assertNothingMoved(thief, "100000.00");
    }

    @Test(description = "A receipt can be read back by the sender, for anyone else it does not exist")
    public void onlyTheSenderReadsTheReceipt() {
        Customer sender = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        api.transfer(Bodies.transfer(sender, Customers.fresh(), "10")).then().statusCode(201);   // not this one
        Response receipt = api.transfer(Bodies.transfer(sender, Customers.fresh(), "75.25"));
        String reference = receipt.path("reference");

        Response found = api.findTransfer(reference);
        found.then().statusCode(200)
                .body("reference", equalTo(reference))
                .body("created_at", equalTo(receipt.path("created_at")));
        assertEquals(money(found, "amount"), "75.25");
        assertRefused(BillPay.signIn(Customers.fresh()).findTransfer(reference), 404, "NOT_FOUND");
    }

    @Test(description = "The bank counts a transfer once and its total stays the same")
    public void ledgerTotalStaysTheSame() {
        Customer sender = Customers.fresh();
        Response before = TestDesk.ledger();
        BillPay.signIn(sender).transfer(Bodies.transfer(sender, Customers.fresh(), "1500.75")).then().statusCode(201);
        Response after = TestDesk.ledger();

        assertEquals(after.<Integer>path("transfers"), before.<Integer>path("transfers") + 1, "transfers");
        assertEquals(money(after, "total_balance"), money(before, "total_balance"), "total balance");
    }

    private static void assertNothingMoved(Customer customer, String balance) {
        BillPay api = BillPay.signIn(customer);
        assertEquals(money(api.balance(customer.account()), "balance"), balance, customer.username());
        api.transactions(customer.account()).then().statusCode(200).body("", empty());
    }
}
