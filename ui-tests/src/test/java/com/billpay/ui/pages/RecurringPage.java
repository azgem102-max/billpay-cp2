package com.billpay.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.time.LocalDate;
import java.util.Locale;


public final class RecurringPage extends SignedInPage {

    private static final By BILLER = testId("recurring-biller");
    private static final By FROM = testId("recurring-from");
    private static final By AMOUNT = testId("recurring-amount");
    private static final By DAY = testId("recurring-day");
    private static final By SAVE = testId("recurring-save");
    private static final By DAY_ERROR = testId("error-pay_day");
    private static final By ROW = testId("recurring-row");
    private static final By NEXT = testId("recurring-next");
    private static final By STATUS = testId("recurring-status");
    private static final By CANCEL = testId("recurring-cancel");
    private static final By CANCEL_CONFIRM = testId("cancel-confirm");

    RecurringPage(WebDriver driver) {
        super(driver, "recurring-page");
        visible(BILLER);
    }

    @Step("Pay {nickname} {amount} SAR on day {day} of every month")
    public RecurringPage create(String nickname, int account, String amount, int day) {
        fill(nickname, account, amount, day);
        visible(ROW);
        waitUntilIdle();
        return this;
    }

    @Step("Try payment day {day}")
    public RecurringPage createRefused(String nickname, int account, String amount, int day) {
        fill(nickname, account, amount, day);
        waitUntilIdle();
        wait.until(d -> hasMessage(DAY_ERROR));
        return this;
    }

    public String dayError() {
        return text(DAY_ERROR);
    }

    public int count() {
        return (int) all(ROW).stream().filter(WebElement::isDisplayed).count();
    }

    /** Next date of the only recurring payment. */
    public LocalDate nextDate() {
        return DateOnPage.read(text(NEXT));
    }

    public String status() {
        return text(STATUS).toLowerCase(Locale.ROOT);
    }

    @Step("Cancel the recurring payment")
    public RecurringPage cancel() {
        click(CANCEL);
        click(CANCEL_CONFIRM);
        wait.until(d -> !isShown(CANCEL_CONFIRM));
        waitUntilIdle();
        return this;
    }

    private void fill(String nickname, int account, String amount, int day) {
        chooseNamed(BILLER, nickname);
        choose(FROM, String.valueOf(account));
        type(AMOUNT, amount);
        type(DAY, String.valueOf(day));
        click(SAVE);
    }
}
