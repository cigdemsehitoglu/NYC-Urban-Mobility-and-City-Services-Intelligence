# AI-assisted dashboard workflow

AI should reduce repetitive layout/formula work, not decide what the data proves.

1. Give the assistant `METRIC_DICTIONARY.md`, `DASHBOARD_BLUEPRINT.md`, the export manifest and the relevant field list.
2. Ask for a chart inventory, formulas and short insight captions constrained to verified metrics.
3. Paste formulas into Data Studio only after checking each field's type and aggregation.
4. Ask the assistant to review the final report against the checklist in `docs/DASHBOARD_BLUEPRINT.md`.
5. Never ask AI to make causal claims from observational Gold facts. Keep Q2 and annual scopes separate.

There is no claim that AI automatically publishes a Data Studio report. Final connector and page creation uses the browser editor; the included prompts make that work much faster.
