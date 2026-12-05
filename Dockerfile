# syntax=docker/dockerfile:1
ARG PYTHON_IMAGE=python:3.11-slim-bookworm
ARG NODE_IMAGE=node:24-bookworm-slim
FROM ${NODE_IMAGE} AS source
ARG UPSTREAM_REF=070f1a08d6d300ee532d7c019371978f2b9ad0e8
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN echo "$UPSTREAM_REF" | grep -Eq '^[0-9a-f]{40}$' \
 && git init /src && cd /src \
 && git remote add origin https://github.com/WenzhuoXu/lawgent.git \
 && git fetch --depth 1 origin "$UPSTREAM_REF" && git checkout --detach FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "$UPSTREAM_REF" && rm -rf .git
WORKDIR /src
ENV PUPPETEER_SKIP_DOWNLOAD=true
RUN npm ci --no-audit --no-fund && npm run build && rm -rf node_modules

FROM ${PYTHON_IMAGE} AS builder
RUN apt-get update && apt-get install -y --no-install-recommends build-essential git && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" PIP_NO_CACHE_DIR=1
COPY --from=source /src /opt/app
WORKDIR /opt/app
COPY container/patch_fast_endpoint.py /tmp/patch_fast_endpoint.py
COPY container/patch_runtime_models.py /tmp/patch_runtime_models.py
COPY container/patch_config_directory.py /tmp/patch_config_directory.py
COPY container/local_compat.py /opt/app/legal_helper/local_compat.py
COPY container/patch_local_compat.py /tmp/patch_local_compat.py
RUN python /tmp/patch_fast_endpoint.py /opt/app \
 && python /tmp/patch_runtime_models.py /opt/app \
 && python /tmp/patch_config_directory.py /opt/app \
 && python /tmp/patch_local_compat.py /opt/app
RUN pip install --upgrade pip setuptools wheel \
 && pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip freeze | grep '^torch==' > /tmp/cpu-constraints.txt \
 && pip install -c /tmp/cpu-constraints.txt '.' \
 && pip check \
 && pip freeze > /opt/dependencies.txt
COPY tests/fast_endpoint.py /tmp/fast_endpoint.py
COPY tests/local_compat.py /tmp/local_compat_tests.py
RUN PYTHONPATH=/opt/app python /tmp/fast_endpoint.py \
 && PYTHONPATH=/opt/app python /tmp/local_compat_tests.py

FROM ${PYTHON_IMAGE} AS runtime
ARG UPSTREAM_REF=070f1a08d6d300ee532d7c019371978f2b9ad0e8
LABEL org.opencontainers.image.source="https://github.com/MrTCardiffUK/lawgent-docker" \
      org.opencontainers.image.title="lawgent CPU packaging" \
      io.github.upstream.repository="WenzhuoXu/lawgent" \
      io.github.upstream.revision="$UPSTREAM_REF"
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tini libgomp1 graphviz poppler-utils tesseract-ocr libreoffice-writer libreoffice-impress fonts-dejavu-core fonts-noto-cjk libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 libgl1 libglib2.0-0 ffmpeg \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app \
 && mkdir -p /data /config && chown app:app /data /config
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/dependencies.txt /opt/dependencies.txt
COPY --from=builder /opt/app /opt/app
COPY container/config.yaml /opt/app/config.yaml
COPY container/mcp.json /opt/app/.mcp.json
COPY container/config.yaml /usr/local/share/lawgent-defaults/config.yaml
COPY container/mcp.json /usr/local/share/lawgent-defaults/mcp.json
COPY container/bootstrap.py /usr/local/bin/lawgent-bootstrap.py
ENV PYTHONPATH=/opt/app LEGAL_HELPER_CONFIG_DIR=/data/config \
    LEGAL_HELPER_OUTPUTS_DIR=/data/outputs LEGAL_HELPER_STATE_DIR=/data/state \
    LEGAL_HELPER_LOGS_DIR=/data/logs
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HOME=/data XDG_CACHE_HOME=/data/cache HF_HOME=/data/cache/huggingface \
    MODELSCOPE_CACHE=/data/cache/modelscope CUDA_VISIBLE_DEVICES=""
COPY container/healthcheck.py /usr/local/bin/healthcheck.py
WORKDIR /opt/app
USER 10001:10001
EXPOSE 8010
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 CMD ["python", "/usr/local/bin/healthcheck.py"]
ENTRYPOINT ["/usr/bin/tini", "--", "python", "/usr/local/bin/lawgent-bootstrap.py"]
CMD ["python", "-m", "legal_helper", "serve", "--host", "0.0.0.0", "--port", "8010"]
