param(
    [string]$ProjectRoot = (Get-Location).Path,
    [int]$Port = 8501
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $ProjectRoot

$python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Project virtual environment not found: $python"
}

$app = Join-Path $ProjectRoot "streamlit_app.py"
if (-not (Test-Path -LiteralPath $app)) {
    throw "Streamlit entrypoint not found: $app"
}

& $python -m streamlit run $app --server.port $Port
