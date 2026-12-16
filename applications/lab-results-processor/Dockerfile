# ---- Build stage ----
# Pinned Maven image; the Maven wrapper is not tracked, so it is not used.
FROM maven:3.9.9-eclipse-temurin-17 AS build

WORKDIR /app

# Copy pom first for better layer caching
COPY pom.xml .

# Pre-download dependencies
RUN mvn -B -q dependency:go-offline

# Copy sources and build
COPY src src
RUN mvn -B -q clean package -DskipTests


# ---- Runtime stage ----
FROM eclipse-temurin:17-jre-jammy AS runtime

RUN useradd -u 1001 -m -s /usr/sbin/nologin clinical

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=build /app/target/lab-results-processor-0.0.1-SNAPSHOT.jar /app/app.jar
RUN chown clinical:clinical /app/app.jar

USER clinical

EXPOSE 8081

HEALTHCHECK --interval=30s --timeout=3s --start-period=60s --retries=3 \
  CMD curl -fsS http://localhost:8081/actuator/health || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
