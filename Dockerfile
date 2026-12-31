FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VAIXLNS_AGENT_RUNTIME_ENABLED=true \
    VAIXLNS_DB_PATH=/data/events.db \
    VAIXLNS_WORKSPACE_DB_PATH=/data/workspace.db \
    VAIXLNS_AGENT_QUEUE_DB_PATH=/data/agent-jobs.db \
    VAIXLNS_REPO_ROOT=/app

WORKDIR /app
COPY requirements-runtime.txt /app/requirements-runtime.txt
RUN pip install --no-cache-dir -r /app/requirements-runtime.txt
COPY . /app
RUN useradd --system --uid 10001 --create-home vaixlns \
    && mkdir -p /data \
    && chown -R vaixlns:vaixlns /data
USER vaixlns

EXPOSE 8000
CMD ["uvicorn", "api.server:app", "--host", "0.0.0.0", "--port", "8000"]
