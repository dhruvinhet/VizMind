FROM python:3.14-slim AS builder

WORKDIR /build
COPY backend/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --upgrade pip && \
    python -m pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIZMIND_ENVIRONMENT=production \
    VIZMIND_VERSION=1.0.0

RUN groupadd --system vizmind && useradd --system --gid vizmind --create-home vizmind
WORKDIR /app
COPY --from=builder /wheels /wheels
RUN python -m pip install --no-cache-dir /wheels/* && rm -rf /wheels
COPY --chown=vizmind:vizmind backend/app ./app

USER vizmind
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v2/ready')"
# SQLite and the embedded scheduler are intentionally single-process. Horizontal
# scaling requires an external transactional store and job queue.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
