package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import io.camunda.zeebe.spring.client.annotation.ZeebeWorker;
import org.springframework.stereotype.Component;

import java.util.Map;

@Component
public class IncrementAttemptWorker extends BaseIdempotentWorker {

    public IncrementAttemptWorker(
            IdempotencyStore idempotencyStore,
            WorkerRetryPolicy retryPolicy,
            DeadLetterClient deadLetterClient) {
        super(idempotencyStore, retryPolicy, deadLetterClient);
    }

    @ZeebeWorker(
            type = "increment-attempt-task",
            autoComplete = false,
            timeout = 300_000,
            requestTimeout = 15,
            maxJobsActive = 5,
            pollInterval = 1_000)
    public void worker(JobClient client, ActivatedJob job) {
        handleJob(client, job);
    }

    @Override
    protected WorkerResult executeBusinessLogic(
            JobClient client, ActivatedJob job, String idempotencyKey, String claimToken) {
        Object value = job.getVariablesAsMap().get("attemptNumber");
        if (!(value instanceof Number)) {
            throw new IllegalArgumentException("Required numeric variable 'attemptNumber' is missing");
        }
        long attemptNumber = ((Number) value).longValue();
        if (attemptNumber < 0 || attemptNumber == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Variable 'attemptNumber' is outside the supported range");
        }
        return WorkerResult.completed(Map.of("attemptNumber", attemptNumber + 1));
    }
}
