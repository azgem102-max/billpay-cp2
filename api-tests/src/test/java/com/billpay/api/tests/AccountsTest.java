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

import java.util.List;

import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.equalTo;
import static org.testng.Assert.assertEquals;

@Feature("Accounts")
public class AccountsTest extends BaseTest {

    @Test(description = "A customer sees both own accounts and nobody else's")
    public void listsOwnAccounts() {
        Customer customer = Customers.number(Customers.TWO_ACCOUNTS);
        BillPay api = BillPay.signIn(customer);
        Response accounts = api.accounts();
        accounts.then().statusCode(200)
                .body("account_id", contains(1001, 1002))
                .body("[0].iban", equalTo(customer.iban()));
        assertEquals(moneyList(accounts, "balance"), List.of("10000.00", "2500.00"));
        assertEquals(money(api.balance(1002), "balance"), "2500.00", "the balance route agrees with the list");
    }

    @Test(description = "Someone else's account is closed, an unknown one does not exist")
    public void otherAccountsAreClosed() {
        BillPay api = BillPay.signIn(Customers.fresh());
        int notMine = Customers.fresh().account();
        assertRefused(api.balance(notMine), 403, "NOT_YOUR_ACCOUNT");
        assertRefused(api.transactions(notMine), 403, "NOT_YOUR_ACCOUNT");
        assertRefused(api.balance(999999), 404, "NOT_FOUND");
    }

    @Test(description = "The history lists each movement, newest first, with the balance after it")
    public void historyIsNewestFirst() {
        Customer customer = Customers.fresh();
        Customer friend = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int electricity = saveElectricityBill(api);
        api.transfer(Bodies.transfer(customer, friend, "100")).then().statusCode(201);
        BillPay.signIn(friend).transfer(Bodies.transfer(friend, customer, "40")).then().statusCode(201);
        api.payBill(Bodies.bill(customer, electricity, "25.50")).then().statusCode(201);

        Response history = api.transactions(customer.account());
        history.then().statusCode(200).body("type", contains("bill", "transfer_in", "transfer_out"));
        assertEquals(moneyList(history, "amount"), List.of("-25.50", "40.00", "-100.00"));
        assertEquals(moneyList(history, "balance_after"), List.of("99914.50", "99940.00", "99900.00"));
        api.transactions(customer.account(), "1").then().statusCode(200).body("type", contains("bill"));
        api.transactions(customer.account(), "100").then().statusCode(200).body("size()", equalTo(3));
    }

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class, description = "Bad history limit")
    public void refusesBadLimit(Row row) {
        Customer customer = Customers.fresh();
        assertRefused(BillPay.signIn(customer).transactions(customer.account(), row.get("limit")),
                400, "INVALID_FIELD", "limit");
    }
}
