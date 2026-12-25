# ADR-001: Use an ephemeral kind cluster in GitHub Actions

- **Status:** Accepted for the portfolio implementation
- **Date:** 2026-12-22

## Context

A persistent managed Kubernetes cluster would require account onboarding and could introduce billing or capacity risk. The project must not require payment-card registration or paid cloud infrastructure. Local Windows virtualization is also intentionally avoided.

## Decision

Use a standard GitHub-hosted Linux runner to create a temporary Kubernetes cluster with `kind`. Build/load the project image, apply manifests, execute workload tests, collect evidence, and delete the cluster in the same workflow.

## Consequences

Positive:
- Runs against a real Kubernetes API server and node container runtime.
- Does not require a paid, persistent cluster.
- Keeps cluster lifecycle reproducible and disposable.
- Avoids WSL, Hyper-V, and Docker Desktop on the Windows development machine.

Limitations:
- The cluster is single-node and short-lived.
- It does not demonstrate a managed control plane, multi-node scheduling, cloud networking, or cloud CSI storage.
- All required inputs and outputs must be transferred into/out of the runner/cluster during one workflow.
- GitHub Actions usage is subject to repository and account limits.

## Rejected alternatives

- **OCI OKE:** not selected because the user does not want to enter payment-card details or create cloud resources.
- **Local kind on Windows:** not selected because it would require a local container runtime/virtualization setup that the project is avoiding.
- **Static YAML-only validation:** insufficient as the final target because it does not execute workloads on a Kubernetes cluster.
