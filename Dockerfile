version: '3.8'

services:
  cloud-management:
    build: .
    ports:
      - "5000:5000"
    environment:
      - FLASK_ENV=production
      - PYTHONUNBUFFERED=1
    volumes:
      - ./logs:/app/logs
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    restart: unless-stopped

  test-client:
    build: .
    ports:
      - "5001:5000"
    command: python test_client.py --test auto-scaling
    depends_on:
      - cloud-management
    environment:
      - BASE_URL=http://cloud-management:5000
    restart: on-failure