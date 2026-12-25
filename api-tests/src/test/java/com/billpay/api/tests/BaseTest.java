package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
import com.billpay.api.config.Config;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import io.restassured.response.Response;
import org.testng.ITest;
import org.testng.annotations.AfterClass;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.BeforeSuite;
import org.testng.annotations.Test;

import java.lang.reflect.Method;
import java.math.BigDecimal;
import java.util.List;

import static org.hamcrest.Matchers.equalTo;
import static org.testng.Assert.assertEquals;

/** Start data before each class, readable names in the JUnit report, and the few checks every class needs. */
public abstract class BaseTest implements ITest {

    private String testName;

    @BeforeSuite
    public void theAppAnswers() {
        Config.password();
        Config.testKey();
        try {
            BillPay.signedOut().health().then().statusCode(200);
        } catch (Exception e) {
            throw new IllegalStateException("BillPay does not answer at " + Config.url()
                    + ". Start it with python app/server.py or set BILLPAY_URL.", e);
        }
    }

    @BeforeClass
    public void startFromTheSeedData() {
        TestDesk.reset();
    }

    @AfterClass(alwaysRun = true)
    public void leaveNothingBehind() {
        TestDesk.reset();
    }

    @BeforeMethod
    public void nameTheTest(Method method) {
        testName = method.getAnnotation(Test.class).description();
    }

    @Override
    public String getTestName() {
        return testName;
    }

    /** An amount from an answer, always written with two decimals, so 300 and 300.00 are equal and 299.99 is not. */
    static String money(Response response, String path) {
        return twoDecimals(response.path(path));
    }

    static List<String> moneyList(Response response, String path) {
        return response.jsonPath().getList(path).stream().map(BaseTest::twoDecimals).toList();
    }

    static String balanceOf(Customer customer) {
        return money(BillPay.signIn(customer).balance(customer.account()), "balance");
    }

    static void assertRefused(Response response, int status, String code) {
        response.then().statusCode(status).body("error.code", equalTo(code));
    }

    static void assertRefused(Response response, int status, String code, String field) {
        assertRefused(response, status, code);
        assertEquals(response.path("error.field"), field, "error.field");
    }

    /** Saves an electricity bill for a customer who has none and returns its id. */
    static int saveElectricityBill(BillPay api) {
        Response saved = api.saveBiller(Bodies.biller(1, "E-654321"));
        saved.then().statusCode(201);
        return saved.path("saved_biller_id");
    }

    private static String twoDecimals(Object amount) {
        return new BigDecimal(amount.toString()).setScale(2).toPlainString();
    }
}
