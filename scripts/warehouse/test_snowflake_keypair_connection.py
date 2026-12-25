#!/usr/bin/env python3
"""Authenticate to Snowflake with a local encrypted key; no warehouse or SQL."""
from __future__ import annotations

import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives import serialization
import snowflake.connector


def main() -> int:
    passphrase = os.environ.get("DBT_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
    if not passphrase:
        raise RuntimeError("DPAPI passphrase was not supplied by the PowerShell wrapper.")

    project_root = Path.cwd()
    private_path = project_root / "secrets" / "snowflake" / "NYC_DBT_LOCAL_KEY" / "NYC_DBT_LOCAL_KEY.p8"
    if not private_path.is_file():
        raise FileNotFoundError(f"Encrypted private key not found: {private_path}")

    encrypted_pem = private_path.read_bytes()
    private_key = serialization.load_pem_private_key(encrypted_pem, password=passphrase.encode("utf-8"))
    private_key_der = private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    conn = None
    try:
        # Intentionally omit warehouse. No SQL is executed; this only verifies authentication.
        conn = snowflake.connector.connect(
            account="WKMIPQT-ZK38613",
            user="CIGDEMSEHITOGLU",
            private_key=private_key_der,
            role="NYC_DBT_ROLE",
            database="NYC_MOBILITY",
            schema="DBT_STAGING",
            application="NYC_Mobility_Keypair_Auth_Check",
            client_session_keep_alive=False,
            login_timeout=30,
            network_timeout=30,
        )
        print("Snowflake key-pair authentication: PASS")
        print("Account: WKMIPQT-ZK38613")
        print("Role requested: NYC_DBT_ROLE")
        print("Database/schema requested: NYC_MOBILITY.DBT_STAGING")
        print("Warehouse parameter: NOT SUPPLIED")
        print("SQL statements executed: 0")
        print("Warehouse start requested: NO")
        return 0
    finally:
        if conn is not None:
            conn.close()
        private_key_der = b""
        encrypted_pem = b""
        passphrase = None


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Do not print key material, passphrases, or connector configuration values.
        print(f"Snowflake authentication check failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
