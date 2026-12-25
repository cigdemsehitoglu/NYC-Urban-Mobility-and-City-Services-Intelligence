# Metabot and local Ollama setup

1. Start Metabase locally and complete the one-time admin setup.
2. Confirm the SQLite database is connected and its tables are scanned.
3. Install/run Ollama separately if you want local AI. Do not install a model blindly: check RAM/VRAM and pick a model that exposes at least a 16,384-token context window.
4. In Metabase Admin/AI settings, choose the Ollama provider. API base URL: `http://localhost:11434/v1`. Metabase documents `MB_LLM_ALLOWED_NETWORKS=allow-all` for an Ollama server on the same machine; use this only in the local process and do not expose Metabase publicly.
5. Confirm a test prompt can see the connected database metadata. AI should only query the SQLite analytics snapshot.
6. Paste `ai_prompts/METABOT_BUILD_DASHBOARDS.md` and ask Metabot to build one dashboard at a time.
7. Inspect every generated SQL query and compare metrics with `METRIC_DICTIONARY.md`.

AI can generate wrong SQL or misinterpret a metric. Never accept a chart without checking its grain, filters, row counts and date scope. Metabot does not replace the source audit.
