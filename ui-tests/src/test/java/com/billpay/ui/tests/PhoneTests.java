package com.billpay.ui.tests;

import com.billpay.ui.data.Customers;
import com.billpay.ui.pages.BillsPage;
import com.billpay.ui.pages.HomePage;
import com.billpay.ui.pages.LoginPage;
import com.billpay.ui.pages.ReceiptPage;
import com.billpay.ui.pages.RecurringPage;
import com.billpay.ui.pages.ReviewPage;
import com.billpay.ui.pages.TransferPage;
import com.billpay.ui.utils.DriverFactory.Device;
import com.billpay.ui.utils.Evidence;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import org.testng.annotations.Test;

import static com.billpay.ui.data.Money.sar;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertTrue;

@Epic("BillPay 2.0 web page")
@Feature("Phone, 390 points wide")
public class PhoneTests extends BaseTest {

    @Override
    protected Device device() {
        return Device.PHONE;
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "The main journey works on a phone and no screen scrolls sideways")
    public void transferWorksOnAPhone() {
        LoginPage login = LoginPage.open();
        assertTrue(login.fitsTheWidth(), "Sign in fits the width");
        HomePage home = login.signIn(Customers.HAPPY);
        Evidence.shot("Phone home");
        assertTrue(home.fitsTheWidth(), "Home fits the width");

        TransferPage form = home.shell().transfer().fill(1001, Customers.EXACT_300.iban(), "75.00", "Lunch");
        Evidence.shot("Phone transfer");
        assertTrue(form.fitsTheWidth(), "Transfer fits the width");

        ReviewPage review = form.toReview();
        assertTrue(review.fitsTheWidth(), "Review fits the width");
        ReceiptPage receipt = review.confirm();
        Evidence.shot("Phone receipt");
        assertTrue(receipt.fitsTheWidth(), "Receipt fits the width");
        assertEquals(receipt.balanceAfter(), sar("9925.00"), "Balance on the receipt");

        BillsPage bills = receipt.shell().bills();
        assertTrue(bills.fitsTheWidth(), "Bills fits the width");
        RecurringPage recurring = bills.shell().recurring();
        assertTrue(recurring.fitsTheWidth(), "Recurring fits the width");
        assertEquals(recurring.shell().home().accounts().get(1001), sar("9925.00"), "New balance on Home");
    }
}
