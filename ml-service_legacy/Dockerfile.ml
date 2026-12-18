FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy ML Service code
COPY . /app/ml_service

# Pre-create models directory and dataset cache directory
RUN mkdir -p /app/models /tmp/aegis_datasets

ENV PYTHONPATH=/app
ENV PORT=8000

# Start Gunicorn with Uvicorn workers
CMD ["gunicorn", "ml_service.main:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "-b", "0.0.0.0:8000", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-"]
