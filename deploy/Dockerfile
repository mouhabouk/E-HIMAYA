# The platform in a container (the store and the database stay outside it).
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client && rm -rf /var/lib/apt/lists/* \
 && useradd --system --home /app ehimaya
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ehimaya ehimaya
COPY web web
COPY keys/store.pub keys/store.pub
RUN mkdir -p var && chown ehimaya var
USER ehimaya
EXPOSE 8069
CMD ["uvicorn", "ehimaya.server:app", "--host", "0.0.0.0", "--port", "8069", "--proxy-headers"]
