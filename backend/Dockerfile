# Backend container for Cloud Run.
# Cloud Run injects the PORT env var; uvicorn must bind to it (not a fixed 8000).
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all backend source - config.py, models.py, routers/, services/, main.py
COPY . .

ENV PORT=8080
EXPOSE 8080

# Shell form so $PORT expands; Cloud Run always sets PORT itself.
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT}
