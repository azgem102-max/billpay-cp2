package com.billpay.ui.pages;

import org.openqa.selenium.WebDriver;

/** Every screen after sign in has the same navigation bar. */
public abstract class SignedInPage extends BasePage {

    private final Shell shell;

    protected SignedInPage(WebDriver driver, String root) {
        super(driver, root);
        this.shell = new Shell(driver);
    }

    public Shell shell() {
        return shell;
    }
}
