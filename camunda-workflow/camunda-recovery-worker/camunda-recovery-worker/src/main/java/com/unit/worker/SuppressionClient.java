
package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class SuppressionClient {

    private final RestClient restClient;

    public SuppressionClient(
            RestClient.Builder restClientBuilder,
            @Value("${worker.suppression.base-url:http://localhost:8080}") String baseUrl) {
        this.restClient = restClientBuilder
                .baseUrl(baseUrl)
                .build();
    }

    public Decision checkBeforeDispatch(
            String assignmentRef,
            String bank,
            String applicationId) {

        Decision decision = restClient.post()
                .uri("/experiments/dispatch-check")
                .body(new DispatchCheckRequest(assignmentRef, bank, applicationId))
                .retrieve()
                .body(Decision.class);

        if (decision == null || decision.reason() == null || decision.reason().isBlank()) {
            throw new IllegalStateException(
                    "Experiment dispatch-check returned an invalid decision");
        }

        return decision;
    }

    private record DispatchCheckRequest(
            @JsonProperty("assignment_ref") String assignmentRef,
            @JsonProperty("bank") String bank,
            @JsonProperty("application_id") String applicationId) {
    }

    public record Decision(
            @JsonProperty("allowed_for_next_gates") boolean allowedForNextGates,
            @JsonProperty("reason") String reason) {
    }
}
