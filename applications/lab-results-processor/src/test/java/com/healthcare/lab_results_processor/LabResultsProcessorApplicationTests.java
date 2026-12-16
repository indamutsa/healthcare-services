package com.healthcare.lab_results_processor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.healthcare.lab_results_processor.consumer.LabResultsConsumer;
import jakarta.jms.TextMessage;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class LabResultsProcessorApplicationTests {

    private static final String PATIENT_ID = "PATIENT-SENTINEL-001";
    private static final String FREE_TEXT = "FREE-TEXT-SENTINEL";

    private final ObjectMapper objectMapper = new ObjectMapper();
    private LabResultsConsumer consumer;
    private ListAppender<ILoggingEvent> logs;
    private Logger consumerLogger;

    @BeforeEach
    void setUp() {
        consumer = new LabResultsConsumer(objectMapper);
        consumerLogger = (Logger) LoggerFactory.getLogger(LabResultsConsumer.class);
        logs = new ListAppender<>();
        logs.start();
        consumerLogger.addAppender(logs);
    }

    @AfterEach
    void tearDown() {
        consumerLogger.detachAppender(logs);
    }

    private String enrichedMessage() {
        return "{\"processingId\":\"PROC-1\",\"dataType\":\"LAB_RESULT\",\"siteId\":\"SITE-01\","
                + "\"patientId\":\"" + PATIENT_ID + "\","
                + "\"originalPayload\":{\"notes\":\"" + FREE_TEXT + "\"}}";
    }

    @Test
    void loggableFieldsKeepsOnlyAllowlistedTopLevelValues() throws Exception {
        var fields = LabResultsConsumer.loggableFields(objectMapper.readTree(enrichedMessage()));

        assertThat(fields).containsEntry("processingId", "PROC-1")
                .containsEntry("dataType", "LAB_RESULT")
                .containsEntry("siteId", "SITE-01")
                .doesNotContainKeys("patientId", "originalPayload");
    }

    @Test
    void loggableFieldsIsEmptyForNonObjectJson() throws Exception {
        assertThat(LabResultsConsumer.loggableFields(objectMapper.readTree("[1,2,3]"))).isEmpty();
    }

    @Test
    void labResultIsLoggedWithoutPatientIdOrPayload() {
        consumer.processLabResult(enrichedMessage());

        assertThat(logs.list).isNotEmpty();
        assertThat(logs.list).allSatisfy(event -> {
            assertThat(event.getFormattedMessage()).contains("PROC-1");
            assertThat(event.getFormattedMessage()).doesNotContain(PATIENT_ID).doesNotContain(FREE_TEXT);
        });
    }

    @Test
    void nonJsonMessageIsLoggedWithoutItsContent() {
        consumer.processVitalSigns("not json " + FREE_TEXT);

        assertThat(logs.list).isNotEmpty();
        assertThat(logs.list).allSatisfy(event ->
                assertThat(event.getFormattedMessage()).doesNotContain(FREE_TEXT));
    }

    @Test
    void failedMessageLogsHeadersAndSummaryWithoutContent() throws Exception {
        TextMessage message = mock(TextMessage.class);
        when(message.getJMSMessageID()).thenReturn("ID:abc");
        when(message.getText()).thenReturn(enrichedMessage());

        consumer.processDlq(message);

        assertThat(logs.list).isNotEmpty();
        assertThat(logs.list).allSatisfy(event ->
                assertThat(event.getFormattedMessage()).doesNotContain(PATIENT_ID).doesNotContain(FREE_TEXT));
    }
}
