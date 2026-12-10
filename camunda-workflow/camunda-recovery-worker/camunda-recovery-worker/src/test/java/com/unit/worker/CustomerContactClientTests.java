package com.unit.worker;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.http.HttpMethod.POST;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class CustomerContactClientTests {

    @Test
    void fetchesSensitiveDeliveryDataUsingOpaqueReferencesAndWorkerAuthentication() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        CustomerContactClient client = new CustomerContactClient(
                builder, "http://localhost:8080", "test-token");

        server.expect(requestTo("http://localhost:8080/api/v1/camunda/sms-payload"))
                .andExpect(method(POST))
                .andExpect(header("Authorization", "Bearer test-token"))
                .andExpect(content().json(
                        "{\"customerRefId\":\"CREF-1\",\"applicationId\":\"APP-1\"}"))
                .andRespond(withSuccess(
                        "{\"phoneNumber\":\"+15550000000\",\"messageContent\":\"Reminder\"}",
                        APPLICATION_JSON));

        CustomerContactClient.SmsPayload payload = client.getSmsPayload("CREF-1", "APP-1");

        assertEquals("+15550000000", payload.phoneNumber());
        assertEquals("Reminder", payload.messageContent());
        server.verify();
    }
}
