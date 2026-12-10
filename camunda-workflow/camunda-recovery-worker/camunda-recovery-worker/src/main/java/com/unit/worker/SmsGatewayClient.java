package com.unit.worker;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClient;

import java.net.ConnectException;
import java.net.UnknownHostException;
import java.time.Instant;

@Component
public class SmsGatewayClient {

    private final RestClient restClient;

    public SmsGatewayClient(
            RestClient.Builder restClientBuilder,
            @Value("${worker.sms-gateway.base-url:http://localhost:4500}") String baseUrl) {
        this.restClient = restClientBuilder.baseUrl(baseUrl).build();
    }

    public GatewayReceipt send(
            String requestId, int retriesRemaining, String phoneNumber, String messageContent) {
        GatewayResponse response;
        try {
            response = restClient.post()
                    .uri("/api/v1/sms/adapter/send")
                    .body(new GatewayRequest(requestId, retriesRemaining, phoneNumber, messageContent))
                    .retrieve()
                    .body(GatewayResponse.class);
        } catch (ResourceAccessException e) {
            throw new GatewayException(
                    "SMS gateway connection failed",
                    e,
                    definitelyNotConnected(e));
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

    private record GatewayRequest(
            String requestId,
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

        private GatewayException(String message, Throwable cause, boolean safeToRetry) {
            super(message, cause);
            this.safeToRetry = safeToRetry;
        }

        public boolean safeToRetry() {
            return safeToRetry;
        }
    }
}
