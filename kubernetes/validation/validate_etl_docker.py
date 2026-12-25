from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "docker" / "kubernetes" / "etl.Dockerfile"
DOCKERIGNORE = ROOT / ".dockerignore"
PIPELINE = ROOT / "scripts" / "etl" / "tlc_incremental_pipeline.py"
FIXTURE = ROOT / "scripts" / "etl" / "fixtures" / "create_tlc_k8s_fixture.py"

passed = 0
failed = 0


def check(condition: bool, description: str) -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS | {description}")
    else:
        failed += 1
        print(f"FAIL | {description}")


def logical_instructions(text: str) -> list[str]:
    result: list[str] = []
    current = ""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        current = f"{current} {stripped.rstrip('\\').strip()}".strip() if current else stripped.rstrip("\\").strip()
        if not stripped.endswith("\\"):
            result.append(current)
            current = ""
    if current:
        result.append(current)
    return result


def main() -> int:
    print("========== ETL DOCKER IMAGE VALIDATION ==========")
    if not all(path.is_file() for path in (DOCKERFILE, DOCKERIGNORE, PIPELINE, FIXTURE)):
        print("Required ETL Docker configuration or source file is missing.")
        return 1

    docker_text = DOCKERFILE.read_text(encoding="utf-8-sig")
    docker_lines = logical_instructions(docker_text)
    ignore_entries = {
        line.strip()
        for line in DOCKERIGNORE.read_text(encoding="utf-8-sig").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }

    check("FROM python:3.12-slim" in docker_lines, "Python 3.12 slim base image")
    check("WORKDIR /app" in docker_lines, "Deterministic application working directory")
    check(any("PYTHONDONTWRITEBYTECODE=1" in line for line in docker_lines), "Python bytecode disabled")
    check(any("PYTHONUNBUFFERED=1" in line for line in docker_lines), "Unbuffered Python output")
    check(
        any("duckdb==2.0.1" in line and "--no-cache-dir" in line for line in docker_lines),
        "DuckDB pinned and pip cache disabled",
    )

    expected_copies = {
        "scripts/etl/tlc_incremental_pipeline.py": "/app/scripts/etl/tlc_incremental_pipeline.py",
        "scripts/etl/fixtures/create_tlc_k8s_fixture.py": "/app/scripts/etl/fixtures/create_tlc_k8s_fixture.py",
    }
    copy_lines = [line for line in docker_lines if re.match(r"^COPY\s", line)]
    for source, destination in expected_copies.items():
        check((ROOT / source).is_file(), f"Build source exists: {source}")
        check(
            any(re.match(rf"^COPY\s+{re.escape(source)}\s+{re.escape(destination)}$", line) for line in copy_lines),
            f"Dockerfile copies {source} to its expected path",
        )

    check(any("--uid 10001 appuser" in line for line in docker_lines), "Non-root UID 10001 user created")
    check("USER 10001:10001" in docker_lines, "Image runs as UID/GID 10001")

    entrypoint_lines = [line for line in docker_lines if line.startswith("ENTRYPOINT ")]
    entrypoint_valid = False
    if len(entrypoint_lines) == 1:
        try:
            entrypoint_valid = json.loads(entrypoint_lines[0][len("ENTRYPOINT "):]) == [
                "python", "scripts/etl/tlc_incremental_pipeline.py"
            ]
        except json.JSONDecodeError:
            pass
    check(entrypoint_valid, "Exec-form entrypoint launches the real TLC ETL pipeline")

    check(not any(line.startswith("ADD ") for line in docker_lines), "No ADD instructions")
    check(
        not any(re.match(r"^COPY\s+(?:data/|\./data/)", line) for line in copy_lines),
        "Raw data is not copied into the ETL image",
    )
    for pattern in (".git", ".venv", "data/", ".env", ".secrets/"):
        check(pattern in ignore_entries, f"Docker build context excludes {pattern}")

    for source in (PIPELINE, FIXTURE):
        try:
            ast.parse(source.read_text(encoding="utf-8-sig"), filename=str(source))
            syntax_ok = True
        except SyntaxError as exc:
            syntax_ok = False
            print(f"SYNTAX | {source.relative_to(ROOT)}: {exc}")
        check(syntax_ok, f"Python syntax valid: {source.relative_to(ROOT)}")

    print("\n========== VALIDATION SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    if failed:
        print("ETL DOCKER IMAGE VALIDATION: FAIL")
        return 1
    print("ETL DOCKER IMAGE VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
