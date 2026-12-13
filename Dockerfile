# Stage 1: Build React + Vite frontend
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ .
RUN npm run build

# Stage 2: Python + FastAPI unified runtime
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY assets/ ./assets/
COPY batch01/ ./batch01/
COPY batch02/ ./batch02/
COPY batch3/ ./batch3/
COPY batch4/ ./batch4/
COPY batch5/ ./batch5/
COPY knowledge_base/ ./knowledge_base/
COPY metadata/ ./metadata/
COPY --from=frontend-builder /frontend/dist ./frontend/dist

RUN mkdir -p /app/backend/storage /app/models /app/datasets /app/logs && \
    python -m alembic -c backend/alembic.ini upgrade head && \
    python -m backend.scripts.seed_initial_data && \
    python -m backend.scripts.seed_demo

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
