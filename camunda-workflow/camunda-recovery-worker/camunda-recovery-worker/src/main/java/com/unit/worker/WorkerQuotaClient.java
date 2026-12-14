package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.util.Map;

@Component
public class WorkerQuotaClient {

    private static final String API_PATH = "/api/v1/worker/quota";

    private final RestClient restClient;
    private final String apiKey;

    public WorkerQuotaClient(
            RestClient.Builder builder,
            @Value("${worker.quota.base-url:http://localhost:8000}") String baseUrl,
            @Value("${worker.quota.api-key:}") String apiKey) {

        this.apiKey = apiKey;

        RestClient.Builder configuredBuilder = builder.baseUrl(baseUrl);

        if (apiKey != null && !apiKey.isBlank()) {
            configuredBuilder.defaultHeader("X-Worker-API-Key", apiKey);
        }

        this.restClient = configuredBuilder.build();
    }

    public ReservationResult reserve(
            String reservationKey,
            String requestId,
            int attempt,
            String bank,
            String applicationId) {

        ReserveRequest request = new ReserveRequest(
                reservationKey,
                requestId,
                attempt,
                bank,
                applicationId
        );

        Map<String, Object> response = post(
                API_PATH + "/reserve",
                request
        );

        boolean allowed = Boolean.TRUE.equals(response.get("allowed"));

        return new ReservationResult(
                allowed,
                stringValue(response.get("status")),
                stringValue(response.get("reservation_key")),
                response
        );
    }

    public Map<String, Object> markInFlight(String reservationKey) {
        return post(reservationPath(reservationKey, "in-flight"));
    }

    public Map<String, Object> markConsumed(String reservationKey) {
        return post(reservationPath(reservationKey, "consumed"));
    }

    public Map<String, Object> requireReconciliation(String reservationKey) {
        return post(reservationPath(reservationKey, "reconciliation"));
    }

    public Map<String, Object> confirmNotSent(String reservationKey) {
        return post(reservationPath(reservationKey, "confirm-not-sent"));
    }

    public Map<String, Object> release(String reservationKey) {
        return post(reservationPath(reservationKey, "release"));
    }

    private String reservationPath(String reservationKey, String operation) {
        if (reservationKey == null
                || !reservationKey.matches("[A-Za-z0-9._:-]{1,200}")) {
            throw new IllegalArgumentException("Invalid reservation key");
        }

        return API_PATH + "/" + reservationKey + "/" + operation;
    }

    private Map<String, Object> post(String path) {
        return post(path, null);
    }

    private Map<String, Object> post(String path, Object body) {
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalStateException(
                    "WORKER_INTERNAL_API_KEY must be configured before quota API calls");
        }

        try {
            RestClient.RequestBodySpec request = restClient.post().uri(path);

            if (body != null) {
                request.body(body);
            }

            Map<String, Object> response = request
                    .retrieve()
                    .body(new ParameterizedTypeReference<>() {});

            return response == null ? Map.of() : response;

        } catch (RestClientResponseException e) {
            throw new QuotaApiException(
                    e.getStatusCode().value(),
                    "Worker quota API returned HTTP "
                            + e.getStatusCode().value(),
                    e
            );
        } catch (RuntimeException e) {
            if (e instanceof QuotaApiException) {
                throw e;
            }

            throw new QuotaApiException(
                    0,
                    "Cannot communicate with Worker quota API",
                    e
            );
        }
    }

    private static String stringValue(Object value) {
        return value == null ? null : value.toString();
    }

    public record ReserveRequest(
            @JsonProperty("reservation_key") String reservationKey,
            @JsonProperty("request_id") String requestId,
            @JsonProperty("attempt") int attempt,
            @JsonProperty("bank") String bank,
            @JsonProperty("application_id") String applicationId
    ) {}

    public record ReservationResult(
            boolean allowed,
            String status,
            String reservationKey,
            Map<String, Object> response
    ) {}

    public static class QuotaApiException extends RuntimeException {

        private final int httpStatus;

        public QuotaApiException(
                int httpStatus,
                String message,
                Throwable cause) {
            super(message, cause);
            this.httpStatus = httpStatus;
        }

        public int getHttpStatus() {
            return httpStatus;
        }

        public boolean isAmbiguousTransportFailure() {
            return httpStatus == 0 || httpStatus >= 500;
        }
    }
}
