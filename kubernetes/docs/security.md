# Kubernetes Security Baseline

## Current baseline

The existing namespace/Job manifests establish a restricted starting point:

- Pod Security Admission labels are applied to the project namespace.
- Containers run as non-root UID/GID 10001.
- `seccompProfile.type` is `RuntimeDefault`.
- Privilege escalation is disabled.
- Linux capabilities are dropped.
- The root filesystem is read-only.
- Service-account token automount is disabled for the current Job.
- CPU and memory requests/limits are declared.

The existing integration-test Job's resource settings are for the small test harness only. They must not be copied to the real ETL Job without measurement.

## Configuration and secrets

- ConfigMaps contain non-sensitive settings only.
- Do not commit real Secret manifests, `.env` files, API keys, passwords, tokens, or private keys.
- Kubernetes Secret data is not automatically equivalent to encrypted-at-rest secret management. Follow the official Secret guidance and use least privilege.
- When a real external credential is required, source it from GitHub Actions secrets and create the Kubernetes Secret at workflow runtime. Do not print it in logs or expose it as a command-line argument.
- The current TLC ETL is not known to require a credential for its local processing. Do not invent a secret merely to populate a manifest.

## Runtime hardening checklist

- [ ] Non-root user and group verified inside the built image.
- [ ] Read-only root filesystem tested; only declared writable mounts are used.
- [ ] `allowPrivilegeEscalation: false`.
- [ ] `capabilities.drop: ["ALL"]`.
- [ ] RuntimeDefault seccomp profile.
- [ ] No privileged containers or host PID/network/IPC namespaces.
- [ ] No unnecessary service-account token.
- [ ] CPU, memory, ephemeral storage, and Job deadline are measured and bounded.
- [ ] Secret values are not committed, logged, or placed in image layers.
- [ ] NetworkPolicy is not claimed as enforced until the cluster's CNI is verified to enforce it.
- [ ] Image tags are deterministic; immutable digests are preferred for release evidence.

## kind-specific caveat

The CI cluster is disposable and single-node. It is useful for workload and API integration tests, but it does not prove production-grade network isolation, HA, node failure tolerance, or cloud storage behavior.
