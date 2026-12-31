package com.unit.worker;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.http.HttpMethod.POST;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;

import java.time.Duration;

class SmsGatewayClientTests {

    @Test
    void sendsStableRequestIdAndAcceptsGatewayDuplicateResponse() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");

        server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                .andExpect(method(POST))
                .andExpect(content().json(
                        "{\"idempotencyKey\":\"900:dispatch-sms-task:2\","
                                + "\"applicationId\":\"APP-OPAQUE-9\","
                                + "\"processInstanceKey\":900,"
                                + "\"attemptNumber\":2,\"retryCount\":2,"
                                + "\"phoneNumber\":\"+15550000000\",\"messageContent\":\"Reminder\"}"))
                .andRespond(withSuccess(
                        "{\"status\":\"DUPLICATE_REQUEST_IGNORED\",\"requestId\":\"req-1\","
                                + "\"gatewayMessageId\":\"GW-1\",\"deliveryStatus\":\"SENT\","
                                + "\"sentAt\":\"2026-11-21T00:00:00Z\"}",
                        APPLICATION_JSON));

        assertDoesNotThrow(() -> client.send(
                "900:dispatch-sms-task:2",
                "APP-OPAQUE-9",
                900,
                2,
                2,
                "+15550000000",
                "Reminder"));
        server.verify();
    }

    @Test
    void serverErrorIsNotClassifiedAsSafeToRetry() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");
        server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                .andExpect(method(POST))
                .andRespond(withServerError());

        SmsGatewayClient.GatewayException error = org.junit.jupiter.api.Assertions.assertThrows(
                SmsGatewayClient.GatewayException.class,
                () -> client.send(
                        "900:dispatch-sms-task:2",
                        "APP-OPAQUE-9",
                        900,
                        2,
                        2,
                        "+15550000000",
                        "Reminder"));

        assertFalse(error.safeToRetry());
        server.verify();
    }

    @Test
    void gatewayErrorsAreTreatedAsUncertainAcrossTransientStatusCodes() {
        for (HttpStatus status : new HttpStatus[] {
                HttpStatus.BAD_GATEWAY,
                HttpStatus.SERVICE_UNAVAILABLE,
                HttpStatus.GATEWAY_TIMEOUT
        }) {
            RestClient.Builder builder = RestClient.builder();
            MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
            SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");
            server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                    .andExpect(method(POST))
                    .andRespond(withStatus(status));

            SmsGatewayClient.GatewayException error =
                    org.junit.jupiter.api.Assertions.assertThrows(
                            SmsGatewayClient.GatewayException.class,
                            () -> client.send(
                                    "900:dispatch-sms-task:2",
                                    "APP-OPAQUE-9",
                                    900,
                                    2,
                                    2,
                                    "+15550000000",
                                    "Reminder"));

            assertFalse(error.safeToRetry());
            server.verify();
        }
    }

    @Test
    void serverConfirmsAnUnprocessedRetryableFailureAndProvidesItsBackoff() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");
        server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                .andExpect(method(POST))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE)
                        .header("X-Request-Processed", "false")
                        .header(HttpHeaders.RETRY_AFTER, "17"));

        SmsGatewayClient.GatewayException error =
                org.junit.jupiter.api.Assertions.assertThrows(
                        SmsGatewayClient.GatewayException.class,
                        () -> client.send(
                                "900:dispatch-sms-task:2",
                                "APP-OPAQUE-9",
                                900,
                                2,
                                2,
                                "+15550000000",
                                "Reminder"));

        assertTrue(error.safeToRetry());
        assertEquals(Duration.ofSeconds(17), error.retryAfter());
        server.verify();
    }

    @Test
    void rateLimitIsSafeToRetryAfterTheGatewayRetryAfterDelay() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");
        server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                .andExpect(method(POST))
                .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                        .header(HttpHeaders.RETRY_AFTER, "17")
                        .body("{\"status\":\"TOO_MANY_REQUESTS\"}"));

        SmsGatewayClient.GatewayException error =
                org.junit.jupiter.api.Assertions.assertThrows(
                        SmsGatewayClient.GatewayException.class,
                        () -> client.send(
                                "900:dispatch-sms-task:2",
                                "APP-OPAQUE-9",
                                900,
                                2,
                                2,
                                "+15550000000",
                                "Reminder"));

        assertTrue(error.safeToRetry());
        assertEquals(Duration.ofSeconds(17), error.retryAfter());
        server.verify();
    }

    @Test
    void rateLimitWithoutValidRetryAfterUsesConfiguredWorkerBackoff() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");
        server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                .andExpect(method(POST))
                .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                        .header(HttpHeaders.RETRY_AFTER, "invalid")
                        .body("{\"status\":\"TOO_MANY_REQUESTS\"}"));

        SmsGatewayClient.GatewayException error =
                org.junit.jupiter.api.Assertions.assertThrows(
                        SmsGatewayClient.GatewayException.class,
                        () -> client.send(
                                "900:dispatch-sms-task:2",
                                "APP-OPAQUE-9",
                                900,
                                2,
                                2,
                                "+15550000000",
                                "Reminder"));

        assertTrue(error.safeToRetry());
        org.junit.jupiter.api.Assertions.assertNull(error.retryAfter());
        server.verify();
    }
}
