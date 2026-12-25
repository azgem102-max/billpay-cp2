package com.billpay.ui.pages;

import com.billpay.ui.config.Config;
import org.openqa.selenium.By;
import org.openqa.selenium.StaleElementReferenceException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.Select;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.util.List;

/** Explicit waits and safe actions, shared by the pages and the navigation bar. Only data-testid locators. */
abstract class Component {

    /** The contract: while a request runs, its button has aria-busy="true". */
    private static final By BUSY = By.cssSelector("[data-testid][aria-busy='true']");

    protected final WebDriver driver;
    protected final WebDriverWait wait;

    protected Component(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, Config.timeout());
        this.wait.ignoring(StaleElementReferenceException.class);
    }

    protected static By testId(String id) {
        return By.cssSelector("[data-testid='" + id + "']");
    }

    /** One item of a list, for example the saved biller with data-id 4. */
    protected static By testId(String id, String attribute, Object value) {
        return By.cssSelector("[data-testid='" + id + "'][" + attribute + "='" + value + "']");
    }

    protected WebElement visible(By locator) {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(locator));
    }

    protected void waitUntilIdle() {
        wait.until(ExpectedConditions.invisibilityOfElementLocated(BUSY));
    }

    protected void click(By locator) {
        wait.until(ExpectedConditions.elementToBeClickable(locator)).click();
    }

    protected void type(By locator, String text) {
        WebElement field = visible(locator);
        field.clear();
        if (!text.isEmpty()) {
            field.sendKeys(text);
        }
    }

    protected void choose(By locator, String value) {
        new Select(visible(locator)).selectByValue(value);
    }

    /** For lists whose option value the contract does not fix: picks the option that names the item. */
    protected void chooseNamed(By locator, String name) {
        WebElement option = wait.until(d -> new Select(d.findElement(locator)).getOptions().stream()
                .filter(o -> o.getText().contains(name)).findFirst().orElse(null));
        new Select(visible(locator)).selectByVisibleText(option.getText());
    }

    protected String text(By locator) {
        return wait.until(d -> {
            String text = d.findElement(locator).getText().trim();
            return text.isEmpty() ? null : text;
        });
    }

    /** An error place is always on the page and empty until there is something to say. */
    protected boolean hasMessage(By locator) {
        return all(locator).stream().anyMatch(place -> place.isDisplayed() && !place.getText().isBlank());
    }

    protected String value(By locator) {
        String value = visible(locator).getDomProperty("value");
        return value == null ? "" : value;
    }

    protected List<WebElement> all(By locator) {
        return driver.findElements(locator);
    }

    protected boolean isShown(By locator) {
        return all(locator).stream().anyMatch(WebElement::isDisplayed);
    }
}
