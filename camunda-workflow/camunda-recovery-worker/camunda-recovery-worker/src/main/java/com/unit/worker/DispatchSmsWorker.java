package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import io.camunda.zeebe.spring.client.annotation.ZeebeWorker;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class DispatchSmsWorker extends BaseIdempotentWorker {

    private final SuppressionClient suppressionClient;
    private final SmsGatewayClient smsGatewayClient;
    private final CustomerContactClient customerContactClient;
    private final SafetyControlClient safetyControlClient;

    public DispatchSmsWorker(
            IdempotencyStore idempotencyStore,
            WorkerRetryPolicy retryPolicy,
            DeadLetterClient deadLetterClient,
            SuppressionClient suppressionClient,
            SmsGatewayClient smsGatewayClient,
            CustomerContactClient customerContactClient,
            SafetyControlClient safetyControlClient) {
        super(idempotencyStore, retryPolicy, deadLetterClient);
        this.suppressionClient = suppressionClient;
        this.smsGatewayClient = smsGatewayClient;
        this.customerContactClient = customerContactClient;
        this.safetyControlClient = safetyControlClient;
    }

    @ZeebeWorker(
            type = "dispatch-sms-task",
            autoComplete = false,
            timeout = 300_000,
            requestTimeout = 15,
            maxJobsActive = 5,
            pollInterval = 1_000)
    public void worker(JobClient client, ActivatedJob job) {
        super.handleJob(client, job);
    }

    @Override
    protected WorkerResult executeBusinessLogic(
            JobClient client, ActivatedJob job, String idempotencyKey, String claimToken) throws Exception {
        SafetyControlClient.SafetyStatus safetyStatus = checkSafetyOrHold(job, idempotencyKey);
        if (safetyStatus == null || safetyStatus.blocksDispatch()) {
            return safeHold(safetyStatus, idempotencyKey);
        }

        Map<String, Object> variables = job.getVariablesAsMap();
        String customerRefId = requiredString(variables, "customerRefId");
        String applicationId = requiredString(variables, "applicationId");

        SuppressionClient.Decision decision;
        try {
            decision = suppressionClient.checkBeforeSend(customerRefId, applicationId);
        } catch (Exception e) {
            throw new SafeToRetryException("Suppression service check failed", e);
        }
        if (!decision.allowed()) {
            log.info("Không gửi SMS do cổng suppression từ chối [IdempotencyKey: {}]", idempotencyKey);
            return WorkerResult.completed(Map.of("status", "SUPPRESSED"));
        }

        safetyStatus = checkSafetyOrHold(job, idempotencyKey);
        if (safetyStatus == null || safetyStatus.blocksDispatch()) {
            return safeHold(safetyStatus, idempotencyKey);
        }

        CustomerContactClient.SmsPayload smsPayload;
        try {
            smsPayload = customerContactClient.getSmsPayload(customerRefId, applicationId);
        } catch (Exception e) {
            throw new SafeToRetryException("Could not retrieve SMS delivery data from the backend", e);
        }

        markSideEffectStarted(idempotencyKey, claimToken);
        try {
            smsGatewayClient.send(
                    idempotencyKey,
                    job.getRetries(),
                    smsPayload.phoneNumber(),
                    smsPayload.messageContent());
        } catch (SmsGatewayClient.GatewayException e) {
            if (e.safeToRetry()) {
                throw new SafeToRetryException("SMS gateway connection failed before sending", e);
            }
            throw new UncertainSideEffectException(
                    "SMS gateway outcome is uncertain; the idempotency claim is retained", e);
        } catch (Exception e) {
            throw new UncertainSideEffectException(
                    "SMS gateway outcome is uncertain; the idempotency claim is retained", e);
        }
        log.info("Đã gửi yêu cầu SMS [IdempotencyKey: {}]", idempotencyKey);
        return WorkerResult.completed(Map.of("status", "SENT"));
    }

    private SafetyControlClient.SafetyStatus checkSafetyOrHold(
            ActivatedJob job, String idempotencyKey) {
        try {
            return safetyControlClient.getStatus();
        } catch (RuntimeException e) {
            log.error("Không thể kiểm tra safety controls; chuyển sang Safe Hold "
                    + "[JobKey: {}, IdempotencyKey: {}]", job.getKey(), idempotencyKey, e);
            return null;
        }
    }

    private WorkerResult safeHold(
            SafetyControlClient.SafetyStatus status, String idempotencyKey) {
        log.warn("SMS dispatch được chuyển sang Safe Hold [IdempotencyKey: {}, Reason: {}]",
                idempotencyKey,
                status == null ? "SAFETY_STATUS_UNAVAILABLE" : status.blockReason());
        return WorkerResult.safeHold(Map.of("status", "SAFE_HOLD"));
    }

    private static String requiredString(Map<String, Object> variables, String name) {
        Object value = variables.get(name);
        if (!(value instanceof String) || ((String) value).isBlank()) {
            throw new IllegalArgumentException("Required variable '" + name + "' is missing or blank");
        }
        return (String) value;
    }
}