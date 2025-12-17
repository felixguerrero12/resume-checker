# Use Python 3.10 slim image
FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p uploads data database

# Verify critical files exist
RUN test -f /app/app.py || (echo "ERROR: app.py not found in /app directory!" && ls -la /app/ && exit 1)
RUN test -d /app/modules || (echo "ERROR: modules directory not found!" && exit 1)

# Expose port
EXPOSE 5000

# Default command (can be overridden in docker-compose)
CMD ["python", "app.py"]

