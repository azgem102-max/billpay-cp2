package com.billpay.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.util.List;

public final class BillsPage extends SignedInPage {

    private static final By BILLER = testId("biller-select");
    private static final By NUMBER = testId("biller-account");
    private static final By NICKNAME = testId("biller-nickname");
    private static final By SAVE = testId("biller-save");
    private static final By NUMBER_ERROR = testId("error-bill_account_no");
    private static final By SAVED = testId("saved-biller");
    private static final By DELETE = testId("biller-delete");
    private static final By PAY = testId("biller-pay");
    private static final By PAY_AMOUNT = testId("pay-amount");
    private static final By PAY_FROM = testId("pay-from");
    private static final By PAY_CONFIRM = testId("pay-confirm");
    private static final By PAY_ERROR = testId("pay-error");
    private static final By FORM_ERROR = testId("form-error");

    BillsPage(WebDriver driver) {
        super(driver, "bills-page");
        visible(BILLER);
    }

    @Step("Save the biller {biller}, {number}, as {nickname}")
    public BillsPage save(String biller, String number, String nickname) {
        fill(biller, number, nickname);
        wait.until(d -> billers().stream().anyMatch(row -> row.contains(nickname)));
        waitUntilIdle();
        return this;
    }

    @Step("Try to save the biller {biller}, {number}, as {nickname}")
    public BillsPage saveRefused(String biller, String number, String nickname) {
        fill(biller, number, nickname);
        waitUntilIdle();
        wait.until(d -> hasMessage(NUMBER_ERROR));
        return this;
    }

    /** Message next to the account number. */
    public String numberError() {
        return text(NUMBER_ERROR);
    }

    /** Text of every saved biller on the screen. */
    public List<String> billers() {
        return all(SAVED).stream().map(WebElement::getText).toList();
    }

    @Step("Pay {amount} SAR to {nickname} from {account}")
    public BillsPage pay(String nickname, int account, String amount) {
        submitPayment(nickname, account, amount);
        wait.until(d -> !isShown(PAY_CONFIRM));
        return this;
    }

    @Step("Try to pay {amount} SAR to {nickname} from {account}")
    public BillsPage payRefused(String nickname, int account, String amount) {
        submitPayment(nickname, account, amount);
        waitUntilIdle();
        wait.until(d -> hasMessage(PAY_ERROR));
        return this;
    }

    public String payError() {
        return text(PAY_ERROR);
    }

    @Step("Try to delete {nickname}")
    public BillsPage deleteRefused(String nickname) {
        row(nickname).findElement(DELETE).click();
        waitUntilIdle();
        wait.until(d -> hasMessage(FORM_ERROR));
        return this;
    }

    /** Message for the whole page, for example why a biller cannot be deleted. */
    public String pageError() {
        return text(FORM_ERROR);
    }

    private void fill(String biller, String number, String nickname) {
        chooseNamed(BILLER, biller);
        type(NUMBER, number);
        type(NICKNAME, nickname);
        click(SAVE);
    }

    private void submitPayment(String nickname, int account, String amount) {
        row(nickname).findElement(PAY).click();
        choose(PAY_FROM, String.valueOf(account));
        type(PAY_AMOUNT, amount);
        click(PAY_CONFIRM);
    }

    private WebElement row(String nickname) {
        return wait.until(d -> d.findElements(SAVED).stream()
                .filter(row -> row.getText().contains(nickname)).findFirst().orElse(null));
    }
}
