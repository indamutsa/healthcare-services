FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

# Run as an unprivileged user; /app stays read-only for it. MLflow caches model
# artifacts under TMPDIR, so point that at a directory the user owns.
RUN useradd -u 1001 -m -s /usr/sbin/nologin app
ENV TMPDIR=/home/app/tmp
RUN mkdir -p "$TMPDIR" && chown app:app "$TMPDIR"
USER app

EXPOSE 8000

CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
