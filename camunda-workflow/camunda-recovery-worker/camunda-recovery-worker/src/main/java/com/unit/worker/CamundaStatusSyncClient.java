package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.camunda.zeebe.client.api.response.ActivatedJob;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.util.Map;

@Component
public class CamundaStatusSyncClient {

    private final RestClient restClient;

    public CamundaStatusSyncClient(
            RestClient.Builder restClientBuilder,
            @Value("${worker.status-sync.base-url:http://localhost:8080}") String baseUrl,
            @Value("${worker.status-sync.api-token:}") String apiToken) {
        this.restClient = restClientBuilder
                .baseUrl(baseUrl)
                .defaultHeader("Authorization", "Bearer " + apiToken)
                .build();
    }

    public void report(
            ActivatedJob job,
            String idempotencyKey,
            String status,
            String reason,
            Map<String, Object> variables) {
        Object applicationId = variables.get("applicationId");
        Object attemptNumber = variables.get("attemptNumber");
        if (!(applicationId instanceof String applicationIdText)
                || applicationIdText.isBlank()) {
            throw new IllegalArgumentException(
                    "Required variable 'applicationId' is missing for status synchronization");
        }
        if (!(attemptNumber instanceof Number attempt)) {
            throw new IllegalArgumentException(
                    "Required numeric variable 'attemptNumber' is missing for status synchronization");
        }

        restClient.post()
                .uri("/api/v1/camunda/status")
                .body(new StatusReport(
                        idempotencyKey,
                        job.getProcessInstanceKey(),
                        applicationIdText,
                        attempt.intValue(),
                        status,
                        reason,
                        text(variables.get("gatewayStatus")),
                        text(variables.get("gatewayMessageId")),
                        text(variables.get("deliveryStatus")),
                        text(variables.get("sentAt"))))
                .retrieve()
                .toBodilessEntity();
    }

    public void reportStopped(
            ActivatedJob job, String applicationId, String stopEventId) {
        restClient.post()
                .uri("/api/v1/camunda/process-status")
                .body(new ProcessStatusReport(
                        job.getProcessInstanceKey(),
                        applicationId,
                        "STOPPED",
                        stopEventId))
                .retrieve()
                .toBodilessEntity();
    }

    private static String text(Object value) {
        return value instanceof String text && !text.isBlank() ? text : null;
    }

    private record StatusReport(
            @JsonProperty("idempotencyKey") String idempotencyKey,
            @JsonProperty("processInstanceKey") long processInstanceKey,
            @JsonProperty("applicationId") String applicationId,
            @JsonProperty("attemptNumber") int attemptNumber,
            @JsonProperty("status") String status,
            @JsonProperty("blockReason") String blockReason,
            @JsonProperty("gatewayStatus") String gatewayStatus,
            @JsonProperty("gatewayMessageId") String gatewayMessageId,
            @JsonProperty("deliveryStatus") String deliveryStatus,
            @JsonProperty("sentAt") String sentAt) {
    }

    private record ProcessStatusReport(
            @JsonProperty("processInstanceKey") long processInstanceKey,
            @JsonProperty("applicationId") String applicationId,
            @JsonProperty("processStatus") String processStatus,
            @JsonProperty("stopEventId") String stopEventId) {
    }
}
