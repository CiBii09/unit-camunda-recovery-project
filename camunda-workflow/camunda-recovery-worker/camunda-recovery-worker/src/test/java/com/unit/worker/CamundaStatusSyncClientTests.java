package com.unit.worker;

import io.camunda.zeebe.client.api.response.ActivatedJob;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class CamundaStatusSyncClientTests {

    @Test
    void reportsOpaqueDispatchOutcomeToBackend() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        server.expect(requestTo("http://backend/api/v1/camunda/status"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header("Authorization", "Bearer worker-token"))
                .andExpect(content().json("""
                        {
                          "idempotencyKey": "900:dispatch-sms-task:3",
                          "processInstanceKey": 900,
                          "applicationId": "APP-OPAQUE-9",
                          "attemptNumber": 3,
                          "status": "SENT",
                          "gatewayStatus": "ACCEPTED"
                        }
                        """, false))
                .andRespond(withSuccess());

        ActivatedJob job = mock(ActivatedJob.class);
        when(job.getProcessInstanceKey()).thenReturn(900L);

        CamundaStatusSyncClient client =
                new CamundaStatusSyncClient(builder, "http://backend", "worker-token");
        client.report(
                job,
                "900:dispatch-sms-task:3",
                "SENT",
                null,
                Map.of(
                        "applicationId", "APP-OPAQUE-9",
                        "attemptNumber", 3,
                        "gatewayStatus", "ACCEPTED"));

        server.verify();
    }

    @Test
    void reportsStoppedProcessSeparatelyFromDeliveryOutcome() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        server.expect(requestTo("http://backend/api/v1/camunda/process-status"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header("Authorization", "Bearer worker-token"))
                .andExpect(content().json("""
                        {
                          "processInstanceKey": 900,
                          "applicationId": "APP-OPAQUE-9",
                          "processStatus": "STOPPED",
                          "stopEventId": "EVT-OPAQUE-9"
                        }
                        """, false))
                .andRespond(withSuccess());

        ActivatedJob job = mock(ActivatedJob.class);
        when(job.getProcessInstanceKey()).thenReturn(900L);

        CamundaStatusSyncClient client =
                new CamundaStatusSyncClient(builder, "http://backend", "worker-token");
        client.reportStopped(job, "APP-OPAQUE-9", "EVT-OPAQUE-9");

        server.verify();
    }
}
