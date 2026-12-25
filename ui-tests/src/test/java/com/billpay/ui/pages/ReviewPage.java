package com.billpay.ui.pages;

import com.billpay.ui.data.Money;
import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.interactions.Actions;

import java.math.BigDecimal;

public final class ReviewPage extends SignedInPage {

    private static final By TO = testId("review-to");
    private static final By AMOUNT = testId("review-amount");
    private static final By CONFIRM = testId("review-confirm");
    private static final By BACK = testId("review-back");

    ReviewPage(WebDriver driver) {
        super(driver, "review-page");
    }

    public String to() {
        return text(TO);
    }

    public BigDecimal amount() {
        return Money.fromPage(text(AMOUNT));
    }

    @Step("Go back to the form")
    public TransferPage back() {
        click(BACK);
        return new TransferPage(driver);
    }

    @Step("Confirm the transfer")
    public ReceiptPage confirm() {
        click(CONFIRM);
        return new ReceiptPage(driver);
    }

    @Step("Double click on Confirm")
    public ReceiptPage doubleClickConfirm() {
        new Actions(driver).doubleClick(visible(CONFIRM)).perform();
        return new ReceiptPage(driver);
    }

    @Step("Confirm a transfer that the bank refuses")
    public TransferPage confirmRefused() {
        click(CONFIRM);
        return new TransferPage(driver);
    }
}
