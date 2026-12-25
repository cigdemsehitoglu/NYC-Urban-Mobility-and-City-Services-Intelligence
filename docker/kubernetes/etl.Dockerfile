FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV TMPDIR=/tmp

WORKDIR /app

RUN python -m pip install --no-cache-dir --disable-pip-version-check "duckdb==2.0.1" \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /workspace /scratch \
    && chown -R appuser:appuser /app /workspace /scratch

COPY scripts/etl/tlc_incremental_pipeline.py /app/scripts/etl/tlc_incremental_pipeline.py
COPY scripts/etl/fixtures/create_tlc_k8s_fixture.py /app/scripts/etl/fixtures/create_tlc_k8s_fixture.py

USER 10001:10001

ENTRYPOINT ["python", "scripts/etl/tlc_incremental_pipeline.py"]
