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

import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.empty;
import static org.hamcrest.Matchers.equalTo;

@Feature("Billers")
public class BillersTest extends BaseTest {

    @Test(description = "The bank offers its five billers")
    public void listsTheBillers() {
        BillPay.signIn(Customers.fresh()).billers().then().statusCode(200)
                .body("name", contains("Electricity Co.", "Water Co.", "Telecom Co.", "Internet Co.",
                        "Municipality Fees"));
    }

    @Test(description = "A saved biller appears in the list and is gone after it is deleted")
    public void savesAndDeletesABiller() {
        BillPay api = BillPay.signIn(Customers.fresh());
        Response saved = api.saveBiller(Bodies.biller(2, "W-123456"));
        saved.then().statusCode(201)
                .body("biller_name", equalTo("Water Co."))
                .body("bill_account_no", equalTo("W-123456"));
        int id = saved.path("saved_biller_id");
        api.savedBillers().then().statusCode(200).body("saved_biller_id", contains(id));
        int other = saveElectricityBill(api);

        api.deleteSavedBiller(id).then().statusCode(204);
        api.savedBillers().then().statusCode(200).body("saved_biller_id", contains(other));
        assertRefused(api.deleteSavedBiller(id), 404, "NOT_FOUND");
        api.saveBiller(Bodies.biller(2, "W-123456")).then().statusCode(201);   // and it can come back
    }

    @Test(dataProvider = Cases.FROM_CSV, dataProviderClass = Cases.class, description = "Bad biller")
    public void refusesBadBiller(Row row) {
        BillPay api = BillPay.signIn(Customers.fresh());
        assertRefused(api.saveBiller(Bodies.with(Bodies.biller(1, "E-123456"), row.get("field"), row.json("value"))),
                row.number("status"), row.get("code"), row.get("field"));
        api.savedBillers().then().statusCode(200).body("", empty());
    }

    @Test(description = "The same bill cannot be saved twice")
    public void refusesTheSameBillTwice() {
        BillPay api = BillPay.signIn(Customers.fresh());
        saveElectricityBill(api);
        assertRefused(api.saveBiller(Bodies.biller(1, "E-654321")), 409, "ALREADY_SAVED");
        api.saveBiller(Bodies.biller(1, "E-654322")).then().statusCode(201);   // the bill of a second home
        api.saveBiller(Bodies.biller(2, "E-654321")).then().statusCode(201);   // the same number at another company
    }

    @Test(description = "A customer cannot delete someone else's saved biller")
    public void cannotDeleteSomeoneElsesBiller() {
        BillPay owner = BillPay.signIn(Customers.fresh());
        int id = saveElectricityBill(owner);
        assertRefused(BillPay.signIn(Customers.fresh()).deleteSavedBiller(id), 404, "NOT_FOUND");
        owner.savedBillers().then().body("saved_biller_id", contains(id));
    }

    @Test(description = "A biller with an active recurring payment stays until the payment is cancelled")
    public void billerInUseCannotBeDeleted() {
        Customer customer = Customers.fresh();
        BillPay api = BillPay.signIn(customer);
        int biller = saveElectricityBill(api);
        int schedule = api.schedule(Bodies.recurring(customer, biller, "50", 10)).path("schedule_id");
        Customer neighbour = Customers.fresh();
        BillPay next = BillPay.signIn(neighbour);
        next.schedule(Bodies.recurring(neighbour, saveElectricityBill(next), "50", 10)).then().statusCode(201);

        assertRefused(api.deleteSavedBiller(biller), 409, "IN_USE");
        api.cancelSchedule(schedule).then().statusCode(204);
        api.deleteSavedBiller(biller).then().statusCode(204);
    }
}
