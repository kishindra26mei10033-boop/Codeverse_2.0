FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY README.md ./README.md

EXPOSE 8000

# Render supplies PORT. SEED_ON_START is optional and should normally be
# disabled after the initial demo-data import to avoid reseeding on restarts.
CMD ["sh", "-c", "set -e; if [ \"${SEED_ON_START:-false}\" = \"true\" ]; then python backend/seed_demo.py; fi; exec uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
