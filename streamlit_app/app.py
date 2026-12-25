from __future__ import annotations

import runpy
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAIN_ENTRYPOINT = PROJECT_ROOT / "streamlit_app.py"

if not MAIN_ENTRYPOINT.is_file():
    raise FileNotFoundError(
        f"Main Streamlit entrypoint was not found: {MAIN_ENTRYPOINT}"
    )

project_root_string = str(PROJECT_ROOT)
if project_root_string not in sys.path:
    sys.path.insert(0, project_root_string)

runpy.run_path(str(MAIN_ENTRYPOINT), run_name="__main__")
