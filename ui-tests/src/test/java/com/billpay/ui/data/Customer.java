package com.billpay.ui.data;

/** One masked test customer. The main account is always customer id * 1000 + 1 (contract). */
public record Customer(int id, String username, String fullName, String iban) {

    public int mainAccount() {
        return id * 1000 + 1;
    }

    @Override
    public String toString() {
        return username;
    }
}
