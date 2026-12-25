package com.billpay.api.tests;

import com.billpay.api.client.BillPay;
import com.billpay.api.data.Bodies;
import com.billpay.api.data.Customer;
import com.billpay.api.data.Customers;
import io.qameta.allure.Feature;
import io.restassured.response.Response;
import org.testng.annotations.Test;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import static org.testng.Assert.assertEquals;

/** Ten requests at the same moment. A check that reads the balance too early would let too many through. */
@Feature("Parallel transfers")
public class ParallelTransfersTest extends BaseTest {

    private static final int AT_ONCE = 10;

    @Test(description = "Ten transfers of 100 at once from an account with 300: three pass, it never goes below zero")
    public void accountIsNeverOverdrawn() throws Exception {
        Customer sender = Customers.number(Customers.HAS_300);
        Customer receiver = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        List<Response> answers = allAtOnce(() -> api.transfer(Bodies.transfer(sender, receiver, "100")));

        assertEquals(count(answers, 201), 3, "accepted");
        answers.stream().filter(answer -> answer.statusCode() != 201)
                .forEach(answer -> assertRefused(answer, 422, "INSUFFICIENT_FUNDS"));
        assertEquals(balanceOf(sender), "0.00", "sender");
        assertEquals(balanceOf(receiver), "100300.00", "receiver");
    }

    @Test(description = "Ten transfers of 10000 at once stop at the daily limit of 50000")
    public void dailyLimitHolds() throws Exception {
        Customer sender = Customers.fresh();
        Customer receiver = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        List<Response> answers = allAtOnce(() -> api.transfer(Bodies.transfer(sender, receiver, "10000")));

        assertEquals(count(answers, 201), 5, "accepted");
        assertEquals(balanceOf(sender), "50000.00", "sender");
        assertEquals(balanceOf(receiver), "150000.00", "receiver");
    }

    @Test(description = "The same key ten times at once moves the money once")
    public void sameKeyMovesMoneyOnce() throws Exception {
        Customer sender = Customers.fresh();
        BillPay api = BillPay.signIn(sender);
        Map<String, Object> body = Bodies.transfer(sender, Customers.fresh(), "500");
        String key = UUID.randomUUID().toString();
        List<Response> answers = allAtOnce(() -> api.transfer(body, key));

        assertEquals(count(answers, 201), 1, "new transfers");
        assertEquals(count(answers, 200), AT_ONCE - 1, "repeated answers");
        assertEquals(answers.stream().map(answer -> answer.path("reference")).distinct().count(), 1, "references");
        assertEquals(balanceOf(sender), "99500.00");
    }

    /** Ten threads wait at the same gate, so the requests leave together. */
    private static List<Response> allAtOnce(Callable<Response> request) throws Exception {
        CountDownLatch gate = new CountDownLatch(AT_ONCE);
        List<Callable<Response>> requests = Collections.nCopies(AT_ONCE, () -> {
            gate.countDown();
            gate.await();
            return request.call();
        });
        try (ExecutorService pool = Executors.newFixedThreadPool(AT_ONCE)) {
            List<Response> answers = new ArrayList<>();
            for (Future<Response> answer : pool.invokeAll(requests)) {
                answers.add(answer.get());
            }
            return answers;
        }
    }

    private static long count(List<Response> answers, int status) {
        return answers.stream().filter(answer -> answer.statusCode() == status).count();
    }
}
