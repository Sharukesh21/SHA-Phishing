# =============================================================================
# Aegis Backend — Production Dockerfile
# =============================================================================
FROM python:3.11-slim

# Labels
LABEL maintainer="Aegis Team"
LABEL description="Aegis Phishing Detection Backend"

# Prevent Python from writing .pyc files and buffering stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Working directory
WORKDIR /app

# Install system dependencies
# - gcc, libffi-dev: required by some ML and crypto packages
# - curl: used in the Docker health check
# - dos2unix: normalise line endings on entrypoint.sh (Windows → Linux)
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        libffi-dev \
        libpq-dev \
        curl \
        dos2unix \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (layer caching — only re-runs when requirements change)
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY backend/ .

# Copy ML model files (saved_models directory)
# In production, mount via Docker volume to avoid rebuilding on model updates.
COPY backend/app/ml/saved_models/ /app/app/ml/saved_models/

# Copy datasets (needed for training scripts — not loaded at runtime)
COPY datasets/ /datasets/

# Copy entrypoint script and fix line endings + permissions
COPY docker/entrypoint.sh /entrypoint.sh
RUN dos2unix /entrypoint.sh && chmod +x /entrypoint.sh

# Expose port
EXPOSE 5000

# Set default environment
ENV FLASK_ENV=production
ENV FLASK_APP=run.py

# Health check — Docker marks the container unhealthy if this fails
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:5000/api/reports/health || exit 1

# Entrypoint: run migrations then start Gunicorn
ENTRYPOINT ["/entrypoint.sh"]
