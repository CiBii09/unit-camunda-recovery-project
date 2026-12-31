package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import lombok.extern.slf4j.Slf4j;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

@Slf4j
public abstract class BaseIdempotentWorker {

    private final IdempotencyStore idempotencyStore;
    private final WorkerRetryPolicy retryPolicy;

    protected BaseIdempotentWorker(
            IdempotencyStore idempotencyStore,
            WorkerRetryPolicy retryPolicy) {
        this.idempotencyStore = idempotencyStore;
        this.retryPolicy = retryPolicy;
    }

    public final void handleJob(JobClient client, ActivatedJob job) {
        long jobKey = job.getKey();
        String idempotencyKey;
        String claimToken = UUID.randomUUID().toString();

        try {
            idempotencyKey = getIdempotencyKey(job);
            if (idempotencyKey == null || idempotencyKey.isBlank() || idempotencyKey.length() > 255) {
                throw new IllegalArgumentException("Idempotency key must contain 1 to 255 characters");
            }

            IdempotencyStore.ClaimResult claim = idempotencyStore.claim(idempotencyKey, claimToken);
            if (claim == IdempotencyStore.ClaimResult.COMPLETED) {
                log.info("Bỏ qua Job đã xử lý [JobKey: {}, IdempotencyKey: {}]", jobKey, idempotencyKey);
                Map<String, Object> completionVariables =
                        idempotencyStore.getCompletionVariables(idempotencyKey);
                try {
                    reportFinalStatus(
                            job, idempotencyKey, mergeVariables(job, completionVariables));
                } catch (Exception e) {
                    log.error("Không thể đồng bộ trạng thái Backend cho Job đã hoàn tất "
                                    + "[JobKey: {}, IdempotencyKey: {}, ErrorType: {}]",
                            jobKey, idempotencyKey, e.getClass().getSimpleName());
                    failJob(client, job, safeErrorMessage(e), true);
                    return;
                }
                completeJob(client, jobKey, completionVariables);
                return;
            }
            if (claim == IdempotencyStore.ClaimResult.IN_PROGRESS) {
                log.info("Job cùng idempotency key đang được xử lý [IdempotencyKey: {}]",
                        idempotencyKey);
                failJob(client, job,
                        "An operation with this idempotency key is already in progress", true);
                return;
            }
        } catch (Exception e) {
            log.error("Không thể nhận quyền xử lý Job [JobKey: {}, ErrorType: {}]",
                    jobKey, e.getClass().getSimpleName());
            failJob(client, job, safeErrorMessage(e), !(e instanceof IllegalArgumentException));
            return;
        }

        WorkerResult result;
        try {
            result = executeBusinessLogic(client, job, idempotencyKey, claimToken);
            if (result == null) {
                throw new IllegalStateException("Worker returned no processing result");
            }
        } catch (SafeToRetryException e) {
            log.error("Có thể retry an toàn trước khi xác nhận Job [JobKey: {}, IdempotencyKey: {}]",
                    jobKey, idempotencyKey);
            try {
                idempotencyStore.release(idempotencyKey, claimToken);
            } catch (Exception releaseError) {
                log.error("Không thể nhả claim idempotency trước retry "
                        + "[JobKey: {}, IdempotencyKey: {}, ErrorType: {}]",
                        jobKey, idempotencyKey, releaseError.getClass().getSimpleName());
            }
            failJob(client, job, e.getMessage(), true, e.retryBackoff());
            return;
        } catch (UncertainSideEffectException e) {
            log.error("Tác động bên ngoài chưa xác định; giữ claim để tránh gửi trùng "
                    + "[JobKey: {}, IdempotencyKey: {}]", jobKey, idempotencyKey);
            boolean incidentCreated = failJob(client, job, e.getMessage(), true);
            if (incidentCreated && retryPolicy.retriesAfterFailure(job.getRetries()) == 0) {
                try {
                    idempotencyStore.release(idempotencyKey, claimToken);
                } catch (Exception releaseError) {
                    log.error("Không thể nhả claim khi chuyển job thành Incident "
                                    + "[JobKey: {}, IdempotencyKey: {}, ErrorType: {}]",
                            jobKey, idempotencyKey, releaseError.getClass().getSimpleName());
                }
            }
            return;
        } catch (Exception e) {
            log.error("Lỗi nghiệp vụ khi xử lý Job [JobKey: {}, IdempotencyKey: {}]",
                    jobKey, idempotencyKey);
            failJob(client, job, safeErrorMessage(e), false);
            return;
        }

        try {
            idempotencyStore.markCompleted(
                    idempotencyKey, claimToken, result.processVariables());
        } catch (Exception e) {
            log.error("Nghiệp vụ đã chạy nhưng không lưu được trạng thái idempotency "
                    + "[JobKey: {}, IdempotencyKey: {}, ErrorType: {}]",
                    jobKey, idempotencyKey, e.getClass().getSimpleName());
            failJob(client, job, safeErrorMessage(e), true);
            return;
        }

        try {
            reportFinalStatus(job, idempotencyKey, mergeVariables(job, result.processVariables()));
        } catch (Exception e) {
            log.error("Không thể đồng bộ trạng thái Backend [JobKey: {}, IdempotencyKey: {}, ErrorType: {}]",
                    jobKey, idempotencyKey, e.getClass().getSimpleName());
            failJob(client, job, safeErrorMessage(e), true);
            return;
        }

        completeJob(client, jobKey, result.processVariables());
    }

