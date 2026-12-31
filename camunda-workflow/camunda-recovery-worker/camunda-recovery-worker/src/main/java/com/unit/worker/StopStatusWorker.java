package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import io.camunda.zeebe.spring.client.annotation.ZeebeWorker;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClientException;

import java.util.Map;

@Component
public class StopStatusWorker extends BaseIdempotentWorker {

    private final CamundaStatusSyncClient statusSyncClient;

    @Autowired
    public StopStatusWorker(
            IdempotencyStore idempotencyStore,
            WorkerRetryPolicy retryPolicy,
            CamundaStatusSyncClient statusSyncClient) {
        super(idempotencyStore, retryPolicy);
        this.statusSyncClient = statusSyncClient;
    }

    @ZeebeWorker(
            type = "report-stop-status-task",
            autoComplete = false,
            timeout = 30_000,
            requestTimeout = 15,
            maxJobsActive = 5,
            pollInterval = 1_000)
    public void worker(JobClient client, ActivatedJob job) {
        handleJob(client, job);
    }

    @Override
    protected WorkerResult executeBusinessLogic(
            JobClient client,
            ActivatedJob job,
            String idempotencyKey,
            String claimToken) throws Exception {
        Map<String, Object> variables = job.getVariablesAsMap();
        String applicationId = requiredString(variables, "applicationId");
        String stopEventId = requiredString(variables, "stopEventId");

        try {
            statusSyncClient.reportStopped(job, applicationId, stopEventId);
        } catch (RestClientException e) {
            throw new SafeToRetryException(
                    "Could not synchronize stopped process status with Backend", e);
        }
        return WorkerResult.completed();
    }

    private static String requiredString(Map<String, Object> variables, String key) {
        Object value = variables.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                    "Required stop status variable '" + key + "' is missing or blank");
        }
        return text;
    }
}
