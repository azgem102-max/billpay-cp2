package com.billpay.api.data;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Reads simple CSV files: a header line, then one row per line, no commas inside a cell. */
final class Csv {

    private Csv() {
    }

    static List<Row> read(Path file) {
        try {
            List<String> lines = Files.readAllLines(file);
            String[] header = lines.getFirst().split(",");
            return lines.stream().skip(1).filter(line -> !line.isBlank())
                    .map(line -> row(header, line.split(",", -1), file)).toList();
        } catch (IOException e) {
            throw new UncheckedIOException("Cannot read " + file.toAbsolutePath().normalize(), e);
        }
    }

    private static Row row(String[] header, String[] cells, Path file) {
        if (cells.length != header.length) {
            throw new IllegalStateException(file.getFileName() + " needs " + header.length + " cells in every line, got "
                    + String.join(",", cells));
        }
        Map<String, String> row = new LinkedHashMap<>();
        for (int i = 0; i < header.length; i++) {
            row.put(header[i], cells[i]);
        }
        return new Row(row);
    }
}
