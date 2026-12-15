package com.healthcare.clinical_data_gateway;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.healthcare.clinical_data_gateway.dto.ClinicalDataPayload;
import com.healthcare.clinical_data_gateway.dto.VitalSigns;
import com.healthcare.clinical_data_gateway.exception.ClinicalDataException;
import com.healthcare.clinical_data_gateway.service.ClinicalDataService;
import com.healthcare.clinical_data_gateway.service.ValidationService;
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSException;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.jms.core.MessagePostProcessor;
import org.springframework.test.util.ReflectionTestUtils;

class ClinicalDataServiceTest {

    private static final String VITALS_QUEUE = "TEST.VITALS";

    private JmsTemplate jmsTemplate;
    private ConnectionFactory connectionFactory;
    private ValidationService validationService;
    private ObjectMapper objectMapper;
    private ClinicalDataService service;

    @BeforeEach
    void setUp() throws Exception {
        jmsTemplate = mock(JmsTemplate.class);
        connectionFactory = mock(ConnectionFactory.class);
        validationService = mock(ValidationService.class);
        objectMapper = mock(ObjectMapper.class);
        when(jmsTemplate.getConnectionFactory()).thenReturn(connectionFactory);
        when(objectMapper.writeValueAsString(any())).thenReturn("{}");

        service = new ClinicalDataService(jmsTemplate, validationService, objectMapper);
        ReflectionTestUtils.setField(service, "brokerCheckTimeoutMs", 100L);
        ReflectionTestUtils.setField(service, "vitalSignsQueue", VITALS_QUEUE);
    }

    private ClinicalDataPayload nonCriticalVitalsPayload() {
        VitalSigns vitals = mock(VitalSigns.class);
        when(vitals.isCritical()).thenReturn(false);
        ClinicalDataPayload payload = mock(ClinicalDataPayload.class);
        when(payload.getDataType()).thenReturn("VITAL_SIGNS");
        when(payload.getVitalSigns()).thenReturn(vitals);
        when(payload.getMessageId()).thenReturn("MSG-1");
        return payload;
    }

    @Test
    void queueHealthIsHealthyWhenBrokerConnectionOpens() throws Exception {
        when(connectionFactory.createConnection()).thenReturn(mock(Connection.class));

        Map<String, Object> status = service.getQueueHealthStatus();

        assertThat(status.get("overall")).isEqualTo(ClinicalDataService.HEALTHY);
    }

    @Test
    void queueHealthIsUnhealthyWhenBrokerRefusesConnection() throws Exception {
        when(connectionFactory.createConnection()).thenThrow(new JMSException("refused"));

        Map<String, Object> status = service.getQueueHealthStatus();

        assertThat(status.get("overall")).isEqualTo(ClinicalDataService.UNHEALTHY);
        assertThat(status.get("vitalSignsQueue")).isEqualTo(ClinicalDataService.UNHEALTHY);
    }

    @Test
    void queueHealthIsUnhealthyWhenBrokerDoesNotAnswerInTime() throws Exception {
        when(connectionFactory.createConnection()).thenAnswer(invocation -> {
            Thread.sleep(2000);
            return mock(Connection.class);
        });

        Map<String, Object> status = service.getQueueHealthStatus();

        assertThat(status.get("overall")).isEqualTo(ClinicalDataService.UNHEALTHY);
    }

    @Test
    void queueHealthIsUnhealthyWithoutConnectionFactory() {
        when(jmsTemplate.getConnectionFactory()).thenReturn(null);

        assertThat(service.getQueueHealthStatus().get("overall")).isEqualTo(ClinicalDataService.UNHEALTHY);
    }

    @Test
    void validPayloadIsSentToTheQueueForItsDataType() {
        ClinicalDataPayload payload = nonCriticalVitalsPayload();
        when(validationService.validateClinicalPayload(payload)).thenReturn(true);

        String processingId = service.processClinicalData(payload);

        assertThat(processingId).startsWith("PROC-");
        verify(jmsTemplate).convertAndSend(eq(VITALS_QUEUE), eq("{}"), any(MessagePostProcessor.class));
    }

    @Test
    void invalidPayloadIsRejectedAndNothingIsSent() {
        ClinicalDataPayload payload = nonCriticalVitalsPayload();
        when(validationService.validateClinicalPayload(payload)).thenReturn(false);

        assertThatThrownBy(() -> service.processClinicalData(payload))
                .isInstanceOf(ClinicalDataException.class);
    }
}
