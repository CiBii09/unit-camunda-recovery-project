package com.unit.worker;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.http.HttpMethod.POST;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;

class SmsGatewayClientTests {

    @Test
    void sendsStableRequestIdAndAcceptsGatewayDuplicateResponse() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SmsGatewayClient client = new SmsGatewayClient(builder, "http://localhost:4500");

        server.expect(requestTo("http://localhost:4500/api/v1/sms/adapter/send"))
                .andExpect(method(POST))
                .andExpect(content().json(
                        "{\"requestId\":\"req-1\",\"retryCount\":2,"
                                + "\"phoneNumber\":\"+15550000000\",\"messageContent\":\"Reminder\"}"))
                .andRespond(withSuccess(
                        "{\"status\":\"DUPLICATE_REQUEST_IGNORED\",\"requestId\":\"req-1\","
                                + "\"gatewayMessageId\":\"GW-1\",\"deliveryStatus\":\"SENT\","
                                + "\"sentAt\":\"2026-11-21T00:00:00Z\"}",
                        APPLICATION_JSON));

        assertDoesNotThrow(() -> client.send("req-1", 2, "+15550000000", "Reminder"));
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
                () -> client.send("process:dispatch_sms:0", 2, "+15550000000", "Reminder"));

        assertFalse(error.safeToRetry());
        server.verify();
    }
}
