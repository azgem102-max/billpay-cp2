package com.billpay.ui.pages;

import com.billpay.ui.data.Money;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public final class HomePage extends SignedInPage {

    private static final By TOTAL = testId("total-balance");
    private static final By CARD = testId("account-card");
    private static final By BALANCE = testId("account-balance");
    private static final By ROW_AMOUNT = testId("tx-amount");
    private static final By NO_ROWS = testId("tx-empty");

    HomePage(WebDriver driver) {
        super(driver, "home-page");
        visible(CARD);
        wait.until(d -> isShown(ROW_AMOUNT) || isShown(NO_ROWS));
    }

    public BigDecimal totalBalance() {
        return Money.fromPage(text(TOTAL));
    }

    /** Account id and balance of every card on the screen. */
    public Map<Integer, BigDecimal> accounts() {
        Map<Integer, BigDecimal> accounts = new TreeMap<>();
        for (WebElement card : all(CARD)) {
            accounts.put(Integer.valueOf(card.getDomAttribute("data-account")),
                    Money.fromPage(card.findElement(BALANCE).getText()));
        }
        return accounts;
    }

    /** Amounts of the transactions, newest first, negative when money left. */
    public List<BigDecimal> transactions() {
        return all(ROW_AMOUNT).stream().map(row -> Money.fromPage(row.getText())).toList();
    }
}
