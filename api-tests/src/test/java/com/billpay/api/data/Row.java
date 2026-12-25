package com.billpay.api.data;

import java.math.BigDecimal;
import java.util.Map;

/** One line of a CSV file. The report shows the text of its "case" column. */
public record Row(Map<String, String> cells) {

    public String get(String column) {
        String cell = cells.get(column);
        if (cell == null) {
            throw new IllegalArgumentException("No column " + column + " in " + cells.keySet());
        }
        return cell;
    }

    public int number(String column) {
        return Integer.parseInt(get(column));
    }

    /** The cell as a JSON value: 'in quotes' is text, anything else is a number. */
    public Object json(String column) {
        String cell = get(column);
        return cell.startsWith("'") ? cell.substring(1, cell.length() - 1) : new BigDecimal(cell);
    }

    @Override
    public String toString() {
        return get("case");
    }
}
