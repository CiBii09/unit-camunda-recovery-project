package com.unit.worker;

import io.camunda.zeebe.client.ZeebeClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Map;

@RestController
@RequestMapping("/internal/camunda")
public class CamundaStopController {

    private final ZeebeClient zeebeClient;
    private final String apiToken;

    public CamundaStopController(
            ZeebeClient zeebeClient,
            @Value("${worker.security.api-token:}") String apiToken) {
        this.zeebeClient = zeebeClient;
        this.apiToken = apiToken;
    }

    @PostMapping("/stop")
    public StopResponse publishStop(
            @RequestHeader(name = "Authorization", required = false) String authorization,
            @RequestBody StopRequest request) {
        authorize(authorization);
        if (request.applicationId() == null || request.applicationId().isBlank()
                || request.stopEventId() == null || request.stopEventId().isBlank()
                || request.stopReason() == null || request.stopReason().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Application ID, event ID, and reason are required");
        }

        long messageKey = zeebeClient.newPublishMessageCommand()
                .messageName("Recovery stop requested")
                .correlationKey(request.applicationId())
                .messageId(request.stopEventId())
                .timeToLive(Duration.ofMinutes(5))
                .variables(Map.of(
                        "stopReason", request.stopReason(),
                        "stopEventId", request.stopEventId()))
                .send()
                .join()
                .getMessageKey();
        return new StopResponse(messageKey);
    }

    private void authorize(String authorization) {
        if (apiToken.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE, "Worker API authentication is not configured");
        }
        byte[] expected = ("Bearer " + apiToken).getBytes(StandardCharsets.UTF_8);
        byte[] supplied = authorization == null
                ? new byte[0]
                : authorization.getBytes(StandardCharsets.UTF_8);
        if (!MessageDigest.isEqual(expected, supplied)) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Invalid worker credentials");
        }
    }

    public record StopRequest(String applicationId, String stopEventId, String stopReason) {
    }

    public record StopResponse(long messageKey) {
    }
}
