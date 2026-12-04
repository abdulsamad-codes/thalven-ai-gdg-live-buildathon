# Thalven AI ADK + Voice Gateway Container (Python 3.10+ mandatory)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

RUN useradd --create-home --shell /bin/bash thalven

COPY pyproject.toml ./
COPY requirements.txt ./
COPY src ./src
COPY scripts ./scripts
COPY migrations ./migrations
COPY db ./db
COPY mcp ./mcp
COPY static ./static

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

USER thalven

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)"

CMD ["uvicorn", "thalven.demo:app", "--host", "0.0.0.0", "--port", "8080"]
