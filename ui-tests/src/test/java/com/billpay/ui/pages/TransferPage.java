package com.billpay.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class TransferPage extends SignedInPage {

    private static final By FROM = testId("transfer-from");
    private static final By IBAN = testId("transfer-iban");
    private static final By AMOUNT = testId("transfer-amount");
    private static final By NOTE = testId("transfer-note");
    private static final By CONTINUE = testId("transfer-continue");

    private static final By REVIEW = testId("review-page");
    private static final List<String> PLACES = List.of("error-to_iban", "error-amount", "error-from_account",
            "error-note", "form-error");

    TransferPage(WebDriver driver) {
        super(driver, "transfer-page");
    }

    @Step("Fill the transfer: {amount} SAR from {account} to {iban}")
    public TransferPage fill(int account, String iban, String amount, String note) {
        choose(FROM, String.valueOf(account));
        type(IBAN, iban);
        type(AMOUNT, amount);
        type(NOTE, note);
        return this;
    }

    @Step("Continue to the review")
    public ReviewPage toReview() {
        click(CONTINUE);
        return new ReviewPage(driver);
    }

    /** The page may stop a mistake itself or the bank may refuse it after Confirm: both end here with a message. */
    @Step("Send a transfer that must be refused")
    public TransferPage sendRefused() {
        click(CONTINUE);
        wait.until(d -> isShown(REVIEW) || hasAnyMessage());
        if (isShown(REVIEW)) {
            new ReviewPage(driver).confirmRefused();
        }
        wait.until(d -> hasAnyMessage());
        return this;
    }

    /** Every message on the page with its place, so a test also sees a message that is one too many. */
    public Map<String, String> messages() {
        return PLACES.stream().filter(place -> hasMessage(testId(place)))
                .collect(Collectors.toMap(Function.identity(), place -> text(testId(place))));
    }

    private boolean hasAnyMessage() {
        return PLACES.stream().anyMatch(place -> hasMessage(testId(place)));
    }

    public String iban() {
        return value(IBAN);
    }

    public String amount() {
        return value(AMOUNT);
    }

    public String note() {
        return value(NOTE);
    }
}
