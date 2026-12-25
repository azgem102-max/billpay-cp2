package com.billpay.ui.utils;

import com.billpay.ui.config.Config;
import io.qameta.allure.Step;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDate;

/** The two test routes that a browser cannot press: put the data back, and let business days pass. */
public final class BankApi {

    private static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    private BankApi() {
    }

    /** First data of the contract again. Also ends every session. */
    @Step("Put the test data back")
    public static void reset() {
        post("/api/test/reset", "{}");
    }

    @Step("Let the bank work until {date}")
    public static void runTo(LocalDate date) {
        post("/api/test/run-to", "{\"date\": \"" + date + "\"}");
    }

    private static void post(String path, String json) {
        URI address = URI.create(Config.apiUrl() + path);
        HttpRequest request = HttpRequest.newBuilder(address).timeout(Duration.ofSeconds(15))
                .header("X-Test-Key", Config.testKey().reveal())
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json)).build();
        HttpResponse<String> answer;
        try {
            answer = HTTP.send(request, HttpResponse.BodyHandlers.ofString());
        } catch (IOException e) {
            throw new IllegalStateException("BillPay does not answer at " + address + ". Is it running?", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while calling " + address, e);
        }
        if (answer.statusCode() != 200) {
            throw new IllegalStateException(address + " answered " + answer.statusCode() + ": " + answer.body()
                    + " (404 means that the app started without BILLPAY_TEST_KEY)");
        }
    }
}
