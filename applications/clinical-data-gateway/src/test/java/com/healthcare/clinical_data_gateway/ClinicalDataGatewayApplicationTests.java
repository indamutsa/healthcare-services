package com.healthcare.clinical_data_gateway;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;

// The context needs the broker credentials from the environment; skipped when they are not set.
@EnabledIfEnvironmentVariable(named = "IBM_MQ_PASSWORD", matches = ".+")
@SpringBootTest
class ClinicalDataGatewayApplicationTests {

	@Test
	void contextLoads() {
	}

}
