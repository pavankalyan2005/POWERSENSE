# =======================================================
# Stage 1: Build the React 19 Frontend
# =======================================================
FROM node:20-slim AS frontend-builder

WORKDIR /app/frontend

# Copy package definitions and install dependencies
COPY PowerSense/frontend/package*.json ./
RUN npm ci || npm install

# Copy frontend source and build production bundle
COPY PowerSense/frontend/ ./
RUN npm run build

# =======================================================
# Stage 2: Production Python Backend + Embedded Frontend
# =======================================================
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000

WORKDIR /app/PowerSense

# Install system dependencies (build-essential, curl for health checks)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python requirements
COPY PowerSense/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy PowerSense application source (backend, ml, models, reports, seeded database)
COPY PowerSense/ /app/PowerSense/

# Copy built frontend assets from Stage 1 into PowerSense/frontend/dist
COPY --from=frontend-builder /app/frontend/dist /app/PowerSense/frontend/dist

# Expose default port
EXPOSE 8000

# Start Uvicorn bound to 0.0.0.0 and dynamic $PORT provided by Railway
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
