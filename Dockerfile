# Stage 1: Build React + Vite frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Production FastAPI + SQLite + static SPA runtime
FROM python:3.12-slim
WORKDIR /app/backend

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN mkdir -p /data

ENV FIRSTNOTE_DATABASE_URL="sqlite:////data/firstnote.db"
ENV FIRSTNOTE_DELIVERY_MODE="receipt_only"
ENV FIRSTNOTE_COOKIE_SECURE="true"
ENV FIRSTNOTE_TEST_INBOX_ADDRESS="firstnote-test@localhost"
ENV PORT="8000"

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
