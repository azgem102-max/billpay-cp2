package com.billpay.api.client;

import com.billpay.api.config.Config;
import com.billpay.api.data.Customer;
import io.restassured.http.ContentType;
import io.restassured.http.Method;
import io.restassured.response.Response;

import java.util.Map;

/** The BillPay API as one customer sees it. */
public final class BillPay {

    private final Http http;

    private BillPay(Map<String, String> headers) {
        http = new Http(headers);
    }

    public static BillPay signedOut() {
        return new BillPay(Map.of());
    }

    public static BillPay withToken(String token) {
        return new BillPay(Map.of("Authorization", "Bearer " + token));
    }

    public static BillPay signIn(Customer customer) {
        Response answer = signedOut().login(Map.of("username", customer.username(), "password", Config.password()));
        answer.then().statusCode(200);
        return withToken(answer.path("token"));
    }

    public Response health() {
        return http.send(Method.GET, "/api/health", null, "health");
    }

    public Response login(Map<String, ?> body) {
        return http.sendUnrecorded(Method.POST, "/api/login", body, "login");
    }

    public Response logout() {
        return http.send(Method.POST, "/api/logout", null, null);
    }

    public Response accounts() {
        return http.send(Method.GET, "/api/accounts", null, "accounts");
    }

    public Response balance(int account) {
        return http.send(Method.GET, "/api/accounts/" + account + "/balance", null, "balance");
    }

    public Response transactions(int account) {
        return http.send(Method.GET, "/api/accounts/" + account + "/transactions", null, "transactions");
    }

    public Response transactions(int account, String limit) {
        return http.send(Method.GET, "/api/accounts/" + account + "/transactions?limit=" + limit, null, "transactions");
    }

    public Response transfer(Map<String, ?> body) {
        return http.send(Method.POST, "/api/transfers", body, "transfer-receipt");
    }

    public Response transfer(Map<String, ?> body, String idempotencyKey) {
        return http.send(Method.POST, "/api/transfers", ContentType.JSON, body,
                Map.of("Idempotency-Key", idempotencyKey), "transfer-receipt");
    }

    /** Sends the text as it is, for bodies that are not JSON or do not say they are. */
    public Response transferText(String body, ContentType type) {
        return http.send(Method.POST, "/api/transfers", type, body, Map.of(), "transfer-receipt");
    }

    public Response findTransfer(String reference) {
        return http.send(Method.GET, "/api/transfers/" + reference, null, "transfer");
    }

    public Response billers() {
        return http.send(Method.GET, "/api/billers", null, "billers");
    }

    public Response savedBillers() {
        return http.send(Method.GET, "/api/saved-billers", null, "saved-billers");
    }

    public Response saveBiller(Map<String, ?> body) {
        return http.send(Method.POST, "/api/saved-billers", body, "saved-biller");
    }

    public Response deleteSavedBiller(int id) {
        return http.send(Method.DELETE, "/api/saved-billers/" + id, null, null);
    }

    public Response payBill(Map<String, ?> body) {
        return http.send(Method.POST, "/api/bill-payments", body, "bill-payment");
    }

    public Response recurringPayments() {
        return http.send(Method.GET, "/api/recurring-payments", null, "recurring-payments");
    }

    public Response schedule(Map<String, ?> body) {
        return http.send(Method.POST, "/api/recurring-payments", body, "recurring-payment");
    }

    public Response changeSchedule(int id, Map<String, ?> body) {
        return http.send(Method.PATCH, "/api/recurring-payments/" + id, body, "recurring-payment");
    }

    public Response cancelSchedule(int id) {
        return http.send(Method.DELETE, "/api/recurring-payments/" + id, null, null);
    }

    /** For requests the API must refuse whatever the route: the answer has to be a valid error. */
    public Response refused(Method method, String path) {
        return http.send(method, path, null, "error");
    }
}
