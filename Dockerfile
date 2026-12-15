# Multi-stage Dockerfile for zero-ops deployment (Railway / Render / Tencent Cloud)
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

# Install Python dependencies
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend, config, pre-built frontend, and pre-seeded 59k dictionary DB
COPY config.yaml /app/config.yaml
COPY backend /app/backend
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist
COPY data/reading_engine.db /app/data/reading_engine.db

ENV APP_MODE=web_trial
ENV PORT=8000

EXPOSE 8000
WORKDIR /app/backend
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
