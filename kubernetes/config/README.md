# Kubernetes Configuration

This directory is reserved for non-sensitive runtime configuration examples and documentation.

## ConfigMap candidates

The exact keys will be agreed after the ETL path/configuration refactor. Expected categories are:

- input directory;
- output directory;
- DuckDB temporary directory;
- pipeline mode/run identifier where appropriate;
- logging level.

Do not add guessed environment-variable names before the Python application supports them.

## Secret handling

Do not store live Secret YAML or base64-encoded credentials in this directory. Create a Kubernetes Secret at workflow runtime from GitHub Actions secrets only if a real external integration needs credentials. The current local TLC ETL should not receive fabricated credentials.

## Rules

- Commit only examples with dummy, non-sensitive values.
- Do not put secrets into ConfigMaps, Docker build arguments, image layers, or command-line arguments.
- Do not echo secret values in CI logs.
- Keep environment-specific overlays small and reviewable.
