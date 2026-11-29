FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY __init__.py app.py ./govmock/
RUN useradd -u 10001 -m sim
USER sim
EXPOSE 8100
HEALTHCHECK --interval=15s --timeout=4s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/health', timeout=3)" || exit 1
CMD ["uvicorn", "govmock.app:app", "--host", "0.0.0.0", "--port", "8100"]
