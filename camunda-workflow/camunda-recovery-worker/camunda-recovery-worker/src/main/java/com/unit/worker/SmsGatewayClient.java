package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClient;

import java.net.ConnectException;
import java.net.UnknownHostException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

@Component
public class SmsGatewayClient {

    private static final String REQUEST_PROCESSED_HEADER = "X-Request-Processed";

    private final RestClient restClient;

    public SmsGatewayClient(
            RestClient.Builder restClientBuilder,
            @Value("${worker.sms-gateway.base-url:http://localhost:4500}") String baseUrl) {
        this.restClient = restClientBuilder.baseUrl(baseUrl).build();
    }

    public GatewayReceipt send(
            String idempotencyKey,
            String applicationId,
            long processInstanceKey,
            int attemptNumber,
            int retriesRemaining,
            String phoneNumber,
            String messageContent) {
        GatewayResponse response;
        try {
            response = restClient.post()
                    .uri("/api/v1/sms/adapter/send")
                    .body(new GatewayRequest(
                            idempotencyKey,
                            applicationId,
                            processInstanceKey,
                            attemptNumber,
                            retriesRemaining,
                            phoneNumber,
                            messageContent))
                    .retrieve()
                    .body(GatewayResponse.class);
        } catch (ResourceAccessException e) {
            throw new GatewayException(
                    "SMS gateway connection failed",
                    e,
                    definitelyNotConnected(e));
        } catch (HttpStatusCodeException e) {
            int statusCode = e.getStatusCode().value();
            HttpHeaders headers = e.getResponseHeaders();
            boolean rateLimited = statusCode == HttpStatus.TOO_MANY_REQUESTS.value();
            boolean explicitlyNotProcessed = headers != null
                    && "false".equalsIgnoreCase(
                            headers.getFirst(REQUEST_PROCESSED_HEADER));
            boolean retryableGatewayFailure = explicitlyNotProcessed
                    && (statusCode == HttpStatus.BAD_GATEWAY.value()
                    || statusCode == HttpStatus.SERVICE_UNAVAILABLE.value()
                    || statusCode == HttpStatus.GATEWAY_TIMEOUT.value());
            boolean safeToRetry = rateLimited || retryableGatewayFailure;
            throw new GatewayException(
                    rateLimited
                            ? "SMS gateway rate limit reached"
                            : "SMS gateway response is uncertain",
                    e,
                    safeToRetry,
                    safeToRetry ? retryAfter(headers) : null);
        } catch (RestClientException e) {
            throw new GatewayException("SMS gateway response is uncertain", e, false);
        }
        if (response == null
                || !("ADAPTER_SUCCESS".equals(response.status())
                || "DUPLICATE_REQUEST_IGNORED".equals(response.status()))) {
            throw new GatewayException("SMS gateway returned an unsuccessful response", null, false);
        }
        return new GatewayReceipt(
                response.status(),
                response.gatewayMessageId(),
                response.deliveryStatus(),
                response.sentAt() == null ? Instant.now().toString() : response.sentAt());
    }

    private static boolean definitelyNotConnected(Throwable error) {
        Throwable cause = error;
        while (cause != null) {
            if (cause instanceof ConnectException || cause instanceof UnknownHostException) {
                return true;
            }
            cause = cause.getCause();
        }
        return false;
    }

    private static Duration retryAfter(HttpHeaders headers) {
        if (headers == null) {
            return null;
        }
        String value = headers.getFirst(HttpHeaders.RETRY_AFTER);
        if (value == null || value.isBlank()) {
            return null;
        }

        try {
            long seconds = Long.parseLong(value.trim());
            return seconds > 0 ? Duration.ofSeconds(seconds) : null;
        } catch (NumberFormatException ignored) {
            try {
                Instant retryAt = ZonedDateTime.parse(
                        value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
                Duration delay = Duration.between(Instant.now(), retryAt);
                return delay.isNegative() || delay.isZero() ? null : delay;
            } catch (RuntimeException ignoredDate) {
                return null;
            }
        }
    }

    private record GatewayRequest(
            String idempotencyKey,
            String applicationId,
            long processInstanceKey,
            int attemptNumber,
            @JsonProperty("retryCount") int retryCount,
            String phoneNumber,
            String messageContent) {
    }

    private record GatewayResponse(
            String status,
            String gatewayMessageId,
            String deliveryStatus,
            String sentAt) {
    }

    public record GatewayReceipt(
            String status,
            String gatewayMessageId,
            String deliveryStatus,
            String sentAt) {
    }

    public static class GatewayException extends RuntimeException {

        private final boolean safeToRetry;
        private final Duration retryAfter;

        private GatewayException(String message, Throwable cause, boolean safeToRetry) {
            this(message, cause, safeToRetry, null);
        }

        GatewayException(
                String message,
                Throwable cause,
                boolean safeToRetry,
                Duration retryAfter) {
            super(message, cause);
            this.safeToRetry = safeToRetry;
            this.retryAfter = retryAfter;
        }

        public boolean safeToRetry() {
            return safeToRetry;
        }

        public Duration retryAfter() {
            return retryAfter;
        }
    }
}
