package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import java.time.Duration;
import java.util.Map;

import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DispatchSmsWorkerTests {

    @Test
    void redeliveredJobDoesNotSendDuplicateAndChecksSuppressionFirst() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();
        when(store.claim(eq("dispatch-sms-task:req-1"), anyString()))
                .thenReturn(
                        IdempotencyStore.ClaimResult.CLAIMED,
                        IdempotencyStore.ClaimResult.COMPLETED);
        when(store.getCompletionVariables("dispatch-sms-task:req-1"))
                .thenReturn(Map.of("dispatchDecision", "SENT"));
        when(suppressionClient.checkBeforeDispatch(
        "opaque-ref-123", "BANK_A", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(true, "ALLOW_PASS_TO_NEXT_GATES"));
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));
        when(smsGatewayClient.send("req-1", 3, "Reminder"))
                .thenReturn(new SmsGatewayClient.GatewayReceipt(
                        "ADAPTER_SUCCESS", "GW-1", "SENT", "2026-11-21T00:00:00Z"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, suppressionClient, smsGatewayClient, safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        ActivatedJob job = activatedJob();

        worker.handleJob(client, job);
        worker.handleJob(client, job);

        InOrder order = inOrder(suppressionClient, smsGatewayClient);
        order.verify(suppressionClient).checkBeforeDispatch(
        "opaque-ref-123", "BANK_A", "APP-1");
        order.verify(smsGatewayClient).send("req-1", 3, "Reminder");
        verify(safetyControlClient, times(3)).getStatus();
        verify(smsGatewayClient, times(1)).send("req-1", 3, "Reminder");
        verify(client, times(2)).newCompleteCommand(42L);
        verify(client.newCompleteCommand(42L)).variables(Map.of(
                "dispatchDecision", "SENT",
                "gatewayStatus", "ADAPTER_SUCCESS",
                "gatewayMessageId", "GW-1",
                "deliveryStatus", "SENT",
                "sentAt", "2026-11-21T00:00:00Z",
                "quotaReservationKey", "dispatch-sms-task:req-1:attempt:1",
                "quotaStatus", "CONSUMED",
                "dispatchAttempt", 1));
        verify(client.newCompleteCommand(42L)).variables(
                Map.of("dispatchDecision", "SENT"));
    }

    @Test
    void blockedApplicantIsCompletedWithoutSending() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();
        when(store.claim(eq("dispatch-sms-task:req-1"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(suppressionClient.checkBeforeDispatch(
        "opaque-ref-123", "BANK_A", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(false, "BLOCK_CONTROL_HOLDOUT"));
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, suppressionClient, smsGatewayClient, safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(suppressionClient).checkBeforeDispatch(
        "opaque-ref-123", "BANK_A", "APP-1");
        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString());
        verify(store).markCompleted(
                eq("dispatch-sms-task:req-1"), anyString(),
                org.mockito.ArgumentMatchers.anyMap());
    }

    @Test
    void activeKillSwitchRoutesToSafeHoldAndKeepsIdempotencyKeyAvailableForResume() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();
        when(store.claim(eq("dispatch-sms-task:req-1"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(true, true, "operator", "now"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, suppressionClient, smsGatewayClient, safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString());
        verify(suppressionClient, never()).checkBeforeDispatch(
        anyString(), anyString(), anyString());
        verify(store).release(eq("dispatch-sms-task:req-1"), anyString());
        verify(store, never()).markCompleted(
                eq("dispatch-sms-task:req-1"), anyString(),
                org.mockito.ArgumentMatchers.anyMap());
        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                variables -> "SAFE_HOLD".equals(variables.get("dispatchDecision"))
                        && "KILL_SWITCH_ACTIVE".equals(variables.get("blockReason"))
                        && Boolean.TRUE.equals(variables.get("resumeRequired"))));
    }

    @Test
    void safetyApiFailureFailsClosedToSafeHold() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();
        when(store.claim(eq("dispatch-sms-task:req-1"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus()).thenThrow(new IllegalStateException("API unavailable"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, suppressionClient, smsGatewayClient, safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString());
        verify(store).release(eq("dispatch-sms-task:req-1"), anyString());
        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                variables -> "SAFE_HOLD".equals(variables.get("dispatchDecision"))
                        && "SAFETY_STATUS_UNAVAILABLE".equals(variables.get("blockReason"))));
    }

    @Test
    void queuePauseActivatedAfterSuppressionBlocksGatewayRequest() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();
        when(store.claim(eq("dispatch-sms-task:req-1"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(
                        new SafetyControlClient.SafetyStatus(false, false, "operator", "now"),
                        new SafetyControlClient.SafetyStatus(false, true, "operator", "later"));
        when(suppressionClient.checkBeforeDispatch(
        "opaque-ref-123", "BANK_A", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(true, "ALLOW_PASS_TO_NEXT_GATES"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, suppressionClient, smsGatewayClient, safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString());
        verify(store).release(eq("dispatch-sms-task:req-1"), anyString());
        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                variables -> "SAFE_HOLD".equals(variables.get("dispatchDecision"))
                        && "QUEUE_PAUSED".equals(variables.get("blockReason"))));
    }

    @Test
    void unexpectedConsumedStatusRequiresReconciliationAndSafeHolds() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        WorkerQuotaClient quotaClient = mockQuotaClient();

        when(store.claim(eq("dispatch-sms-task:req-1"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);

        when(suppressionClient.checkBeforeDispatch(
                "opaque-ref-123", "BANK_A", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(
                        true, "ALLOW_PASS_TO_NEXT_GATES"));

        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(
                        false, false, "operator", "now"));

        when(smsGatewayClient.send("req-1", 3, "Reminder"))
                .thenReturn(new SmsGatewayClient.GatewayReceipt(
                        "ADAPTER_SUCCESS", "GW-1", "SENT",
                        "2026-11-21T00:00:00Z"));

        when(quotaClient.markConsumed(anyString()))
                .thenReturn(Map.of("status", "IN_FLIGHT"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, suppressionClient, smsGatewayClient,
                safetyControlClient, quotaClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, times(1))
                .send("req-1", 3, "Reminder");

        verify(quotaClient).requireReconciliation(
                "dispatch-sms-task:req-1:attempt:1");

        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                        variables ->
                                "SAFE_HOLD".equals(
                                        variables.get("dispatchDecision"))
                                && "QUOTA_CONSUMED_UNCONFIRMED".equals(
                                        variables.get("blockReason"))));
    }
    private WorkerQuotaClient mockQuotaClient() {
        WorkerQuotaClient quotaClient = mock(WorkerQuotaClient.class);

        when(quotaClient.reserve(anyString(), anyString(), anyInt(), anyString(), anyString()))
                .thenAnswer(invocation -> {
                    String key = invocation.getArgument(0);
                    return new WorkerQuotaClient.ReservationResult(
                            true, "RESERVED", key, Map.of("status", "RESERVED"));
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
        when(job.getType()).thenReturn("dispatch-sms-task");
        when(job.getRetries()).thenReturn(3);
        when(job.getVariablesAsMap()).thenReturn(Map.of(
                "requestId", "req-1",
                "assignment_ref", "opaque-ref-123",
"bank", "BANK_A",
"application_id", "APP-1",
                "messageContent", "Reminder"));
        return job;
    }
}
