# Quick start — tableau

1. Extract this ZIP.
2. Run `scripts\Test-Pack.ps1` to verify the packaged files.
3. Open PowerShell 5.1.
3. Run `scripts\Prepare-Data.ps1` with the project root.
4. Save the printed versioned output path.
5. Run `scripts\Test-Exports.ps1 -ExportDirectory <path> -PythonExe <project>\.venv\Scripts\python.exe`.
6. Build the dashboard using the tool-specific README and blueprint.

The exporter expects the audited project Gold path and does not modify Gold/Silver or connect to warehouses.
