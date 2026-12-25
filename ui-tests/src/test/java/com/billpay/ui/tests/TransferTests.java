package com.billpay.ui.tests;

import com.billpay.ui.data.Cases;
import com.billpay.ui.data.Customers;
import com.billpay.ui.pages.HomePage;
import com.billpay.ui.pages.ReceiptPage;
import com.billpay.ui.pages.ReviewPage;
import com.billpay.ui.pages.TransferPage;
import com.billpay.ui.utils.Evidence;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import org.testng.annotations.Test;

import java.math.BigDecimal;
import java.util.List;
import java.util.Set;

import static com.billpay.ui.data.Money.sar;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertTrue;

@Epic("BillPay 2.0 web page")
@Feature("Transfers")
public class TransferTests extends BaseTest {

    @Severity(SeverityLevel.BLOCKER)
    @Test(description = "A transfer ends with a receipt, the new balance and a new row")
    public void transferShowsReceiptBalanceAndRow() {
        TransferPage form = signIn(Customers.HAPPY).shell().transfer()
                .fill(1001, Customers.EXACT_300.iban(), "250.75", "Rent share");
        Evidence.shot("Transfer form");
        ReviewPage review = form.toReview();
        Evidence.shot("Review");
        assertEquals(review.amount(), sar("250.75"), "Amount on the review");

        ReceiptPage receipt = review.confirm();
        Evidence.shot("Receipt");
        assertTrue(receipt.reference().matches("TR\\d{10}"), "Reference is " + receipt.reference());
        assertEquals(receipt.amount(), sar("250.75"), "Amount on the receipt");
        assertEquals(receipt.balanceAfter(), sar("9749.25"), "Balance on the receipt");

        HomePage home = receipt.done();
        Evidence.shot("Home after the transfer");
        assertEquals(home.accounts().get(1001), sar("9749.25"), "New balance on Home");
        assertEquals(home.transactions(), List.of(sar("-250.75")), "New row on Home");
    }

    @Severity(SeverityLevel.NORMAL)
    @Test(description = "The review shows what was typed, and Back keeps it in the form")
    public void backKeepsWhatWasTyped() {
        String iban = Customers.EXACT_300.iban();
        ReviewPage review = signIn(Customers.HAPPY).shell().transfer()
                .fill(1001, iban, "1234.50", "Books").toReview();
        assertEquals(review.amount(), sar("1234.50"), "Amount on the review");
        assertTrue(review.to().replace(" ", "").contains(iban.substring(iban.length() - 4)),
                "The review must name the beneficiary, it shows: " + review.to());

        TransferPage form = review.back();
        Evidence.shot("Back in the form");
        assertEquals(form.iban().replace(" ", ""), iban, "IBAN kept");
        assertEquals(new BigDecimal(form.amount().replace(",", "")).setScale(2), sar("1234.50"), "Amount kept");
        assertEquals(form.note(), "Books", "Note kept");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(dataProvider = "transferMistakes", dataProviderClass = Cases.class,
            description = "A refused transfer says why, at the right place, and moves no money")
    public void mistakeIsShownAtTheRightPlace(Cases.Mistake mistake) {
        HomePage home = signIn(mistake.customer());
        BigDecimal before = home.totalBalance();
        TransferPage form = home.shell().transfer()
                .fill(mistake.customer().mainAccount(), mistake.iban(), mistake.amount(), "").sendRefused();
        Evidence.shot("Message for " + mistake);
        assertEquals(form.messages().keySet(), Set.of(mistake.place()), "Places with a message");
        assertEquals(form.messages().get(mistake.place()), mistake.message(), "What the customer reads");

        home = form.shell().home();
        assertEquals(home.totalBalance(), before, "No money moved");
        assertEquals(home.transactions(), List.of(), "No row was added");
    }

    @Severity(SeverityLevel.BLOCKER)
    @Test(description = "A double click on Confirm pays once")
    public void doubleClickOnConfirmPaysOnce() {
        ReceiptPage receipt = signIn(Customers.HAPPY).shell().transfer()
                .fill(1001, Customers.EXACT_300.iban(), "400.00", "").toReview().doubleClickConfirm();
        assertEquals(receipt.balanceAfter(), sar("9600.00"), "Balance on the receipt");

        HomePage home = receipt.done();
        Evidence.shot("Home after a double click");
        assertEquals(home.transactions(), List.of(sar("-400.00")), "One payment, one row");
        assertEquals(home.accounts().get(1001), sar("9600.00"), "Paid once");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "The beneficiary signs in and sees the money")
    public void beneficiarySeesTheMoney() {
        ReceiptPage receipt = signIn(Customers.HAPPY).shell().transfer()
                .fill(1001, Customers.EXACT_300.iban(), "150.00", "Gift").toReview().confirm();
        HomePage beneficiary = receipt.shell().signOut().signIn(Customers.EXACT_300);
        Evidence.shot("Home of the beneficiary");

        assertEquals(beneficiary.totalBalance(), sar("450.00"), "300.00 and the 150.00 that arrived");
        assertEquals(beneficiary.transactions(), List.of(sar("150.00")), "The row of the money that arrived");
    }
}
