package com.healthcare.clinical_data_gateway;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.healthcare.clinical_data_gateway.controller.ClinicalDataController;
import com.healthcare.clinical_data_gateway.dto.ClinicalDataPayload;
import com.healthcare.clinical_data_gateway.service.ClinicalDataService;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

class ClinicalDataControllerTest {

    private static final String PATIENT_ID = "PATIENT-SENTINEL-001";

    private ClinicalDataService service;
    private ClinicalDataController controller;
    private ListAppender<ILoggingEvent> logs;
    private Logger controllerLogger;

    @BeforeEach
    void setUp() {
        service = mock(ClinicalDataService.class);
        controller = new ClinicalDataController(service, new SimpleMeterRegistry());

        controllerLogger = (Logger) LoggerFactory.getLogger(ClinicalDataController.class);
        logs = new ListAppender<>();
        logs.start();
        controllerLogger.addAppender(logs);
    }

    @AfterEach
    void tearDown() {
        controllerLogger.detachAppender(logs);
    }

    private ClinicalDataPayload payload() {
        ClinicalDataPayload payload = mock(ClinicalDataPayload.class);
        when(payload.getMessageId()).thenReturn("MSG-1");
        when(payload.getDataType()).thenReturn("VITAL_SIGNS");
        when(payload.getSiteId()).thenReturn("SITE-01");
        when(payload.getPatientId()).thenReturn(PATIENT_ID);
        return payload;
    }

    @Test
    void healthIsUpWhenBrokerIsHealthy() {
        when(service.getQueueHealthStatus()).thenReturn(Map.of("overall", ClinicalDataService.HEALTHY));

        ResponseEntity<Map<String, Object>> response = controller.healthCheck();

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).containsEntry("status", "UP");
    }

    @Test
    void healthIsDownWith503WhenBrokerIsUnreachable() {
        when(service.getQueueHealthStatus()).thenReturn(Map.of("overall", ClinicalDataService.UNHEALTHY));

        ResponseEntity<Map<String, Object>> response = controller.healthCheck();

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);
        assertThat(response.getBody()).containsEntry("status", "DOWN");
    }

    @Test
    void successfulRequestLogsOnlyAllowlistedFields() {
        when(service.processClinicalData(any())).thenReturn("PROC-1");

        ResponseEntity<Map<String, Object>> response = controller.receiveClinicalData(payload());

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(logs.list).isNotEmpty();
        assertThat(logs.list).allSatisfy(event ->
                assertThat(event.getFormattedMessage()).doesNotContain(PATIENT_ID));
    }

    @Test
    void failedRequestReturns500WithoutLeakingTheExceptionMessageOrPatientId() {
        when(service.processClinicalData(any()))
                .thenThrow(new RuntimeException("internal detail " + PATIENT_ID));

        ResponseEntity<Map<String, Object>> response = controller.receiveClinicalData(payload());

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
        assertThat(String.valueOf(response.getBody().get("error"))).doesNotContain(PATIENT_ID);
        assertThat(logs.list).allSatisfy(event -> {
            assertThat(event.getFormattedMessage()).doesNotContain(PATIENT_ID);
            assertThat(event.getThrowableProxy()).isNull();
        });
    }
}
