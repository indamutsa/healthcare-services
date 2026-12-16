FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd -u 1001 -m -s /usr/sbin/nologin app
USER app

CMD ["python", "consumer.py"]
