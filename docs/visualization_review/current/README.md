# NYC Visualization Review Package

This package is a reorganized, review-ready copy of the Looker Studio and Tableau materials supplied on 2026-12-24. Original project files were not modified.

## Folder guide

### `01_Looker_Studio`
- `01_Page_Screenshots`: seven page screenshots, renamed by their page purpose.
- `02_Individual_Page_PDFs`: seven one-page PDF exports, mapped to the same page names.
- `03_Combined_PDFs`: the three combined exports supplied (pages 1–3, pages 1–4, and full pages 1–7).
- `04_Data_Exports`: CSV outputs grouped into Annual TLC 2024, Integrated Q2 2024, and Experimentation Simulation.
- `05_Export_Metadata`: Looker Studio export manifest and input-quality JSON.

### `02_Tableau`
- `01_Dashboard_Exports_SVG`: two original vector dashboard exports.
- `02_Dashboard_Preview_PNG`: convenience previews rendered from those SVGs; the SVGs remain the originals.
- `03_Data_Exports`: CSV outputs grouped by analytical scope.
- `04_Export_Metadata`: Tableau export manifest and input-quality JSON.

### `03_Review_Notes`
- `INITIAL_REVIEW_FINDINGS.md`: first-pass visual and metric review observations.

## Source and integrity notes

- The submitted ZIP contained Windows-style backslash path separators. This package normalizes them into standard folders so paths open correctly on Windows and other systems.
- Both platform export folders contained the same 16 CSV files byte-for-byte (SHA-256 comparison). They are retained separately under each platform to preserve provenance and platform-specific manifest context.
- The original Tableau materials in the ZIP were two SVG dashboard exports, not `.twb` or `.twbx` workbook files. PNG copies are only previews.
- Seven Looker Studio screenshots correspond to seven individual one-page PDFs. The combined PDFs are retained separately rather than treated as additional report pages.
- No source CSV values were edited during packaging.
