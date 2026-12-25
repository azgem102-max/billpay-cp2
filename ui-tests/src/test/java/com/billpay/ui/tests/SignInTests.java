package com.billpay.ui.tests;

import com.billpay.ui.config.Config;
import com.billpay.ui.config.Secret;
import com.billpay.ui.data.Customers;
import com.billpay.ui.pages.HomePage;
import com.billpay.ui.pages.LoginPage;
import com.billpay.ui.utils.BankApi;
import com.billpay.ui.utils.Evidence;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import org.testng.annotations.Test;

import java.util.Map;
import java.util.Set;

import static com.billpay.ui.data.Money.sar;
import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertFalse;
import static org.testng.Assert.assertNotEquals;

@Epic("BillPay 2.0 web page")
@Feature("Sign in and session")
public class SignInTests extends BaseTest {

    private static final Secret WRONG = Secret.of("not-the-password");

    @Severity(SeverityLevel.BLOCKER)
    @Test(description = "A customer signs in and sees the right name, accounts and total")
    public void signInShowsTheRightBalance() {
        LoginPage login = LoginPage.open();
        Evidence.shot("Sign in page");
        HomePage home = login.signIn(Customers.HAPPY);
        Evidence.shot("Home with balances");

        assertEquals(home.shell().userName(), Customers.HAPPY.fullName(), "Name in the bar");
        assertEquals(home.accounts(), Map.of(1001, sar("10000.00"), 1002, sar("2500.00")), "Accounts");
        assertEquals(home.totalBalance(), sar("12500.00"), "Total of both accounts");
        org.testng.Assert.fail("Deliberate gate test");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "A wrong password shows a message and no balance")
    public void wrongPasswordShowsAMessage() {
        LoginPage login = LoginPage.open().signInRefused(Customers.HAPPY, WRONG);
        Evidence.shot("Wrong password");

        assertFalse(login.error().isBlank(), "The message must say something");
        assertFalse(login.showsABalance(), "No balance without sign in");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "After three wrong passwords even the right one is refused")
    public void threeWrongPasswordsLockTheSignIn() {
        LoginPage login = LoginPage.open();
        for (int attempt = 1; attempt <= 3; attempt++) {
            login.signInRefused(Customers.LOCKED, WRONG);
        }
        String wrongPassword = login.error();
        login = LoginPage.open().signInRefused(Customers.LOCKED, Config.password());
        Evidence.shot("Sign in locked");

        assertNotEquals(login.error(), wrongPassword, "The customer must learn that the sign in is locked");
        assertFalse(login.showsABalance(), "No balance while locked");
    }

    @Severity(SeverityLevel.BLOCKER)
    @Test(description = "The next customer on the same computer sees only their own accounts")
    public void customerSeesOnlyTheirOwnAccounts() {
        HomePage first = signIn(Customers.HAPPY);
        assertEquals(first.accounts().keySet(), Set.of(1001, 1002), "Accounts of customer 1");

        HomePage second = first.shell().signOut().signIn(Customers.EXACT_300);
        Evidence.shot("Second customer on the same computer");

        assertEquals(second.shell().userName(), Customers.EXACT_300.fullName(), "Name in the bar");
        assertEquals(second.accounts(), Map.of(2001, sar("300.00")), "Accounts of customer 2");
        assertEquals(second.totalBalance(), sar("300.00"), "Total of customer 2");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "After sign out, Back in the browser shows no balance")
    public void signOutAndBackShowsNoBalance() {
        LoginPage login = signIn(Customers.HAPPY).shell().transfer().shell().signOut();
        login.pressBack();
        Evidence.shot("Back after sign out");

        assertFalse(login.showsABalance(), "Back must not bring the balance back");
    }

    @Severity(SeverityLevel.CRITICAL)
    @Test(description = "When the session is dead, the next click leads to sign in")
    public void deadSessionReturnsToSignIn() {
        HomePage home = signIn(Customers.HAPPY);
        BankApi.reset();
        LoginPage login = home.shell().billsWithDeadSession();
        Evidence.shot("Session ended");

        assertFalse(login.showsABalance(), "No balance after the session ended");
    }
}
