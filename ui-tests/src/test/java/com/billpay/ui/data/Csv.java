package com.billpay.ui.data;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Small UTF-8 CSV reader: first line is the header, '#' starts a comment, quotes allow commas. */
public final class Csv {

    private Csv() {
    }

    public static List<Map<String, String>> file(Path path) {
        if (!Files.isReadable(path)) {
            throw new IllegalStateException("Test data not found: " + path.toAbsolutePath().normalize()
                    + " (run Maven from the ui-tests folder, or set -Dcustomers.csv)");
        }
        try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            return read(reader, path.toString());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static List<Map<String, String>> resource(String name) {
        InputStream in = Csv.class.getClassLoader().getResourceAsStream(name);
        if (in == null) {
            throw new IllegalStateException("Test data not found on the classpath: " + name);
        }
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            return read(reader, name);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static List<Map<String, String>> read(BufferedReader reader, String source) throws IOException {
        List<Map<String, String>> rows = new ArrayList<>();
        List<String> header = null;
        String line;
        while ((line = reader.readLine()) != null) {
            line = line.replace("\uFEFF", "");
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            List<String> cells = split(line);
            if (header == null) {
                header = cells;
                continue;
            }
            if (cells.size() != header.size()) {
                throw new IllegalStateException(source + ": expected " + header.size() + " columns in line: " + line);
            }
            Map<String, String> row = new LinkedHashMap<>();
            for (int i = 0; i < cells.size(); i++) {
                row.put(header.get(i), cells.get(i));
            }
            rows.add(row);
        }
        return rows;
    }

    private static List<String> split(String line) {
        List<String> cells = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean quoted = false;
        for (char c : line.toCharArray()) {
            if (c == '"') {
                quoted = !quoted;
            } else if (c == ',' && !quoted) {
                cells.add(cell.toString());
                cell.setLength(0);
            } else {
                cell.append(c);
            }
        }
        cells.add(cell.toString());
        return cells;
    }
}
