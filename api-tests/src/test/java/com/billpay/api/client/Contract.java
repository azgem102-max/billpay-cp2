package com.billpay.api.client;

import io.restassured.http.ContentType;
import io.restassured.response.Response;

import static io.restassured.module.jsv.JsonSchemaValidator.matchesJsonSchemaInClasspath;
import static org.hamcrest.Matchers.emptyOrNullString;

/** What every answer must have, whatever the test is about: the version header and a body that fits its schema. */
final class Contract {

    private Contract() {
    }

    /** @param schema name of the schema file for a success answer; error answers are always held to error.json */
    static void check(Response response, String schema) {
        response.then().header("X-App-Version", "2.0.0");
        if (response.statusCode() == 204) {
            response.then().body(emptyOrNullString());
            return;
        }
        String file = response.statusCode() < 400 ? schema : "error";
        response.then()
                .contentType(ContentType.JSON)
                .body(matchesJsonSchemaInClasspath("schemas/" + file + ".json"));
    }
}
