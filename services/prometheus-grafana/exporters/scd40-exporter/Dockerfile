FROM python:3.13-slim

RUN pip install --no-cache-dir smbus2==0.6.1 prometheus-client==0.26.0

WORKDIR /app
COPY exporter.py .

CMD ["python", "-u", "exporter.py"]
