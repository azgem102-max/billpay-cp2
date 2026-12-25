package com.billpay.api.data;

/** One test customer. The number of the main account follows from the customer number. */
public record Customer(int id, String username, String maskedName, String iban) {

    public int account() {
        return id * 1000 + 1;
    }
}
