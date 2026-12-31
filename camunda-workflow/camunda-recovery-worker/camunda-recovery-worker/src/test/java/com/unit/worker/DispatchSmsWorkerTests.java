package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import java.time.Duration;
import java.util.Map;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DispatchSmsWorkerTests {

    private static final String IDEMPOTENCY_KEY = "700:dispatch-sms-task:0";
    private static final String RESERVATION_KEY =
            "700:dispatch-sms-task:0:attempt:1";

    @Test
    void redeliveredJobDoesNotSendDuplicateAndChecksSuppressionFirst() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(
                        IdempotencyStore.ClaimResult.CLAIMED,
                        IdempotencyStore.ClaimResult.COMPLETED);
        when(store.getCompletionVariables(IDEMPOTENCY_KEY))
                .thenReturn(Map.of("status", "SENT"));

        allowSuppression(suppressionClient);
        allowSafety(safetyControlClient);
        allowCustomerPayload(customerContactClient);

        when(smsGatewayClient.send(
                IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                "+15550000000", "Reminder"))
                .thenReturn(receipt());

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        ActivatedJob job = activatedJob();

        worker.handleJob(client, job);
        worker.handleJob(client, job);

        InOrder order = inOrder(suppressionClient, smsGatewayClient);
        order.verify(suppressionClient, times(2)).checkBeforeDispatch(
                "opaque-ref-123", "BANK_A", "APP-1");
        order.verify(smsGatewayClient).send(
                IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                "+15550000000", "Reminder");

        verify(smsGatewayClient, times(1)).send(
                IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                "+15550000000", "Reminder");
        verify(customerContactClient, times(1))
                .getSmsPayload("CREF-1", "APP-1");
        verify(quotaClient).reserve(
                RESERVATION_KEY, IDEMPOTENCY_KEY, 1, "BANK_A", "APP-1");
        verify(store).markSideEffectStarted(
                eq(IDEMPOTENCY_KEY), anyString());
        verify(store, times(2)).claim(eq(IDEMPOTENCY_KEY), anyString());
        verify(store).markCompleted(
                eq(IDEMPOTENCY_KEY),
                anyString(),
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables -> "SENT".equals(variables.get("status"))));
        verify(client, times(2)).newCompleteCommand(42L);
    }

    @Test
    void blockedApplicantIsCompletedWithoutSending() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        allowSafety(safetyControlClient);

        when(suppressionClient.checkBeforeDispatch(
                "opaque-ref-123", "BANK_A", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(
                        false, "BLOCK_CONTROL_HOLDOUT"));

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(suppressionClient).checkBeforeDispatch(
                "opaque-ref-123", "BANK_A", "APP-1");
        verify(smsGatewayClient, never()).send(
                anyString(), anyString(), anyLong(), anyInt(), anyInt(),
                anyString(), anyString());
        verify(customerContactClient, never())
                .getSmsPayload(anyString(), anyString());
        verify(quotaClient, never()).reserve(
                anyString(), anyString(), anyInt(), anyString(), anyString());
        verify(store).markCompleted(
                eq(IDEMPOTENCY_KEY), anyString(),
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables -> "SUPPRESSED".equals(variables.get("status"))));
    }

    @Test
    void optOutDetectedAtFinalGateReleasesQuotaWithoutSending() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                        .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(suppressionClient.checkBeforeDispatch(
                        "opaque-ref-123", "BANK_A", "APP-1"))
                        .thenReturn(
                                new SuppressionClient.Decision(
                                        true, "ALLOW_PASS_TO_NEXT_GATES"),
                                new SuppressionClient.Decision(
                                        false, "BLOCK_SUPPRESSED:OPT_OUT"));
        allowSafety(safetyControlClient);
        allowCustomerPayload(customerContactClient);

        DispatchSmsWorker worker = worker(
                        store, retryPolicy, suppressionClient,
                        smsGatewayClient, customerContactClient,
                        safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(suppressionClient, times(2)).checkBeforeDispatch(
                        "opaque-ref-123", "BANK_A", "APP-1");
        verify(quotaClient).confirmNotSent(RESERVATION_KEY);
        verify(store, never()).markSideEffectStarted(
                        eq(IDEMPOTENCY_KEY), anyString());
        verify(smsGatewayClient, never()).send(
                        anyString(), anyString(), anyLong(), anyInt(), anyInt(),
                        anyString(), anyString());
        verify(store).markCompleted(
                        eq(IDEMPOTENCY_KEY), anyString(),
                        org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                                variables -> "SUPPRESSED".equals(variables.get("status"))));
    }

    @Test
    void activeKillSwitchCompletesSafeHoldIdempotently() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(
                        true, true, "operator", "now"));

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(
                anyString(), anyString(), anyLong(), anyInt(), anyInt(),
                anyString(), anyString());
        verify(suppressionClient, never()).checkBeforeDispatch(
                anyString(), anyString(), anyString());
        verify(store).markCompleted(
                eq(IDEMPOTENCY_KEY), anyString(),
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables -> "SAFE_HOLD".equals(variables.get("status"))));

        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables ->
                                "SAFE_HOLD".equals(
                                        variables.get("status"))
                                && "KILL_SWITCH_ACTIVE".equals(
                                        variables.get("blockReason"))
                                && Boolean.TRUE.equals(
                                        variables.get("resumeRequired"))));
    }

    @Test
    void safetyApiFailureFailsClosedToSafeHold() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenThrow(new IllegalStateException("API unavailable"));

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(
                anyString(), anyString(), anyLong(), anyInt(), anyInt(),
                anyString(), anyString());
        verify(store).markCompleted(
                eq(IDEMPOTENCY_KEY), anyString(),
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables -> "SAFE_HOLD".equals(variables.get("status"))));

        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables ->
                                "SAFE_HOLD".equals(
                                        variables.get("status"))
                                && "SAFETY_STATUS_UNAVAILABLE".equals(
                                        variables.get("blockReason"))));
    }

    @Test
    void queuePauseActivatedAfterSuppressionBlocksGatewayRequest() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(
                        new SafetyControlClient.SafetyStatus(
                                false, false, "operator", "now"),
                        new SafetyControlClient.SafetyStatus(
                                false, true, "operator", "later"));

        allowSuppression(suppressionClient);

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(
                anyString(), anyString(), anyLong(), anyInt(), anyInt(),
                anyString(), anyString());
        verify(store).markCompleted(
                eq(IDEMPOTENCY_KEY), anyString(),
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables -> "SAFE_HOLD".equals(variables.get("status"))));

        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables ->
                                "SAFE_HOLD".equals(
                                        variables.get("status"))
                                && "QUEUE_PAUSED".equals(
                                        variables.get("blockReason"))));
    }

    @Test
    void unexpectedConsumedStatusRequiresReconciliationAndSafeHolds() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        allowSuppression(suppressionClient);
        allowSafety(safetyControlClient);
        allowCustomerPayload(customerContactClient);

        when(smsGatewayClient.send(
                IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                "+15550000000", "Reminder"))
                .thenReturn(receipt());
        when(quotaClient.markConsumed(anyString()))
                .thenReturn(Map.of("status", "IN_FLIGHT"));

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, times(1)).send(
                IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                "+15550000000", "Reminder");
        verify(quotaClient).requireReconciliation(RESERVATION_KEY);
        verify(store).markCompleted(
                eq(IDEMPOTENCY_KEY), anyString(),
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables -> "SAFE_HOLD".equals(variables.get("status"))));

        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables ->
                                "SAFE_HOLD".equals(
                                        variables.get("status"))
                                && "QUOTA_CONSUMED_UNCONFIRMED".equals(
                                        variables.get("blockReason"))));
    }

    @Test
    void backendLookupFailureReleasesClaimBeforeGatewaySideEffect() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        allowSuppression(suppressionClient);
        allowSafety(safetyControlClient);
        when(customerContactClient.getSmsPayload("CREF-1", "APP-1"))
                .thenThrow(new IllegalStateException("Backend unavailable"));

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        verify(store).release(eq(IDEMPOTENCY_KEY), anyString());
        verify(store, never()).markSideEffectStarted(
                anyString(), anyString());
        verify(smsGatewayClient, never()).send(
                anyString(), anyString(), anyLong(), anyInt(), anyInt(),
                anyString(), anyString());
        verify(client).newFailCommand(42L);
    }

    @Test
    void uncertainGatewayFailureRetainsClaimAndPreventsDuplicateRedelivery() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(
                        IdempotencyStore.ClaimResult.CLAIMED,
                        IdempotencyStore.ClaimResult.IN_PROGRESS);
        allowSuppression(suppressionClient);
        allowSafety(safetyControlClient);
        allowCustomerPayload(customerContactClient);

        org.mockito.Mockito.doThrow(
                new IllegalStateException("Gateway timed out"))
                .when(smsGatewayClient)
                .send(IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                        "+15550000000", "Reminder");

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);

        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        worker.handleJob(client, activatedJob());

        ActivatedJob redelivery = activatedJob();
        when(redelivery.getKey()).thenReturn(43L);
        worker.handleJob(client, redelivery);

        verify(store).markSideEffectStarted(
                eq(IDEMPOTENCY_KEY), anyString());
        verify(store, never()).release(
                eq(IDEMPOTENCY_KEY), anyString());
        verify(smsGatewayClient, times(1)).send(
                IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                "+15550000000", "Reminder");
        verify(client).newFailCommand(42L);
        verify(client).newFailCommand(43L);
    }

    @Test
    void confirmedUnprocessedGatewayFailureReleasesQuotaAndUsesRetryAfter() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = retryPolicy();
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq(IDEMPOTENCY_KEY), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        allowSuppression(suppressionClient);
        allowSafety(safetyControlClient);
        allowCustomerPayload(customerContactClient);
        org.mockito.Mockito.doThrow(new SmsGatewayClient.GatewayException(
                "SMS gateway unavailable before processing",
                null,
                true,
                Duration.ofSeconds(17)))
                .when(smsGatewayClient)
                .send(IDEMPOTENCY_KEY, "APP-1", 700L, 0, 3,
                        "+15550000000", "Reminder");

        DispatchSmsWorker worker = worker(
                store, retryPolicy, suppressionClient,
                smsGatewayClient, customerContactClient,
                safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(quotaClient).confirmNotSent(RESERVATION_KEY);
        verify(store).release(eq(IDEMPOTENCY_KEY), anyString());
        verify(client.newFailCommand(42L)
                .retries(2)
                .errorMessage("SMS gateway rejected the request before sending"))
                .retryBackoff(Duration.ofSeconds(17));
    }

    private DispatchSmsWorker worker(
            IdempotencyStore store,
            WorkerRetryPolicy retryPolicy,
            SuppressionClient suppressionClient,
            SmsGatewayClient smsGatewayClient,
            CustomerContactClient customerContactClient,
            SafetyControlClient safetyControlClient,
            WorkerQuotaClient quotaClient) {

        return new DispatchSmsWorker(
                store,
                retryPolicy,
                suppressionClient,
                smsGatewayClient,
                customerContactClient,
                safetyControlClient,
                quotaClient);
    }

    private WorkerRetryPolicy retryPolicy() {
        return new WorkerRetryPolicy(
                3, Duration.ofSeconds(5), Duration.ofSeconds(30));
    }

    private void allowSuppression(SuppressionClient client) {
        when(client.checkBeforeDispatch(
                "opaque-ref-123", "BANK_A", "APP-1"))
                .thenAnswer(invocation -> new SuppressionClient.Decision(
                        true, "ALLOW_PASS_TO_NEXT_GATES"));
    }

    private void allowSafety(SafetyControlClient client) {
        when(client.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(
                        false, false, "operator", "now"));
    }

    private void allowCustomerPayload(CustomerContactClient client) {
        when(client.getSmsPayload("CREF-1", "APP-1"))
                .thenReturn(new CustomerContactClient.SmsPayload(
                        "+15550000000", "Reminder"));
    }

    private SmsGatewayClient.GatewayReceipt receipt() {
        return new SmsGatewayClient.GatewayReceipt(
                "ADAPTER_SUCCESS",
                "GW-1",
                "SENT",
                "2026-11-21T00:00:00Z");
    }

    private WorkerQuotaClient mockQuotaClient() {
        WorkerQuotaClient quotaClient = mock(WorkerQuotaClient.class);

        when(quotaClient.reserve(
                anyString(), anyString(), anyInt(), anyString(), anyString()))
                .thenAnswer(invocation -> {
                    String key = invocation.getArgument(0);
                    return new WorkerQuotaClient.ReservationResult(
                            true,
                            "RESERVED",
                            key,
                            Map.of("status", "RESERVED"));
                });

        when(quotaClient.markInFlight(anyString()))
                .thenReturn(Map.of("status", "IN_FLIGHT"));
        when(quotaClient.markConsumed(anyString()))
                .thenReturn(Map.of("status", "CONSUMED"));
        when(quotaClient.requireReconciliation(anyString()))
                .thenReturn(Map.of("status", "RECONCILIATION_REQUIRED"));
        when(quotaClient.confirmNotSent(anyString()))
                .thenReturn(Map.of("status", "RELEASED"));

        return quotaClient;
    }

    private ActivatedJob activatedJob() {
        ActivatedJob job = mock(ActivatedJob.class);
        when(job.getKey()).thenReturn(42L);
        when(job.getProcessInstanceKey()).thenReturn(700L);
        when(job.getType()).thenReturn("dispatch-sms-task");
        when(job.getRetries()).thenReturn(3);
        when(job.getVariablesAsMap()).thenReturn(Map.of(
                "attemptNumber", 0,
                "assignment_ref", "opaque-ref-123",
                "bank", "BANK_A",
                "customerRefId", "CREF-1",
                "applicationId", "APP-1"));
        return job;
    }
}