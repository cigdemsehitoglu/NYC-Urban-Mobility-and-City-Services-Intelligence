FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN python -m pip install --no-cache-dir "duckdb==2.0.1"

COPY scripts/etl/tlc_incremental_pipeline.py /app/scripts/etl/tlc_incremental_pipeline.py
COPY scripts/etl/test_tlc_incremental_pipeline.py /app/scripts/etl/test_tlc_incremental_pipeline.py

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app

USER 10001:10001

ENTRYPOINT ["python", "scripts/etl/test_tlc_incremental_pipeline.py"]
