package com.billpay.ui.tests;

import com.billpay.ui.data.Cases;
import com.billpay.ui.data.Customers;
import com.billpay.ui.pages.HomePage;
import com.billpay.ui.pages.RecurringPage;
import com.billpay.ui.utils.BankApi;
import com.billpay.ui.utils.Evidence;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import org.testng.annotations.Test;

import java.time.LocalDate;
import java.util.List;

import static com.billpay.ui.data.Money.sar;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertFalse;

@Epic("BillPay 2.0 web page")
@Feature("Recurring payments")
public class RecurringTests extends BaseTest {

    @Severity(SeverityLevel.CRITICAL)
    @Test(dataProvider = "nextDates", dataProviderClass = Cases.class,
            description = "A new recurring payment shows its next date, moved when the day is not a business day")
    public void nextDateFollowsTheCalendar(Cases.NextDate row) {
        RecurringPage recurring = signIn(Customers.DAY_31).shell().recurring()
                .create("Office electricity", 5001, "200.00", row.payDay());
        Evidence.shot("Next date for day " + row.payDay());

        assertEquals(recurring.nextDate(), row.expected(), "Next date");
        assertEquals(recurring.status(), "active", "Status");
    }

    @Severity(SeverityLevel.BLOCKER)
    @Test(description = "On its day the payment leaves the account and the next month is planned")
    public void paymentLeavesTheAccountOnItsDay() {
        RecurringPage recurring = signIn(Customers.DAY_31).shell().recurring()
                .create("Office electricity", 5001, "200.00", 15);
        BankApi.runTo(LocalDate.of(2026, 11, 15));

        HomePage home = recurring.shell().home();
        Evidence.shot("Home on the payment day");
        assertEquals(home.totalBalance(), sar("800.00"), "Balance after the payment");
        assertEquals(home.transactions(), List.of(sar("-200.00")), "Row of the payment");
        assertEquals(home.shell().recurring().nextDate(), LocalDate.of(2026, 12, 15), "Next month");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "A cancelled recurring payment takes no money")
    public void cancelledPaymentTakesNoMoney() {
        RecurringPage recurring = signIn(Customers.DAY_31).shell().recurring()
                .create("Office electricity", 5001, "200.00", 15).cancel();
        Evidence.shot("Recurring payment cancelled");
        assertEquals(recurring.status(), "cancelled", "Status");

        BankApi.runTo(LocalDate.of(2026, 11, 16));
        assertEquals(recurring.shell().home().totalBalance(), sar("1000.00"), "No money left the account");
    }

    @Severity(SeverityLevel.NORMAL)
    @Test(description = "Payment day 32 is refused next to its field")
    public void impossiblePaymentDayIsRefused() {
        RecurringPage recurring = signIn(Customers.DAY_31).shell().recurring()
                .createRefused("Office electricity", 5001, "200.00", 32);
        Evidence.shot("Payment day 32");

        assertFalse(recurring.dayError().isBlank(), "The message must say something");
        assertEquals(recurring.count(), 0, "Nothing was created");
    }
}
