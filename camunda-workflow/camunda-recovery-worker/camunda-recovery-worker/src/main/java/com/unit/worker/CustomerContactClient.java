package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CustomerContactClient {

    private final RestClient restClient;

    public CustomerContactClient(
            RestClient.Builder restClientBuilder,
            @Value("${worker.customer-contact.base-url:http://localhost:8080}") String baseUrl,
            @Value("${worker.customer-contact.api-token:}") String apiToken) {
        this.restClient = restClientBuilder
                .baseUrl(baseUrl)
                .defaultHeader("Authorization", "Bearer " + apiToken)
                .build();
    }

    public SmsPayload getSmsPayload(String customerRefId, String applicationId) {
        SmsPayload payload = restClient.post()
                .uri("/api/v1/camunda/sms-payload")
                .body(new SmsPayloadRequest(customerRefId, applicationId))
                .retrieve()
                .body(SmsPayload.class);
        if (payload == null
                || payload.phoneNumber() == null || payload.phoneNumber().isBlank()
                || payload.messageContent() == null || payload.messageContent().isBlank()) {
            throw new IllegalStateException("Backend returned an invalid SMS payload");
        }
        return payload;
    }

    private record SmsPayloadRequest(
            @JsonProperty("customerRefId") String customerRefId,
            @JsonProperty("applicationId") String applicationId) {
    }

    public record SmsPayload(
            @JsonProperty("phoneNumber") String phoneNumber,
            @JsonProperty("messageContent") String messageContent) {
    }
}
