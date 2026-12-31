FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY infra/vx_gateway/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY infra/ /app/infra/
COPY config/vx_gateway_policy.v1.json /app/config/vx_gateway_policy.v1.json
RUN mkdir -p /data && chown -R 10001:10001 /data
EXPOSE 8000
USER 10001:10001
CMD ["uvicorn", "infra.vx_gateway.app:app", "--host", "0.0.0.0", "--port", "8000"]
