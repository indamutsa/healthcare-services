package com.healthcare.lab_results_processor.consumer;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Queue consumer for the clinical queues published by the gateway.
 *
 * It reads each message and logs routing metadata only. Message bodies, patient
 * identifiers and JMS properties are never logged; the consumer does not store or
 * forward results.
 */
@Component
@RequiredArgsConstructor
@Slf4j
public class LabResultsConsumer {

    /** Top-level message fields that may appear in logs. Everything else is dropped. */
    public static final List<String> LOGGABLE_FIELDS =
            List.of("processingId", "dataType", "siteId", "studyPhase", "priority", "processedAt");

    private final ObjectMapper objectMapper;

    @JmsListener(destination = "${lab.results.queue.name}")
    public void processLabResult(String message) {
        consume("CLINICAL.LAB.RESULTS", message);
    }

    @JmsListener(destination = "CLINICAL.VITAL.SIGNS")
    public void processVitalSigns(String message) {
        consume("CLINICAL.VITAL.SIGNS", message);
    }

    @JmsListener(destination = "CLINICAL.ADVERSE.EVENTS")
    public void processAdverseEvents(String message) {
        consume("CLINICAL.ADVERSE.EVENTS", message);
    }

    @JmsListener(destination = "CLINICAL.DEMOGRAPHICS")
    public void processDemographics(String message) {
        consume("CLINICAL.DEMOGRAPHICS", message);
    }

    @JmsListener(destination = "CLINICAL.PRIORITY")
    public void processPriority(String message) {
        consume("CLINICAL.PRIORITY", message);
    }

    @JmsListener(destination = "CLINICAL.DEFAULT")
    public void processDefault(String message) {
        consume("CLINICAL.DEFAULT", message);
    }

    @JmsListener(destination = "CLINICAL.DLQ")
    public void processDlq(Message message) {
        consumeFailed("CLINICAL.DLQ", message);
    }

    @JmsListener(destination = "CLINICAL.BACKOUT")
    public void handleFailedMessage(Message message) {
        consumeFailed("CLINICAL.BACKOUT", message);
    }

    private void consume(String queueName, String message) {
        logSummary(queueName, message);
    }

    private void consumeFailed(String queueName, Message message) {
        try {
            log.warn("Failed message on {} - JMSMessageID: {}, Redelivered: {}, Timestamp: {}",
                    queueName, message.getJMSMessageID(), message.getJMSRedelivered(), message.getJMSTimestamp());
            logSummary(queueName, extractBody(message));
        } catch (Exception e) {
            log.error("Error handling failed message from {}: {}", queueName, e.getClass().getSimpleName());
        }
    }

    private void logSummary(String queueName, String body) {
        int sizeBytes = body == null ? 0 : body.getBytes(StandardCharsets.UTF_8).length;
        try {
            Map<String, String> fields = loggableFields(objectMapper.readTree(body));
            log.info("Received message - Queue: {}, SizeBytes: {}, Fields: {}", queueName, sizeBytes, fields);
        } catch (Exception e) {
            // Not valid JSON: record that it arrived, never its content
            log.warn("Received non-JSON message - Queue: {}, SizeBytes: {}", queueName, sizeBytes);
        }
    }

    /**
     * Copy the allowlisted top-level scalar fields of a message; nested objects are ignored.
     */
    public static Map<String, String> loggableFields(JsonNode root) {
        Map<String, String> fields = new LinkedHashMap<>();
        if (root == null || !root.isObject()) {
            return fields;
        }
        for (String name : LOGGABLE_FIELDS) {
            JsonNode value = root.get(name);
            if (value != null && value.isValueNode()) {
                fields.put(name, value.asText());
            }
        }
        return fields;
    }

    private String extractBody(Message message) throws JMSException {
        if (message instanceof TextMessage textMessage) {
            return textMessage.getText();
        }
        return ""; // Non-text payloads are not expected
    }
}