    protected String getIdempotencyKey(ActivatedJob job) {
        Object attemptNumber = job.getVariablesAsMap().get("attemptNumber");
        if (!(attemptNumber instanceof Number)) {
            throw new IllegalArgumentException("Required numeric variable 'attemptNumber' is missing");
        }
        String taskType = job.getType();
        if (taskType == null || taskType.isBlank()) {
            throw new IllegalArgumentException("Zeebe job task type is missing");
        }
        long processInstanceKey = job.getProcessInstanceKey();
        long attempt = ((Number) attemptNumber).longValue();
        if (processInstanceKey <= 0 || attempt < 0) {
            throw new IllegalArgumentException("Process instance key and attempt number must be valid");
        }
        return processInstanceKey + ":" + taskType + ":" + attempt;
    }

    protected final void markSideEffectStarted(String idempotencyKey, String claimToken) {
        idempotencyStore.markSideEffectStarted(idempotencyKey, claimToken);
    }

    private void completeJob(JobClient client, long jobKey, Map<String, Object> variables) {
        try {
            var command = client.newCompleteCommand(jobKey);
            if (variables.isEmpty()) {
                command.send().join();
            } else {
                command.variables(variables).send().join();
            }
            log.info("Hoàn thành Job [JobKey: {}]", jobKey);
        } catch (Exception e) {
            log.error("Không thể gửi lệnh Complete tới Zeebe [JobKey: {}]. Job sẽ được xử lý lại an toàn.",
                    jobKey);
        }
    }

    private boolean failJob(JobClient client, ActivatedJob job, String message, boolean retryable) {
        return failJob(client, job, message, retryable, null);
    }

    private boolean failJob(
            JobClient client,
            ActivatedJob job,
            String message,
            boolean retryable,
            Duration retryBackoff) {
        int retries = retryable ? retryPolicy.retriesAfterFailure(job.getRetries()) : 0;
        Duration backoff = retryBackoff == null
                ? retryPolicy.backoffFor(job.getRetries())
                : retryBackoff;
        String errorMessage = message == null || message.isBlank()
                ? "Worker could not process the job"
                : message;

        if (retries > 0) {
            log.warn("Failing Job with retries remaining [JobKey: {}, Type: {}, Retries: {}, Backoff: {}]",
                    job.getKey(), job.getType(), retries, backoff);
        } else {
            log.error("Retries exhausted; Zeebe will create an incident [JobKey: {}, Type: {}, Error: {}]",
                    job.getKey(), job.getType(), errorMessage);
        }

        try {
            var command = client.newFailCommand(job.getKey())
                    .retries(retries)
                    .errorMessage(errorMessage);
            if (retries > 0) {
                command.retryBackoff(backoff);
            }
            command.send().join();
            if (retries == 0) {
                try {
                    reportIncidentStatus(
                            job,
                            getIdempotencyKey(job),
                            "FAILED",
                            errorMessage,
                            job.getVariablesAsMap());
                } catch (Exception e) {
                    log.error("Không thể đồng bộ trạng thái Incident với Backend "
                                    + "[JobKey: {}, ErrorType: {}]",
                            job.getKey(), e.getClass().getSimpleName());
                }
            }
            return true;
        } catch (Exception e) {
            log.error("Không thể gửi lệnh Fail tới Zeebe [JobKey: {}, ErrorType: {}]",
                    job.getKey(), e.getClass().getSimpleName());
            return false;
        }
    }

    private static String safeErrorMessage(Exception error) {
        return "Worker failure (" + error.getClass().getSimpleName() + ")";
    }

    private static Map<String, Object> mergeVariables(
            ActivatedJob job, Map<String, Object> completionVariables) {
        Map<String, Object> jobVariables = job.getVariablesAsMap();
        Map<String, Object> variables = new LinkedHashMap<>(
                jobVariables == null ? Map.of() : jobVariables);
        variables.putAll(completionVariables);
        return variables;
    }

    protected void reportFinalStatus(
            ActivatedJob job, String idempotencyKey, Map<String, Object> variables)
            throws Exception {
    }

    protected void reportIncidentStatus(
            ActivatedJob job,
            String idempotencyKey,
            String status,
            String reason,
            Map<String, Object> variables) throws Exception {
    }

    protected abstract WorkerResult executeBusinessLogic(
            JobClient client, ActivatedJob job, String idempotencyKey, String claimToken) throws Exception;

    protected static class SafeToRetryException extends Exception {

        private final Duration retryBackoff;

        protected SafeToRetryException(String message, Exception cause) {
            this(message, cause, null);
        }

        protected SafeToRetryException(
                String message, Exception cause, Duration retryBackoff) {
            super(message, cause);
            this.retryBackoff = retryBackoff;
        }

        private Duration retryBackoff() {
            return retryBackoff;
        }
    }

    protected static class UncertainSideEffectException extends Exception {

        protected UncertainSideEffectException(String message, Exception cause) {
            super(message, cause);
        }
    }
}
