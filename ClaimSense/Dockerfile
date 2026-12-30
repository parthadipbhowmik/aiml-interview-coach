# syntax=docker/dockerfile:1
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN --mount=type=secret,id=ca sh -c 'if [ -s /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi; npm ci --no-audit --no-fund'
COPY web/index.html ./
COPY web/src ./src
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
# Optional `ca` build secret: only for networks that re-sign TLS. Never stored in the image.
RUN --mount=type=secret,id=ca sh -c 'if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir ".[serve]"'
COPY data ./data
COPY --from=web /web/dist ./web/dist
RUN useradd -m app && mkdir -p /app/state && chown -R app /app
ENV CLAIMSENSE_ROOT=/app CLAIMSENSE_STATE_DIR=/app/state
USER app
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "--factory", "claimsense.api:app_from_env", "--host", "0.0.0.0", "--port", "8000"]
