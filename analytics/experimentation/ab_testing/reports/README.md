# A/B simulation output directory

The runner creates a unique UTC run folder under `reports/ab_testing/`. No result files are included in the package because the NYC Gold Parquet input has not yet been run through this module.

A run is considered complete only when the output folder contains the run manifest, input-quality report, assignment file, primary estimate, permutation result, power curve and summary. Results must retain the simulation-only claim boundary.
