import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "docker" / "kubernetes" / "Dockerfile"
DOCKERIGNORE = ROOT / ".dockerignore"

passed = 0
failed = 0


def check(condition, description):
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS | {description}")
    else:
        failed += 1
        print(f"FAIL | {description}")


def instructions(text):
    lines = []
    current = ""

    for line in text.splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            continue

        if current:
            current += " " + stripped.rstrip("\\").strip()
        else:
            current = stripped.rstrip("\\").strip()

        if not stripped.endswith("\\"):
            lines.append(current)
            current = ""

    if current:
        lines.append(current)

    return lines


def main():
    if not DOCKERFILE.is_file() or not DOCKERIGNORE.is_file():
        print("Required Docker configuration file is missing.")
        return 1

    docker_text = DOCKERFILE.read_text(encoding="utf-8-sig")
    ignore_text = DOCKERIGNORE.read_text(encoding="utf-8-sig")

    docker_lines = instructions(docker_text)
    ignore_entries = {
        line.strip()
        for line in ignore_text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }

    print("========== DOCKERFILE VALIDATION ==========")

    check("FROM python:3.12-slim" in docker_lines, "Expected Python base image")
    check("WORKDIR /app" in docker_lines, "Application working directory")
    check(
        any("PYTHONDONTWRITEBYTECODE=1" in line for line in docker_lines),
        "Python bytecode generation disabled",
    )
    check(
        any("PYTHONUNBUFFERED=1" in line for line in docker_lines),
        "Unbuffered Python output enabled",
    )
    check(
        any("duckdb==2.0.1" in line and "--no-cache-dir" in line for line in docker_lines),
        "DuckDB dependency pinned and pip cache disabled",
    )

    required_sources = [
        "scripts/etl/tlc_incremental_pipeline.py",
        "scripts/etl/test_tlc_incremental_pipeline.py",
    ]

    copy_instructions = [
        line for line in docker_lines if re.match(r"^COPY\s", line)
    ]

    for source in required_sources:
        check(
            (ROOT / source).is_file(),
            f"Build source exists: {source}",
        )
        check(
            any(
                re.match(rf"^COPY\s+{re.escape(source)}\s", line)
                for line in copy_instructions
            ),
            f"Dockerfile copies {source}",
        )

    check(
        any("--uid 10001 appuser" in line for line in docker_lines),
        "Non-root application user created",
    )
    check("USER 10001:10001" in docker_lines, "Container uses non-root UID/GID")

    entrypoint_lines = [
        line for line in docker_lines if line.startswith("ENTRYPOINT ")
    ]

    entrypoint_valid = False
    if len(entrypoint_lines) == 1:
        try:
            entrypoint = json.loads(entrypoint_lines[0][len("ENTRYPOINT "):])
            entrypoint_valid = entrypoint == [
                "python",
                "scripts/etl/test_tlc_incremental_pipeline.py",
            ]
        except json.JSONDecodeError:
            pass

    check(entrypoint_valid, "Exec-form test entrypoint")

    print("\n========== DOCKERIGNORE VALIDATION ==========")

    for pattern in [".git", ".venv", "data/", ".env", ".secrets/", "logs/"]:
        check(pattern in ignore_entries, f"Build context excludes {pattern}")

    check(
        not any(line.startswith("ADD ") for line in docker_lines),
        "No unexpected ADD instructions",
    )

    print("\n========== VALIDATION SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed:
        print("DOCKER CONFIGURATION VALIDATION: FAIL")
        return 1

    print("DOCKER CONFIGURATION VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
