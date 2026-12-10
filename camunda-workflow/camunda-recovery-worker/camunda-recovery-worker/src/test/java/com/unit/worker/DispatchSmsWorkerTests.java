package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import java.time.Duration;
import java.util.Map;

import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.ArgumentMatchers.any;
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
    void permanentDataErrorRoutesToStaffQueueWithoutRetrying() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));
        when(deadLetterClient.createTask(any(ActivatedJob.class)))
                .thenReturn(Map.of(
                        "status", "DEAD_LETTER"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        ActivatedJob job = activatedJob();
        when(job.getVariablesAsMap()).thenReturn(Map.of("attemptNumber", 0));

        worker.handleJob(client, job);

        verify(deadLetterClient).createTask(job);
        verify(client, never()).newFailCommand(job.getKey());
        verify(client.newCompleteCommand(job.getKey())).variables(Map.of("status", "DEAD_LETTER"));
        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString(), anyString());
    }

    @Test
    void redeliveredJobDoesNotSendDuplicateAndChecksSuppressionFirst() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(
                        IdempotencyStore.ClaimResult.CLAIMED,
                        IdempotencyStore.ClaimResult.COMPLETED);
        when(store.getCompletionVariables("700:dispatch_sms:0"))
                .thenReturn(Map.of("status", "SENT"));
        when(suppressionClient.checkBeforeSend("CREF-1", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(true, "ALLOW_PASS_TO_NEXT_GATES"));
        when(customerContactClient.getSmsPayload("CREF-1", "APP-1"))
                .thenReturn(new CustomerContactClient.SmsPayload("+15550000000", "Reminder"));
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));
        when(smsGatewayClient.send("700:dispatch_sms:0", 3, "+15550000000", "Reminder"))
                .thenReturn(new SmsGatewayClient.GatewayReceipt(
                        "ADAPTER_SUCCESS", "GW-1", "SENT", "2026-11-21T00:00:00Z"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        ActivatedJob job = activatedJob();
        ActivatedJob redelivery = activatedJob();
        when(redelivery.getKey()).thenReturn(43L);

        worker.handleJob(client, job);
        worker.handleJob(client, redelivery);

        InOrder order = inOrder(suppressionClient, smsGatewayClient);
        order.verify(suppressionClient).checkBeforeSend("CREF-1", "APP-1");
        order.verify(smsGatewayClient).send("700:dispatch_sms:0", 3, "+15550000000", "Reminder");
        verify(safetyControlClient, times(2)).getStatus();
        verify(customerContactClient, times(1)).getSmsPayload("CREF-1", "APP-1");
        verify(smsGatewayClient, times(1)).send(
                "700:dispatch_sms:0", 3, "+15550000000", "Reminder");
        verify(store).markSideEffectStarted(eq("700:dispatch_sms:0"), anyString());
        verify(client).newCompleteCommand(42L);
        verify(client).newCompleteCommand(43L);
        verify(client.newCompleteCommand(42L), times(1))
                .variables(Map.of("status", "SENT"));
        verify(client.newCompleteCommand(43L), times(1))
                .variables(Map.of("status", "SENT"));
    }

    @Test
    void blockedApplicantIsCompletedWithoutSending() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(suppressionClient.checkBeforeSend("CREF-1", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(false, "BLOCK_CONTROL_HOLDOUT"));
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(suppressionClient).checkBeforeSend("CREF-1", "APP-1");
        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString(), anyString());
        verify(client.newCompleteCommand(42L)).variables(Map.of("status", "SUPPRESSED"));
    }

    @Test
    void activeKillSwitchRoutesToSafeHoldAndKeepsIdempotencyKeyAvailableForResume() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(true, true, "operator", "now"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString(), anyString());
        verify(suppressionClient, never()).checkBeforeSend(anyString(), anyString());
        verify(store).release(eq("700:dispatch_sms:0"), anyString());
        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                variables -> "SAFE_HOLD".equals(variables.get("status"))));
    }

    @Test
    void safetyApiFailureFailsClosedToSafeHold() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus()).thenThrow(new IllegalStateException("API unavailable"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString(), anyString());
        verify(store).release(eq("700:dispatch_sms:0"), anyString());
        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                variables -> "SAFE_HOLD".equals(variables.get("status"))));
    }

    @Test
    void queuePauseActivatedAfterSuppressionBlocksGatewayRequest() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(
                        new SafetyControlClient.SafetyStatus(false, false, "operator", "now"),
                        new SafetyControlClient.SafetyStatus(false, true, "operator", "later"));
        when(suppressionClient.checkBeforeSend("CREF-1", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(true, "ALLOW_PASS_TO_NEXT_GATES"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString(), anyString());
        verify(store).release(eq("700:dispatch_sms:0"), anyString());
        verify(client.newCompleteCommand(42L)).variables(
                org.mockito.ArgumentMatchers.<Map<String, Object>>argThat(
                variables -> "SAFE_HOLD".equals(variables.get("status"))));
    }

    @Test
    void backendLookupFailureReleasesClaimBeforeGatewaySideEffect() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));
        when(suppressionClient.checkBeforeSend("CREF-1", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(true, "ALLOW_PASS_TO_NEXT_GATES"));
        when(customerContactClient.getSmsPayload("CREF-1", "APP-1"))
                .thenThrow(new IllegalStateException("Backend unavailable"));

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());

        verify(store).release(eq("700:dispatch_sms:0"), anyString());
        verify(store, never()).markSideEffectStarted(anyString(), anyString());
        verify(smsGatewayClient, never()).send(anyString(), anyInt(), anyString(), anyString());
        verify(client).newFailCommand(42L);
    }

    @Test
    void uncertainGatewayTimeoutRetainsClaimAndPreventsRedeliveryFromSendingAgain() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        SuppressionClient suppressionClient = mock(SuppressionClient.class);
        SmsGatewayClient smsGatewayClient = mock(SmsGatewayClient.class);
        CustomerContactClient customerContactClient = mock(CustomerContactClient.class);
        SafetyControlClient safetyControlClient = mock(SafetyControlClient.class);
        when(store.claim(eq("700:dispatch_sms:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED, IdempotencyStore.ClaimResult.IN_PROGRESS);
        when(safetyControlClient.getStatus())
                .thenReturn(new SafetyControlClient.SafetyStatus(false, false, "operator", "now"));
        when(suppressionClient.checkBeforeSend("CREF-1", "APP-1"))
                .thenReturn(new SuppressionClient.Decision(true, "ALLOW_PASS_TO_NEXT_GATES"));
        when(customerContactClient.getSmsPayload("CREF-1", "APP-1"))
                .thenReturn(new CustomerContactClient.SmsPayload("+15550000000", "Reminder"));
        org.mockito.Mockito.doThrow(new IllegalStateException("Gateway timed out"))
                .when(smsGatewayClient)
                .send("700:dispatch_sms:0", 3, "+15550000000", "Reminder");

        DispatchSmsWorker worker = new DispatchSmsWorker(
                store, retryPolicy, deadLetterClient, suppressionClient, smsGatewayClient,
                customerContactClient, safetyControlClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);

        worker.handleJob(client, activatedJob());
        ActivatedJob redelivery = activatedJob();
        when(redelivery.getKey()).thenReturn(43L);
        worker.handleJob(client, redelivery);

        verify(store).markSideEffectStarted(eq("700:dispatch_sms:0"), anyString());
        verify(store, never()).release(eq("700:dispatch_sms:0"), anyString());
        verify(smsGatewayClient, times(1))
                .send("700:dispatch_sms:0", 3, "+15550000000", "Reminder");
        verify(client).newFailCommand(42L);
        verify(client).newFailCommand(43L);
    }

    private ActivatedJob activatedJob() {
        ActivatedJob job = mock(ActivatedJob.class);
        when(job.getKey()).thenReturn(42L);
        when(job.getType()).thenReturn("dispatch-sms-task");
        when(job.getRetries()).thenReturn(3);
        when(job.getProcessInstanceKey()).thenReturn(700L);
        when(job.getElementId()).thenReturn("dispatch_sms");
        when(job.getVariablesAsMap()).thenReturn(Map.of(
                "customerRefId", "CREF-1",
                "applicationId", "APP-1",
                "attemptNumber", 0));
        return job;
    }
}
