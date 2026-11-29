# Built from the repo root (see docker-compose.yml): the API runs the simulated systems
# in-process when GOVMOCK_URL is empty, e.g. as a single Cloud Run service.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 DATA_DIR=/data
WORKDIR /app
COPY api/requirements.txt .
RUN pip install -r requirements.txt
COPY api/app ./app
COPY api/scripts ./scripts
COPY govmock ./govmock
RUN useradd -u 10001 -m roko && mkdir -p /data && chown -R roko /data /app
USER roko
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=4s --retries=5 CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=3)" || exit 1
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
