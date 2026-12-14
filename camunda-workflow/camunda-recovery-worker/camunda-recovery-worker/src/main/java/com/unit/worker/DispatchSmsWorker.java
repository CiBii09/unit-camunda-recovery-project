package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import io.camunda.zeebe.spring.client.annotation.ZeebeWorker;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

@Slf4j
@Component
public class DispatchSmsWorker extends BaseIdempotentWorker {

    private final SuppressionClient suppressionClient;
    private final SmsGatewayClient smsGatewayClient;
    private final SafetyControlClient safetyControlClient;
    private final WorkerQuotaClient quotaClient;

    public DispatchSmsWorker(
            IdempotencyStore idempotencyStore,
            WorkerRetryPolicy retryPolicy,
            SuppressionClient suppressionClient,
            SmsGatewayClient smsGatewayClient,
            SafetyControlClient safetyControlClient,
            WorkerQuotaClient quotaClient) {
        super(idempotencyStore, retryPolicy);
        this.suppressionClient = suppressionClient;
        this.smsGatewayClient = smsGatewayClient;
        this.safetyControlClient = safetyControlClient;
        this.quotaClient = quotaClient;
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
    protected String getIdempotencyKey(ActivatedJob job) {
        Object requestId = job.getVariablesAsMap().get("requestId");
        if (!(requestId instanceof String) || ((String) requestId).isBlank()) {
            throw new IllegalArgumentException(
                    "Required variable 'requestId' is missing or blank");
        }
        return "dispatch-sms-task:" + requestId;
    }

    @Override
    protected WorkerResult executeBusinessLogic(
            JobClient client,
            ActivatedJob job,
            String idempotencyKey) {

        Map<String, Object> variables = job.getVariablesAsMap();

        String requestId = requiredString(variables, "requestId");
        String assignmentRef = requiredString(variables, "assignment_ref");
        String bank = requiredString(variables, "bank");
        String applicationId = requiredString(variables, "application_id");

        SafetyControlClient.SafetyStatus safetyStatus =
                checkSafetyOrHold(job, idempotencyKey);

        if (safetyStatus == null || safetyStatus.blocksDispatch()) {
            return safeHold(
                    safetyStatus, "SAFETY_CONTROL_BLOCKED", idempotencyKey);
        }

        SuppressionClient.Decision decision;
        try {
            decision = suppressionClient.checkBeforeDispatch(
                    assignmentRef, bank, applicationId);
        } catch (Exception e) {
            log.error("Không thể kiểm tra suppression; không gửi SMS", e);
            return safeHoldReason(
                    "SUPPRESSION_CHECK_UNAVAILABLE", safetyStatus, idempotencyKey);
        }

        if (decision == null) {
            return safeHoldReason(
                    "SUPPRESSION_DECISION_UNAVAILABLE", safetyStatus, idempotencyKey);
        }

        if (!decision.allowedForNextGates()) {
            log.info(
                    "Không gửi SMS do dispatch gate từ chối "
                            + "[IdempotencyKey: {}, Reason: {}]",
                    idempotencyKey, decision.reason());

            return WorkerResult.completed(Map.of(
                    "dispatchDecision", "SUPPRESSED",
                    "blockReason", decision.reason()));
        }

        safetyStatus = checkSafetyOrHold(job, idempotencyKey);
        if (safetyStatus == null || safetyStatus.blocksDispatch()) {
            return safeHold(
                    safetyStatus, "SAFETY_CONTROL_BLOCKED", idempotencyKey);
        }

        int attempt = 4 - job.getRetries();
        if (attempt < 1 || attempt > 4) {
            return safeHoldReason(
                    "INVALID_DISPATCH_ATTEMPT", safetyStatus, idempotencyKey);
        }

        String reservationKey = idempotencyKey + ":attempt:" + attempt;
        if (!reservationKey.matches("[A-Za-z0-9._:-]{1,200}")) {
            return safeHoldReason(
                    "INVALID_QUOTA_RESERVATION_KEY", safetyStatus, idempotencyKey);
        }

        WorkerQuotaClient.ReservationResult reservation;
        try {
            reservation = quotaClient.reserve(
                    reservationKey, requestId, attempt, bank, applicationId);
        } catch (RuntimeException e) {
            log.error("Không thể reserve global SMS quota; không gửi SMS", e);
            return safeHoldReason(
                    "QUOTA_RESERVATION_UNAVAILABLE", safetyStatus, idempotencyKey);
        }

        if (reservation == null
                || !reservation.allowed()
                || !"RESERVED".equals(reservation.status())
                || !reservationKey.equals(reservation.reservationKey())) {
            String reason = reservation == null
                    ? "QUOTA_RESERVATION_INVALID_RESPONSE"
                    : "QUOTA_" + safeReason(reservation.status());

            return safeHoldReason(reason, safetyStatus, idempotencyKey);
        }

        Map<String, Object> inFlight;
        try {
            inFlight = quotaClient.markInFlight(reservationKey);
        } catch (RuntimeException e) {
            log.error(
                    "Không xác nhận được IN_FLIGHT; tuyệt đối không gửi SMS "
                            + "[ReservationKey: {}]",
                    reservationKey, e);
            return safeHoldReason(
                    "QUOTA_IN_FLIGHT_UNCONFIRMED", safetyStatus, idempotencyKey);
        }

        if (!hasStatus(inFlight, "IN_FLIGHT")) {
            return safeHoldReason(
                    "QUOTA_IN_FLIGHT_UNCONFIRMED", safetyStatus, idempotencyKey);
        }

        safetyStatus = checkSafetyOrHold(job, idempotencyKey);
        if (safetyStatus == null || safetyStatus.blocksDispatch()) {
            confirmNotSentBestEffort(reservationKey);
            return safeHold(
                    safetyStatus, "SAFETY_CONTROL_BLOCKED", idempotencyKey);
        }

        Object messageContent = variables.get("messageContent");
        String message = messageContent instanceof String
                ? (String) messageContent : "";

        SmsGatewayClient.GatewayReceipt receipt;
        try {
            receipt = smsGatewayClient.send(
                    requestId, job.getRetries(), message);
        } catch (Exception e) {
            log.error(
                    "Gateway có kết quả không xác định; yêu cầu đối soát "
                            + "[RequestId: {}, ReservationKey: {}]",
                    requestId, reservationKey, e);

            requireReconciliationBestEffort(reservationKey);

            return safeHoldReason(
                    "GATEWAY_RESULT_REQUIRES_RECONCILIATION",
                    safetyStatus,
                    idempotencyKey);
        }

        if (receipt == null) {
            requireReconciliationBestEffort(reservationKey);
            return safeHoldReason(
                    "GATEWAY_EMPTY_RECEIPT_REQUIRES_RECONCILIATION",
                    safetyStatus,
                    idempotencyKey);
        }

        Map<String, Object> consumed;
        try {
            consumed = quotaClient.markConsumed(reservationKey);
        } catch (RuntimeException e) {
            log.error(
                    "Gateway đã phản hồi nhưng không xác nhận được CONSUMED. "
                            + "Không được gửi lại [RequestId: {}]",
                    requestId, e);

            requireReconciliationBestEffort(reservationKey);

            return safeHoldReason(
                    "QUOTA_CONSUMED_UNCONFIRMED",
                    safetyStatus,
                    idempotencyKey);
        }

        if (!hasStatus(consumed, "CONSUMED")) {
            log.error(
                    "Gateway đã phản hồi nhưng quota API trả về trạng thái "
                            + "không phải CONSUMED. Yêu cầu đối soát "
                            + "[RequestId: {}, ReservationKey: {}]",
                    requestId, reservationKey);

            requireReconciliationBestEffort(reservationKey);

            return safeHoldReason(
                    "QUOTA_CONSUMED_UNCONFIRMED",
                    safetyStatus,
                    idempotencyKey);
        }

        log.info(
                "Đã gửi SMS và ghi nhận quota "
                        + "[IdempotencyKey: {}, RequestId: {}, Attempt: {}]",
                idempotencyKey, requestId, attempt);

        Map<String, Object> processVariables = new LinkedHashMap<>();
        processVariables.put("dispatchDecision", "SENT");
        processVariables.put("quotaReservationKey", reservationKey);
        processVariables.put("quotaStatus", "CONSUMED");
        processVariables.put("dispatchAttempt", attempt);
        processVariables.put("gatewayStatus", receipt.status());

        addIfPresent(processVariables, "gatewayMessageId",
                receipt.gatewayMessageId());
        addIfPresent(processVariables, "deliveryStatus",
                receipt.deliveryStatus());
        addIfPresent(processVariables, "sentAt", receipt.sentAt());

        return WorkerResult.completed(processVariables);
    }

    private static String requiredString(
            Map<String, Object> variables, String key) {
        Object value = variables.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                    "Required dispatch variable '" + key + "' is missing or blank");
        }
        return text;
    }

    private SafetyControlClient.SafetyStatus checkSafetyOrHold(
            ActivatedJob job, String idempotencyKey) {
        try {
            return safetyControlClient.getStatus();
        } catch (RuntimeException e) {
            log.error(
                    "Không thể kiểm tra safety controls; chuyển sang Safe Hold "
                            + "[JobKey: {}, IdempotencyKey: {}]",
                    job.getKey(), idempotencyKey, e);
            return null;
        }
    }

    private WorkerResult safeHold(
            SafetyControlClient.SafetyStatus status,
            String fallbackReason,
            String idempotencyKey) {

        String blockReason = status == null
                ? "SAFETY_STATUS_UNAVAILABLE"
                : status.blockReason();

        if (blockReason == null || blockReason.isBlank()) {
            blockReason = fallbackReason;
        }

        return safeHoldReason(blockReason, status, idempotencyKey);
    }

    private WorkerResult safeHoldReason(
            String reason,
            SafetyControlClient.SafetyStatus status,
            String idempotencyKey) {

        Map<String, Object> processVariables = new LinkedHashMap<>();
        processVariables.put("dispatchDecision", "SAFE_HOLD");
        processVariables.put("blockReason", reason);
        processVariables.put("safeHoldTimestamp", Instant.now().toString());
        processVariables.put("resumeRequired", true);
        processVariables.put("safetyStatusAvailable", status != null);

        if (status != null) {
            processVariables.put(
                    "safetyKillSwitchActive", status.killSwitchActive());
            processVariables.put(
                    "safetyQueuePaused", status.queuePaused());
            addIfPresent(
                    processVariables, "safetyLastUpdatedAt",
                    status.lastUpdatedAt());
        }

        log.warn(
                "SMS dispatch được chuyển sang Safe Hold "
                        + "[IdempotencyKey: {}, Reason: {}]",
                idempotencyKey, reason);

        return WorkerResult.safeHold(processVariables);
    }

    private void confirmNotSentBestEffort(String reservationKey) {
        try {
            Map<String, Object> result =
                    quotaClient.confirmNotSent(reservationKey);
            if (!hasStatus(result, "RELEASED")) {
                log.error(
                        "Không xác nhận được RELEASED cho reservation {}",
                        reservationKey);
            }
        } catch (RuntimeException e) {
            log.error(
                    "Không thể xác nhận SMS chưa gửi cho reservation {}",
                    reservationKey, e);
        }
    }

    private void requireReconciliationBestEffort(String reservationKey) {
        try {
            Map<String, Object> result =
                    quotaClient.requireReconciliation(reservationKey);
            if (!hasStatus(result, "RECONCILIATION_REQUIRED")) {
                log.error(
                        "Không xác nhận được RECONCILIATION_REQUIRED "
                                + "cho reservation {}",
                        reservationKey);
            }
        } catch (RuntimeException e) {
            log.error(
                    "Không thể yêu cầu đối soát reservation {}",
                    reservationKey, e);
        }
    }

    private static boolean hasStatus(
            Map<String, Object> response, String expected) {
        return response != null && expected.equals(response.get("status"));
    }

    private static String safeReason(String value) {
        if (value == null || value.isBlank()) {
            return "UNKNOWN";
        }
        return value.replaceAll("[^A-Za-z0-9_-]", "_");
    }

    private static void addIfPresent(
            Map<String, Object> variables,
            String key,
            String value) {
        if (value != null && !value.isBlank()) {
            variables.put(key, value);
        }
    }
}
