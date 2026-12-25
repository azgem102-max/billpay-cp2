package com.billpay.ui.pages;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Reads "2026-11-30" or "30 Nov 2026" out of a page text. */
final class DateOnPage {

    private static final Pattern ISO = Pattern.compile("\\d{4}-\\d{2}-\\d{2}");
    private static final Pattern WORDS = Pattern.compile("(\\d{1,2}) ([A-Z][a-z]{2})[a-z]* (\\d{4})");

    private DateOnPage() {
    }

    static LocalDate read(String text) {
        Matcher iso = ISO.matcher(text);
        if (iso.find()) {
            return LocalDate.parse(iso.group());
        }
        Matcher words = WORDS.matcher(text);
        if (words.find()) {
            return LocalDate.parse(words.group(1) + " " + words.group(2) + " " + words.group(3),
                    DateTimeFormatter.ofPattern("d MMM uuuu", Locale.ENGLISH));
        }
        throw new IllegalArgumentException("No date in the page text: '" + text + "'");
    }
}
