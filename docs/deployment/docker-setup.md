# Docker Compose lifecycle

Run these commands from the repository root. Start a level with the [pipeline manager](../manage-pipeline/README.md) to include its dependencies.

| Task | Command |
| --- | --- |
| List project containers | `docker compose ps -a` |
| List project images | `docker compose images` |
| Follow a service log | `docker compose logs -f kafka-consumer` |
| Stop a service and keep its container and volumes | `docker compose stop kafka-consumer` |
| Restart an existing service | `docker compose restart kafka-consumer` |
| Rebuild and recreate a service | `docker compose up -d --build kafka-consumer` |
| Remove project containers and networks | `docker compose down` |

`docker compose down -v` also removes the associated Compose volumes. To reset a disposable stack, prefer `./pipeline-manager.sh --reset`, which lists the volumes and asks for confirmation first. See [Compose inspection](../debug-ui/inspect-commands.md) for project labels and resource usage.
