package com.billpay.ui.pages;

import org.openqa.selenium.By;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;

/** A page object exists only once its screen is on display and no request is running. */
public abstract class BasePage extends Component {

    protected BasePage(WebDriver driver, String root) {
        super(driver);
        By screen = testId(root);
        visible(screen);
        waitUntilIdle();
    }

    /** False when the customer would have to scroll sideways. A phone widens innerWidth with the page, clientWidth stays. */
    public boolean fitsTheWidth() {
        return Boolean.TRUE.equals(((JavascriptExecutor) driver).executeScript(
                "return document.documentElement.scrollWidth <= document.documentElement.clientWidth;"));
    }
}
