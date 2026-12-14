package com.unit.worker;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.http.HttpMethod.POST;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class WorkerQuotaClientTests {

    private static final String BASE_URL = "http://localhost:8000";
    private static final String API_KEY = "test-worker-api-key-123456789";

    private record Fixture(
            WorkerQuotaClient client,
            MockRestServiceServer server) {}

    private Fixture fixture() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        WorkerQuotaClient client =
                new WorkerQuotaClient(builder, BASE_URL, API_KEY);

        return new Fixture(client, server);
    }

    @Test
    void reserveSendsCorrectJsonAndApiKey() {
        Fixture f = fixture();

        f.server().expect(requestTo(BASE_URL + "/api/v1/worker/quota/reserve"))
                .andExpect(method(POST))
                .andExpect(header("X-Worker-API-Key", API_KEY))
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(content().json(
                        "{\"reservation_key\":\"key-1\","
                        + "\"request_id\":\"req-1\","
                        + "\"attempt\":1,"
                        + "\"bank\":\"BANK_A\","
                        + "\"application_id\":\"APP-1\"}"))
                .andRespond(withSuccess(
                        "{\"allowed\":true,\"status\":\"RESERVED\","
                        + "\"reservation_key\":\"key-1\"}",
                        MediaType.APPLICATION_JSON));

        WorkerQuotaClient.ReservationResult result =
                f.client().reserve("key-1", "req-1", 1, "BANK_A", "APP-1");

        assertTrue(result.allowed());
        assertEquals("RESERVED", result.status());
        assertEquals("key-1", result.reservationKey());

        f.server().verify();
    }

    @Test
    void reserveReturnsDeniedResult() {
        Fixture f = fixture();

        f.server().expect(requestTo(BASE_URL + "/api/v1/worker/quota/reserve"))
                .andRespond(withSuccess(
                        "{\"allowed\":false,\"status\":\"QUOTA_EXHAUSTED\"}",
                        MediaType.APPLICATION_JSON));

        WorkerQuotaClient.ReservationResult result =
                f.client().reserve("key-1", "req-1", 1, "BANK_A", "APP-1");

        assertFalse(result.allowed());
        assertEquals("QUOTA_EXHAUSTED", result.status());

        f.server().verify();
    }

    @Test
    void markInFlightUsesCorrectEndpoint() {
        assertTransition("in-flight", client -> client.markInFlight("key-1"));
    }

    @Test
    void markConsumedUsesCorrectEndpoint() {
        assertTransition("consumed", client -> client.markConsumed("key-1"));
    }

    @Test
    void requireReconciliationUsesCorrectEndpoint() {
        assertTransition("reconciliation", client -> client.requireReconciliation("key-1"));
    }

    @Test
    void confirmNotSentUsesCorrectEndpoint() {
        assertTransition("confirm-not-sent", client -> client.confirmNotSent("key-1"));
    }

    @Test
    void releaseUsesCorrectEndpoint() {
        assertTransition("release", client -> client.release("key-1"));
    }

    private void assertTransition(
            String operation,
            java.util.function.Function<WorkerQuotaClient, java.util.Map<String, Object>> action) {

        Fixture f = fixture();

        f.server().expect(requestTo(
                        BASE_URL + "/api/v1/worker/quota/key-1/" + operation))
                .andExpect(method(POST))
                .andExpect(header("X-Worker-API-Key", API_KEY))
                .andRespond(withSuccess(
                        "{\"status\":\"OK\"}",
                        MediaType.APPLICATION_JSON));

        assertEquals("OK", action.apply(f.client()).get("status"));

        f.server().verify();
    }

    @Test
    void missingApiKeyFailsBeforeHttpRequest() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        WorkerQuotaClient client =
                new WorkerQuotaClient(builder, BASE_URL, "");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> client.reserve("key-1", "req-1", 1, "BANK_A", "APP-1"));

        assertTrue(error.getMessage().contains("WORKER_INTERNAL_API_KEY"));
        server.verify();
    }

    @Test
    void invalidReservationKeyIsRejectedBeforeHttpRequest() {
        Fixture f = fixture();

        assertThrows(
                IllegalArgumentException.class,
                () -> f.client().markConsumed("invalid/key"));

        f.server().verify();
    }

    @Test
    void http401PreservesStatusAndIsNotAmbiguousTransportFailure() {
        assertHttpError(401, false);
    }

    @Test
    void http409PreservesStatusAndIsNotAmbiguousTransportFailure() {
        assertHttpError(409, false);
    }

    @Test
    void http423PreservesStatusAndIsNotAmbiguousTransportFailure() {
        assertHttpError(423, false);
    }

    @Test
    void http503IsClassifiedAsAmbiguousTransportFailure() {
        assertHttpError(503, true);
    }

    private void assertHttpError(int status, boolean ambiguous) {
        Fixture f = fixture();

        f.server().expect(requestTo(
                        BASE_URL + "/api/v1/worker/quota/key-1/consumed"))
                .andRespond(withStatus(HttpStatus.valueOf(status)));

        WorkerQuotaClient.QuotaApiException error = assertThrows(
                WorkerQuotaClient.QuotaApiException.class,
                () -> f.client().markConsumed("key-1"));

        assertEquals(status, error.getHttpStatus());
        assertEquals(ambiguous, error.isAmbiguousTransportFailure());

        f.server().verify();
    }
}