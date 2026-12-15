package com.unit.worker;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:idempotency-store-tests;DB_CLOSE_DELAY=-1",
        "spring.datasource.username=sa",
        "spring.datasource.password="
})
class IdempotencyStoreTests {

    @Autowired
    private IdempotencyStore store;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    private String key() {
        return "release-test:" + UUID.randomUUID();
    }

    @Test
    void releaseRemovesOnlyOwnedProcessingClaimAndItsResult() {
        String key = key();
        String token = UUID.randomUUID().toString();

        assertEquals(IdempotencyStore.ClaimResult.CLAIMED,
                store.claim(key, token));

        jdbcTemplate.update(
                "INSERT INTO worker_idempotency_results (idempotency_key, variables_json) VALUES (?, ?)",
                key, "{\"test\":\"temporary\"}");

        store.release(key, token);

        Integer claims = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM worker_idempotency WHERE idempotency_key = ?",
                Integer.class, key);

        Integer results = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM worker_idempotency_results WHERE idempotency_key = ?",
                Integer.class, key);

        assertEquals(0, claims);
        assertEquals(0, results);
    }

    @Test
    void staleReleaseCannotDeleteCompletedResult() {
        String key = key();
        String token = UUID.randomUUID().toString();
        Map<String, Object> expected = Map.of("dispatchDecision", "SENT");

        assertEquals(IdempotencyStore.ClaimResult.CLAIMED,
                store.claim(key, token));

        store.markCompleted(key, token, expected);
        store.release(key, token);

        assertEquals(expected, store.getCompletionVariables(key));

        String status = jdbcTemplate.queryForObject(
                "SELECT status FROM worker_idempotency WHERE idempotency_key = ?",
                String.class, key);

        assertEquals("COMPLETED", status);
    }

    @Test
    void staleReleaseCannotDeleteNewOwnersClaim() {
        String key = key();
        String oldToken = UUID.randomUUID().toString();
        String newToken = UUID.randomUUID().toString();

        assertEquals(IdempotencyStore.ClaimResult.CLAIMED,
                store.claim(key, oldToken));

        jdbcTemplate.update(
                "UPDATE worker_idempotency "
                        + "SET lease_until = DATEADD('SECOND', -1, CURRENT_TIMESTAMP) "
                        + "WHERE idempotency_key = ?",
                key);

        assertEquals(IdempotencyStore.ClaimResult.CLAIMED,
                store.claim(key, newToken));

        store.release(key, oldToken);

        String currentToken = jdbcTemplate.queryForObject(
                "SELECT claim_token FROM worker_idempotency WHERE idempotency_key = ?",
                String.class, key);

        assertEquals(newToken, currentToken);
    }
}
