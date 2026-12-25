package com.billpay.ui.pages;

import com.billpay.ui.config.Config;
import com.billpay.ui.config.Secret;
import com.billpay.ui.data.Customer;
import com.billpay.ui.utils.DriverFactory;
import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;

public final class LoginPage extends BasePage {

    private static final By USERNAME = testId("login-username");
    private static final By PASSWORD = testId("login-password");
    private static final By SUBMIT = testId("login-submit");
    private static final By ERROR = testId("login-error");
    private static final By BALANCE = testId("total-balance");

    LoginPage(WebDriver driver) {
        super(driver, "login-page");
    }

    @Step("Open BillPay")
    public static LoginPage open() {
        WebDriver driver = DriverFactory.get();
        driver.get(Config.pageUrl() + "/");
        return new LoginPage(driver);
    }

    @Step("Sign in as {customer}")
    public HomePage signIn(Customer customer) {
        submit(customer, Config.password());
        return new HomePage(driver);
    }

    @Step("Try to sign in as {customer}")
    public LoginPage signInRefused(Customer customer, Secret password) {
        submit(customer, password);
        waitUntilIdle();
        wait.until(d -> hasMessage(ERROR));
        return this;
    }

    public String error() {
        return text(ERROR);
    }

    /** Waits until the page has reacted to Back. Reading the screen earlier would prove nothing. */
    @Step("Press Back in the browser")
    public LoginPage pressBack() {
        JavascriptExecutor js = (JavascriptExecutor) driver;
        js.executeScript("window.backSeen = false;"
                + "addEventListener('popstate', () => setTimeout(() => { window.backSeen = true; }), {once: true});");
        driver.navigate().back();
        wait.until(d -> !Boolean.FALSE.equals(js.executeScript("return window.backSeen;")));
        return new LoginPage(driver);
    }

    public boolean showsABalance() {
        return isShown(BALANCE);
    }

    private void submit(Customer customer, Secret password) {
        type(USERNAME, customer.username());
        type(PASSWORD, password.reveal());
        click(SUBMIT);
    }
}
