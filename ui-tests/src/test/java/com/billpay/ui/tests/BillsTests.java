package com.billpay.ui.tests;

import com.billpay.ui.data.Customers;
import com.billpay.ui.pages.BillsPage;
import com.billpay.ui.pages.HomePage;
import com.billpay.ui.utils.Evidence;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import org.testng.annotations.Test;

import java.util.List;

import static com.billpay.ui.data.Money.sar;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertFalse;
import static org.testng.Assert.assertTrue;

@Epic("BillPay 2.0 web page")
@Feature("Bills")
public class BillsTests extends BaseTest {

    @Severity(SeverityLevel.BLOCKER)
    @Test(description = "A customer adds a biller and pays it")
    public void addABillerAndPayIt() {
        BillsPage bills = signIn(Customers.BILLS).shell().bills().save("Water Co.", "W-456789", "Garden water");
        Evidence.shot("Biller saved");
        assertEquals(bills.billers().size(), 2, "The new biller next to Home internet");

        bills.pay("Garden water", 4001, "120.40");
        Evidence.shot("Bill paid");
        HomePage home = bills.shell().home();
        Evidence.shot("Home after the bill");
        assertEquals(home.totalBalance(), sar("879.60"), "New balance");
        assertEquals(home.transactions(), List.of(sar("-120.40")), "Row of the bill");
    }

    @Severity(SeverityLevel.NORMAL)
    @Test(description = "The same bill cannot be saved twice")
    public void duplicateBillerIsRefused() {
        BillsPage bills = signIn(Customers.BILLS).shell().bills()
                .saveRefused("Internet Co.", "I-400004", "Internet again");
        Evidence.shot("Duplicate biller");

        assertFalse(bills.numberError().isBlank(), "The message must say something");
        assertEquals(bills.billers().size(), 1, "Still one saved biller");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "A bill larger than the balance is refused and moves no money")
    public void billLargerThanTheBalanceIsRefused() {
        BillsPage bills = signIn(Customers.BILLS).shell().bills().payRefused("Home internet", 4001, "1000.01");
        Evidence.shot("Not enough money for the bill");
        assertFalse(bills.payError().isBlank(), "The message must say something");

        HomePage home = bills.shell().home();
        assertEquals(home.totalBalance(), sar("1000.00"), "No money moved");
        assertEquals(home.transactions(), List.of(), "No row was added");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "A biller with an active recurring payment cannot be deleted")
    public void billerInUseCannotBeDeleted() {
        BillsPage bills = signIn(Customers.BILLS).shell().recurring()
                .create("Home internet", 4001, "99.00", 15).shell().bills().deleteRefused("Home internet");
        Evidence.shot("Biller in use");

        assertFalse(bills.pageError().isBlank(), "The message must say something");
        assertTrue(bills.shell().home().shell().bills().billers().getFirst().contains("Home internet"),
                "The biller is still there after coming back");
    }
}
