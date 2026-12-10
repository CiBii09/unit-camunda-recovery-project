package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.Map;

import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class IncrementAttemptWorkerTests {

    @Test
    void incrementsOnlyTheOpaqueAttemptNumber() {
        IdempotencyStore store = mock(IdempotencyStore.class);
        WorkerRetryPolicy retryPolicy = new WorkerRetryPolicy(
                3, Duration.ofSeconds(2), Duration.ofSeconds(30));
        DeadLetterClient deadLetterClient = mock(DeadLetterClient.class);
        when(store.claim(eq("700:increment_attempt:0"), anyString()))
                .thenReturn(IdempotencyStore.ClaimResult.CLAIMED);

        IncrementAttemptWorker worker = new IncrementAttemptWorker(store, retryPolicy, deadLetterClient);
        JobClient client = mock(JobClient.class, RETURNS_DEEP_STUBS);
        ActivatedJob job = mock(ActivatedJob.class);
        when(job.getKey()).thenReturn(51L);
        when(job.getProcessInstanceKey()).thenReturn(700L);
        when(job.getElementId()).thenReturn("increment_attempt");
        when(job.getType()).thenReturn("increment-attempt-task");
        when(job.getRetries()).thenReturn(3);
        when(job.getVariablesAsMap()).thenReturn(Map.of("attemptNumber", 0));

        worker.handleJob(client, job);

        verify(store).markCompleted(
                eq("700:increment_attempt:0"),
                anyString(),
                eq(Map.of("attemptNumber", 1L)));
        verify(client.newCompleteCommand(51L)).variables(Map.of("attemptNumber", 1L));
    }
}
