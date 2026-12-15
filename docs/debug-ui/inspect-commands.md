# Inspect a Docker Compose project

From the repository root, use Compose to query the selected project:

```bash
docker compose ps -a
docker compose logs --tail 50 kafka-producer kafka-consumer
docker compose top kafka-consumer
docker compose exec kafka-consumer sh
```

Use the container ID to see the project's Compose labels or resource usage:

```bash
container_id="$(docker compose ps -q kafka-consumer)"
docker inspect --format '{{ index .Config.Labels "com.docker.compose.project" }}' "$container_id"
docker inspect --format '{{ index .Config.Labels "com.docker.compose.service" }}' "$container_id"
docker stats --no-stream "$container_id"
```

Compose sets `com.docker.compose.project` and `com.docker.compose.service`. Use both filters to select one service when several projects run on the same host:

```bash
project="$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.project" }}' "$container_id")"
docker ps -a --filter "label=com.docker.compose.project=$project" \
  --filter "label=com.docker.compose.service=kafka-consumer"
```

When a stack uses a custom project name, pass the same `docker compose -p <project>` option to its inspection commands.
