package com.billpay.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/** The navigation bar, the customer's name and the short messages. */
public final class Shell extends Component {

    private static final By USER = testId("user-name");
    private static final By HOME = testId("nav-home");
    private static final By TRANSFER = testId("nav-transfer");
    private static final By BILLS = testId("nav-bills");
    private static final By RECURRING = testId("nav-recurring");
    private static final By SIGN_OUT = testId("logout");
    private static final By TOAST = testId("toast");

    Shell(WebDriver driver) {
        super(driver);
    }

    public String userName() {
        return text(USER);
    }

    public String toast() {
        return text(TOAST);
    }

    @Step("Open Home")
    public HomePage home() {
        click(HOME);
        return new HomePage(driver);
    }

    @Step("Open Transfer")
    public TransferPage transfer() {
        click(TRANSFER);
        return new TransferPage(driver);
    }

    @Step("Open Bills")
    public BillsPage bills() {
        click(BILLS);
        return new BillsPage(driver);
    }

    @Step("Open Recurring")
    public RecurringPage recurring() {
        click(RECURRING);
        return new RecurringPage(driver);
    }

    @Step("Open Bills after the session ended")
    public LoginPage billsWithDeadSession() {
        click(BILLS);
        return new LoginPage(driver);
    }

    @Step("Sign out")
    public LoginPage signOut() {
        click(SIGN_OUT);
        return new LoginPage(driver);
    }
}
