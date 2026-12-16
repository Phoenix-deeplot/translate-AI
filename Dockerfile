# Lightweight Python-only Dockerfile for Railway backend (Frontend hosted on Vercel)
FROM python:3.12-slim
WORKDIR /app

# Install Python dependencies
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend, config, and pre-seeded dictionary DB
COPY config.yaml /app/config.yaml
COPY backend /app/backend
COPY data/reading_engine.db /app/data/reading_engine.db

ENV APP_MODE=web_trial
ENV PORT=8000

EXPOSE 8000
WORKDIR /app/backend
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
