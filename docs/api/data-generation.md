# Synthetic clinical data generator

[clinical_data_generator.py](../../operations/scripts/demo/clinical_data_generator.py) submits synthetic records to the Clinical Data Gateway at `/api/clinical/data`. Use the host port published by Compose when running the script on your machine:

```bash
python3 operations/scripts/demo/clinical_data_generator.py \
  --endpoint http://localhost:8082 --count 10 --interval 2-5
```

| Option | Default | Description |
| --- | --- | --- |
| `--endpoint` | `GEN_ENDPOINT`, or `http://localhost:8082` outside Docker (the published gateway port) | Gateway base URL. |
| `--mode` | `GEN_MODE` or `random` | Choose `random` or `fixed`. |
| `--interval` | `GEN_INTERVAL` or `1-5` | Range in seconds for random mode, or a single duration for fixed mode. |
| `--count` | `GEN_COUNT` or `0` | Number of messages. Zero runs continuously. |
| `--data-type` | `GEN_DATA_TYPE` or `random` | Choose `random`, `vital_signs`, `lab_result`, `adverse_event` or `demographics`. |
| `--verbose`, `-v` | Disabled | Enable debug logging. |

The Compose service sets `GEN_ENDPOINT` to `http://clinical-gateway:8080`. The [Kafka producer](../deployment/process.md) writes directly to Kafka and uses separate configuration.
