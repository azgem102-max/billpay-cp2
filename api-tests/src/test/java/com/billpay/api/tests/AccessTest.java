package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.client.TestDesk;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.http.Method;
import org.testng.annotations.Test;

import java.util.List;
import java.util.Map;

/** Who may knock at which door. The quality gate needs every test of this class. */
@Feature("Access")
public class AccessTest extends BaseTest {

    private static final Map<Method, List<String>> PRIVATE_ROUTES = Map.of(
            Method.GET, List.of("/api/accounts", "/api/accounts/1001/balance", "/api/accounts/1001/transactions",
                    "/api/transfers/TR0000000001", "/api/billers", "/api/saved-billers", "/api/recurring-payments"),
            Method.POST, List.of("/api/logout", "/api/transfers", "/api/saved-billers", "/api/bill-payments",
                    "/api/recurring-payments"),
            Method.PATCH, List.of("/api/recurring-payments/1"),
            Method.DELETE, List.of("/api/saved-billers/1", "/api/recurring-payments/1"));

    private static final Map<Method, List<String>> TEST_ROUTES = Map.of(
            Method.POST, List.of("/api/test/reset", "/api/test/run-to"),
            Method.GET, List.of("/api/test/ledger"));

    @Test(description = "Every private route refuses a caller without a token or with a made-up one")
    public void privateRoutesNeedAToken() {
        for (BillPay caller : List.of(BillPay.signedOut(), BillPay.withToken("made-up-token"))) {
            PRIVATE_ROUTES.forEach((method, paths) -> paths.forEach(path ->
                    assertRefused(caller.refused(method, path), 401, "UNAUTHORIZED")));
        }
    }

    @Test(description = "All three test routes stay closed without the test key or with a wrong one, even for a customer")
    public void testRoutesNeedTheKey() {
        Customer customer = Customers.fresh();
        BillPay signedIn = BillPay.signIn(customer);
        TEST_ROUTES.forEach((method, paths) -> paths.forEach(path -> {
            assertRefused(BillPay.signedOut().refused(method, path), 401, "UNAUTHORIZED");
            assertRefused(signedIn.refused(method, path), 401, "UNAUTHORIZED");
            assertRefused(TestDesk.refusedWithKey("wrong-key", method, path), 401, "UNAUTHORIZED");
        }));
        // A reset would have ended this session, so the refused calls really did nothing.
        signedIn.balance(customer.account()).then().statusCode(200);
    }
}
