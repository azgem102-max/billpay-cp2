package com.billpay.ui.tests;

import com.billpay.ui.data.Customer;
import com.billpay.ui.pages.HomePage;
import com.billpay.ui.pages.LoginPage;
import com.billpay.ui.utils.BankApi;
import com.billpay.ui.utils.DriverFactory;
import com.billpay.ui.utils.DriverFactory.Device;
import org.testng.annotations.AfterClass;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.BeforeMethod;

/** Every test starts from the first test data and a new tab, so no test needs another one. */
public abstract class BaseTest {

    protected Device device() {
        return Device.DESKTOP;
    }

    @BeforeClass(alwaysRun = true)
    public void startBrowser() {
        DriverFactory.start(device());
    }

    @BeforeMethod(alwaysRun = true)
    public void startClean() {
        BankApi.reset();
        DriverFactory.freshTab();
    }

    @AfterClass(alwaysRun = true)
    public void closeBrowser() {
        DriverFactory.quit();
    }

    protected static HomePage signIn(Customer customer) {
        return LoginPage.open().signIn(customer);
    }
}
