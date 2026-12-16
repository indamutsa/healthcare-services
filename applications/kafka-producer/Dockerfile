FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY producer.py .

# Run producer
RUN useradd -u 1001 -m -s /usr/sbin/nologin app
USER app

CMD ["python", "producer.py"]
