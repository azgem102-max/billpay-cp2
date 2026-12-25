package com.billpay.api.client;

import com.billpay.api.config.Config;
import io.qameta.allure.Allure;
import io.qameta.allure.restassured.AllureRestAssured;
import io.restassured.builder.RequestSpecBuilder;
import io.restassured.common.config.NumberReturnType;
import io.restassured.config.EncoderConfig;
import io.restassured.config.HttpClientConfig;
import io.restassured.config.JsonConfig;
import io.restassured.config.LogConfig;
import io.restassured.config.RestAssuredConfig;
import io.restassured.http.ContentType;
import io.restassured.http.Method;
import io.restassured.response.Response;
import io.restassured.specification.RequestSpecification;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

import static io.restassured.RestAssured.given;

/**
 * The one way out of the suite. Every request passes through send, and send checks every answer against the
 * contract, so a test cannot skip the schema.
 */
final class Http {

    private static final RestAssuredConfig SETTINGS = RestAssuredConfig.config()
            .httpClient(HttpClientConfig.httpClientConfig()
                    .connectTimeout(Duration.ofSeconds(5))
                    .readTimeout(Duration.ofSeconds(20)))
            .encoderConfig(EncoderConfig.encoderConfig().defaultContentCharset(StandardCharsets.UTF_8))
            .jsonConfig(JsonConfig.jsonConfig().numberReturnType(NumberReturnType.BIG_DECIMAL))
            .logConfig(LogConfig.logConfig().blacklistHeader("Authorization", "X-Test-Key"));

    private final RequestSpecification spec;

    Http(Map<String, String> headers) {
        spec = new RequestSpecBuilder()
                .setBaseUri(Config.url())
                .setAccept(ContentType.JSON)
                .setConfig(SETTINGS)
                .addHeaders(headers)
                .build();
    }

    Response send(Method method, String path, Object body, String schema) {
        return send(method, path, ContentType.JSON, body, Map.of(), schema);
    }

    Response send(Method method, String path, ContentType type, Object body, Map<String, String> headers,
                  String schema) {
        return exchange(given().spec(spec).filter(new AllureRestAssured()).headers(headers),
                method, path, type, body, schema);
    }

    /** For bodies that carry a password: the report shows the step, not what was in it. */
    Response sendUnrecorded(Method method, String path, Object body, String schema) {
        return exchange(given().spec(spec), method, path, ContentType.JSON, body, schema);
    }

    private static Response exchange(RequestSpecification request, Method method, String path, ContentType type,
                                     Object body, String schema) {
        return Allure.step(method + " " + path, () -> {
            if (body != null) {
                request.contentType(type).body(body);
            }
            Response response = request.request(method, path);
            Contract.check(response, schema);
            return response;
        });
    }
}
