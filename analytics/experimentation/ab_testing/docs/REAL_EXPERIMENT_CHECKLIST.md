# Checklist before a real field A/B test

A simulation is not permission to change real transport operations. The following items must be completed and approved before a field experiment is described as live or causal.

## Intervention and governance
- [ ] Specify the exact operational intervention and the mechanism by which it could change the outcome.
- [ ] Obtain city/operator, legal, privacy, safety and operational approvals as applicable.
- [ ] Define eligible zones, dates, exclusions and rollback conditions.
- [ ] Confirm the intervention is safe and does not unfairly reduce service access.

## Design
- [ ] Decide whether pickup-zone randomization is valid despite spillovers; consider larger clusters or a switchback design if not.
- [ ] Pre-register primary outcome, direction, alpha, target power, MDE, analysis window and stopping rule.
- [ ] Calculate sample size using a variance estimate and an explicit design-effect/cluster adjustment.
- [ ] Specify random seed, assignment generation, allocation concealment and treatment exposure logging.
- [ ] Define contamination, non-compliance, crossover and missing-data handling.

## Measurement
- [ ] Instrument actual assignment and exposure timestamps.
- [ ] Capture outcomes at the correct randomized-unit/time grain.
- [ ] Select primary and guardrail outcomes that reflect service quality (for example waiting time, pickup completion, cancellation, safety or access) where legitimately measurable.
- [ ] Confirm metrics are consistently measured in both arms.
- [ ] Validate source lineage, completeness and late-arriving data rules.

## Analysis and reporting
- [ ] Freeze an analysis plan before unblinding outcomes.
- [ ] Use intention-to-treat as the primary analysis where appropriate.
- [ ] Account for clustering, repeated observations, seasonality and spillover.
- [ ] Report effect sizes and confidence intervals, not p-values alone.
- [ ] Report attrition, non-compliance, protocol deviations and guardrails.
- [ ] Preserve code version, configuration, assignment file, input hashes and results.

## Publication language
- [ ] Do not say “A/B test executed” until actual assignment, exposure and outcomes have been recorded.
- [ ] Do not claim causal impact unless the design and data support that inference.
- [ ] Clearly distinguish planned, simulated, running and completed statuses.
