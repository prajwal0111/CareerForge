FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Create non-root runtime user
RUN groupadd -r careerforge && useradd -r -g careerforge -d /app careerforge

COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

COPY backend /app/backend

WORKDIR /app/backend
RUN mkdir -p /app/private_storage && chown -R careerforge:careerforge /app

USER careerforge

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live').read()" || exit 1

CMD ["sh", "-c", "alembic upgrade head && python -m app.db.seed_cli && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2"]
