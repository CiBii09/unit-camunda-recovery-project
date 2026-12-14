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
    private final CustomerContactClient customerContactClient;

    public DispatchSmsWorker(
            IdempotencyStore idempotencyStore,
            WorkerRetryPolicy retryPolicy,
            DeadLetterClient deadLetterClient,
            SuppressionClient suppressionClient,
            SmsGatewayClient smsGatewayClient,
            CustomerContactClient customerContactClient,
            SafetyControlClient safetyControlClient,
            WorkerQuotaClient quotaClient) {
        super(idempotencyStore, retryPolicy, deadLetterClient);
        this.suppressionClient = suppressionClient;
        this.smsGatewayClient = smsGatewayClient;
        this.customerContactClient = customerContactClient;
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
            String idempotencyKey,
            String claimToken) throws Exception {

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
            log.error("Kh├┤ng thß╗â kiß╗âm tra suppression; kh├┤ng gß╗¡i SMS", e);
            return safeHoldReason(
                    "SUPPRESSION_CHECK_UNAVAILABLE", safetyStatus, idempotencyKey);
        }

        if (decision == null) {
            return safeHoldReason(
                    "SUPPRESSION_DECISION_UNAVAILABLE", safetyStatus, idempotencyKey);
        }

        if (!decision.allowedForNextGates()) {
            log.info(
                    "Kh├┤ng gß╗¡i SMS do dispatch gate tß╗½ chß╗æi "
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

        CustomerContactClient.SmsPayload smsPayload;
        try {
            smsPayload = customerContactClient.getSmsPayload(
                    requiredString(variables, "customerRefId"),
                    requiredString(variables, "applicationId"));
        } catch (Exception e) {
            throw new SafeToRetryException(
                    "Could not retrieve SMS delivery data from backend", e);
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
            log.error("Kh├┤ng thß╗â reserve global SMS quota; kh├┤ng gß╗¡i SMS", e);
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
                    "Kh├┤ng x├íc nhß║¡n ─æ╞░ß╗úc IN_FLIGHT; tuyß╗çt ─æß╗æi kh├┤ng gß╗¡i SMS "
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

        markSideEffectStarted(idempotencyKey, claimToken);

        SmsGatewayClient.GatewayReceipt receipt;
        try {
            receipt = smsGatewayClient.send(
                    requestId,
                    job.getRetries(),
                    smsPayload.phoneNumber(),
                    smsPayload.messageContent());
        } catch (SmsGatewayClient.GatewayException e) {
            if (e.safeToRetry()) {
                confirmNotSentBestEffort(reservationKey);
                throw new SafeToRetryException(
                        "SMS gateway connection failed before sending", e);
            }

            log.error(
                    "Gateway c├│ kß║┐t quß║ú kh├┤ng x├íc ─æß╗ïnh; y├¬u cß║ºu ─æß╗æi so├ít "
                            + "[RequestId: {}, ReservationKey: {}]",
                    requestId, reservationKey, e);

            requireReconciliationBestEffort(reservationKey);

            throw new UncertainSideEffectException(
                    "SMS gateway outcome requires reconciliation", e);
        } catch (Exception e) {
            requireReconciliationBestEffort(reservationKey);
            throw new UncertainSideEffectException(
                    "SMS gateway outcome is uncertain; reconciliation required", e);
        }

        if (receipt == null) {
            requireReconciliationBestEffort(reservationKey);
            throw new UncertainSideEffectException(
                    "SMS gateway returned an empty receipt; reconciliation required",
                    new IllegalStateException("Empty gateway receipt"));
        }

        Map<String, Object> consumed;
        try {
            consumed = quotaClient.markConsumed(reservationKey);
        } catch (RuntimeException e) {
            log.error(
                    "Gateway ─æ├ú phß║ún hß╗ôi nh╞░ng kh├┤ng x├íc nhß║¡n ─æ╞░ß╗úc CONSUMED. "
                            + "Kh├┤ng ─æ╞░ß╗úc gß╗¡i lß║íi [RequestId: {}]",
                    requestId, e);

            requireReconciliationBestEffort(reservationKey);

            return safeHoldReason(
                    "QUOTA_CONSUMED_UNCONFIRMED",
                    safetyStatus,
                    idempotencyKey);
        }

        if (!hasStatus(consumed, "CONSUMED")) {
            log.error(
                    "Gateway ─æ├ú phß║ún hß╗ôi nh╞░ng quota API trß║ú vß╗ü trß║íng th├íi "
                            + "kh├┤ng phß║úi CONSUMED. Y├¬u cß║ºu ─æß╗æi so├ít "
                            + "[RequestId: {}, ReservationKey: {}]",
                    requestId, reservationKey);

            requireReconciliationBestEffort(reservationKey);

            return safeHoldReason(
                    "QUOTA_CONSUMED_UNCONFIRMED",
                    safetyStatus,
                    idempotencyKey);
        }

        log.info(
                "─É├ú gß╗¡i SMS v├á ghi nhß║¡n quota "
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
                    "Kh├┤ng thß╗â kiß╗âm tra safety controls; chuyß╗ân sang Safe Hold "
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
                "SMS dispatch ─æ╞░ß╗úc chuyß╗ân sang Safe Hold "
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
                        "Kh├┤ng x├íc nhß║¡n ─æ╞░ß╗úc RELEASED cho reservation {}",
                        reservationKey);
            }
        } catch (RuntimeException e) {
            log.error(
                    "Kh├┤ng thß╗â x├íc nhß║¡n SMS ch╞░a gß╗¡i cho reservation {}",
                    reservationKey, e);
        }
    }

    private void requireReconciliationBestEffort(String reservationKey) {
        try {
            Map<String, Object> result =
                    quotaClient.requireReconciliation(reservationKey);
            if (!hasStatus(result, "RECONCILIATION_REQUIRED")) {
                log.error(
                        "Kh├┤ng x├íc nhß║¡n ─æ╞░ß╗úc RECONCILIATION_REQUIRED "
                                + "cho reservation {}",
                        reservationKey);
            }
        } catch (RuntimeException e) {
            log.error(
                    "Kh├┤ng thß╗â y├¬u cß║ºu ─æß╗æi so├ít reservation {}",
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
