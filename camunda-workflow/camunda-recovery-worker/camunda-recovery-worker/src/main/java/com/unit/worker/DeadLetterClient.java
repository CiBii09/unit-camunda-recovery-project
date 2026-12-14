package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import io.camunda.zeebe.client.api.response.ActivatedJob;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.util.Map;

@Component
public class DeadLetterClient {

    private final RestClient restClient;

    public DeadLetterClient(
            RestClient.Builder restClientBuilder,
            @Value("${worker.dead-letter.base-url:http://localhost:8080}") String baseUrl) {
        this.restClient = restClientBuilder.baseUrl(baseUrl).build();
    }

    public Map<String, Object> createTask(ActivatedJob job) {
        DeadLetterResponse response = restClient.post()
                .uri("/api/camunda/dead-letter")
                .body(new DeadLetterRequest(
                        job.getProcessInstanceKey(),
                        job.getKey(),
                        job.getType(),
                        job.getRetries()))
                .retrieve()
                .body(DeadLetterResponse.class);
        if (response == null || response.id() == null || response.id().isBlank()) {
            throw new IllegalStateException("Staff Help Queue returned an invalid dead-letter response");
        }
        return Map.of(
                "status", "DEAD_LETTER");
    }

    private record DeadLetterRequest(
            @JsonProperty("process_instance_key") long processInstanceKey,
            @JsonProperty("job_key") long jobKey,
            @JsonProperty("task_type") String taskType,
            @JsonProperty("retries_remaining") int retriesRemaining) {
    }

    private record DeadLetterResponse(String id, String opaqueRef) {
    }
}
