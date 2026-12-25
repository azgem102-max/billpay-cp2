package com.billpay.ui.pages;

import com.billpay.ui.data.Money;
import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

import java.math.BigDecimal;

public final class ReceiptPage extends SignedInPage {

    private static final By REFERENCE = testId("receipt-reference");
    private static final By AMOUNT = testId("receipt-amount");
    private static final By BALANCE = testId("receipt-balance");
    private static final By DONE = testId("receipt-done");

    ReceiptPage(WebDriver driver) {
        super(driver, "receipt-page");
    }

    public String reference() {
        return text(REFERENCE);
    }

    public BigDecimal amount() {
        return Money.fromPage(text(AMOUNT));
    }

    public BigDecimal balanceAfter() {
        return Money.fromPage(text(BALANCE));
    }

    @Step("Close the receipt")
    public HomePage done() {
        click(DONE);
        return new HomePage(driver);
    }
}
