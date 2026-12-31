package com.unit.worker;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;
import io.camunda.zeebe.spring.client.annotation.ZeebeWorker;
import io.camunda.zeebe.client.api.response.ActivatedJob;
import io.camunda.zeebe.client.api.worker.JobClient;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

import javax.xml.parsers.DocumentBuilderFactory;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WorkflowModelTests {

    private static final String BPMN_NAMESPACE = "http://www.omg.org/spec/BPMN/20100524/MODEL";
    private static final String ZEEBE_NAMESPACE = "http://camunda.org/schema/zeebe/1.0";
    private static final String DMN_NAMESPACE = "https://www.omg.org/spec/DMN/20191111/MODEL/";

    @Test
    void timerDurationsMatchReminderSchedule() throws Exception {
        Document bpmn = readXml("sms-recovery-dispatch.bpmn");
        NodeList timers = bpmn.getElementsByTagNameNS(BPMN_NAMESPACE, "timeDuration");
        Set<String> durations = IntStream.range(0, timers.getLength())
                .mapToObj(index -> timers.item(index).getTextContent())
                .collect(Collectors.toSet());

        assertEquals(Set.of("PT24H", "PT48H", "P7D"), durations);
    }

    @Test
    void businessRuleTaskUsesDecisionAndResultVariableDefinedInDmn() throws Exception {
        Document bpmn = readXml("sms-recovery-dispatch.bpmn");
        Document dmn = readXml("dispatch-outcome.dmn");
        Element calledDecision = (Element) bpmn.getElementsByTagNameNS(
                ZEEBE_NAMESPACE, "calledDecision").item(0);
        Element decision = (Element) dmn.getElementsByTagNameNS(
                DMN_NAMESPACE, "decision").item(0);
        Element output = (Element) dmn.getElementsByTagNameNS(
                DMN_NAMESPACE, "output").item(0);

        assertEquals(decision.getAttribute("id"), calledDecision.getAttribute("decisionId"));
        assertEquals(output.getAttribute("name"), calledDecision.getAttribute("resultVariable"));
        assertEquals("decisionResult", output.getAttribute("name"));

        Element fallback = (Element) dmn.getElementsByTagNameNS(
                DMN_NAMESPACE, "rule").item(7);
        NodeList fallbackOutput = fallback.getElementsByTagNameNS(DMN_NAMESPACE, "outputEntry");
        assertEquals("\"DEAD_LETTER\"", fallbackOutput.item(0).getTextContent().trim());
    }

    @Test
    void dmnMapsStatusesAndReminderStagesToTheExpectedBranches() throws Exception {
        Document dmn = readXml("dispatch-outcome.dmn");
        NodeList rules = dmn.getElementsByTagNameNS(DMN_NAMESPACE, "rule");
        Map<String, String> outputs = new HashMap<>();
        for (int index = 0; index < rules.getLength(); index++) {
            Element rule = (Element) rules.item(index);
            Element output = (Element) rule.getElementsByTagNameNS(
                    DMN_NAMESPACE, "outputEntry").item(0);
            outputs.put(rule.getAttribute("id"), output.getTextContent().trim());
        }

        assertEquals("\"SAFE_HOLD\"", outputs.get("Rule_SafeHold"));
        assertEquals("\"DEAD_LETTER\"", outputs.get("Rule_DeadLetter"));
        assertEquals("\"COMPLETE\"", outputs.get("Rule_Suppressed"));
        assertEquals("\"WAIT_24H\"", outputs.get("Rule_Sent_FirstAttempt"));
        assertEquals("\"WAIT_48H\"", outputs.get("Rule_Sent_SecondAttempt"));
        assertEquals("\"WAIT_7D\"", outputs.get("Rule_Sent_ThirdAttempt"));
        assertEquals("\"COMPLETE\"", outputs.get("Rule_Sent_Complete"));
        assertEquals("\"DEAD_LETTER\"", outputs.get("Rule_Default"));
    }

    @Test
    void supportTasksAreAssignedAndStopEventSubprocessInterruptsActiveWork() throws Exception {
        Document bpmn = readXml("sms-recovery-dispatch.bpmn");
        NodeList assignments = bpmn.getElementsByTagNameNS(ZEEBE_NAMESPACE, "assignmentDefinition");
        NodeList forms = bpmn.getElementsByTagNameNS(ZEEBE_NAMESPACE, "formDefinition");
        Element stopSubprocess = (Element) bpmn.getElementsByTagNameNS(
                BPMN_NAMESPACE, "subProcess").item(0);
        Element stopStart = (Element) stopSubprocess.getElementsByTagNameNS(
                BPMN_NAMESPACE, "startEvent").item(0);
        Element messageDefinition = (Element) stopStart.getElementsByTagNameNS(
                BPMN_NAMESPACE, "messageEventDefinition").item(0);
        Element stopStatusTask = (Element) stopSubprocess.getElementsByTagNameNS(
                BPMN_NAMESPACE, "serviceTask").item(0);
        Element stopStatusTaskDefinition = (Element) stopStatusTask.getElementsByTagNameNS(
                ZEEBE_NAMESPACE, "taskDefinition").item(0);
        Element subscription = (Element) bpmn.getElementsByTagNameNS(
                ZEEBE_NAMESPACE, "subscription").item(0);

        assertEquals(2, assignments.getLength());
        assertEquals("staff-help-queue", ((Element) assignments.item(0)).getAttribute("candidateGroups"));
        assertEquals("staff-help-queue", ((Element) assignments.item(1)).getAttribute("candidateGroups"));
        assertEquals(2, forms.getLength());
        Set<String> formIds = IntStream.range(0, forms.getLength())
                .mapToObj(index -> ((Element) forms.item(index)).getAttribute("formId"))
                .collect(Collectors.toSet());
        assertTrue(formIds.contains("safety-hold-review"));
        assertTrue(formIds.contains("staff-help-queue-review"));
        assertEquals("safety-hold-review", readFormId("safety-hold-review.form"));
        assertEquals("staff-help-queue-review", readFormId("staff-help-queue-review.form"));
        assertEquals("true", stopSubprocess.getAttribute("triggeredByEvent"));
        assertEquals("true", stopStart.getAttribute("isInterrupting"));
        assertEquals("RecoveryStopRequested", messageDefinition.getAttribute("messageRef"));
        assertEquals("report-stop-status-task", stopStatusTaskDefinition.getAttribute("type"));
        assertEquals("flow_stop_status", stopStart.getElementsByTagNameNS(
                BPMN_NAMESPACE, "outgoing").item(0).getTextContent());
        assertEquals("= applicationId", subscription.getAttribute("correlationKey"));
    }

    @Test
    void dispatchWorkerLockOutlastsItsSequentialHttpTimeoutBudget() throws Exception {
        ZeebeWorker worker = DispatchSmsWorker.class
                .getMethod("worker", JobClient.class, ActivatedJob.class)
                .getAnnotation(ZeebeWorker.class);

        assertTrue(worker.timeout() > 10 * (2_000 + 15_000));
    }

    private static Document readXml(String filename) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
        try (InputStream input = WorkflowModelTests.class.getClassLoader()
                .getResourceAsStream(filename)) {
            if (input == null) {
                throw new IllegalStateException("Missing workflow resource: " + filename);
            }
            return factory.newDocumentBuilder().parse(input);
        }
    }

    private static String readFormId(String filename) throws Exception {
        try (InputStream input = WorkflowModelTests.class.getClassLoader()
                .getResourceAsStream(filename)) {
            if (input == null) {
                throw new IllegalStateException("Missing workflow form: " + filename);
            }
            JsonNode form = new ObjectMapper().readTree(input.readAllBytes());
            return form.path("id").asText();
        }
    }
}
