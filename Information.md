# AI project brief

**Read this file first.** Load only the task-specific reference needed next; do not preload the whole documentation folder.

## Scope

Build reproducible, workload-specific comparisons of pinned Minecraft Fabric dedicated-server configurations. The repository owns pack construction, experimental design, scheduling, server orchestration, validation, telemetry, and analysis.

## Shared rules

1. Compare equivalent completed work. A setup acknowledgement, entity count, force-load result, TPS, or persisted-region delta is not automatically a direct work counter.
2. Pin versions/configs/world inputs. Randomize arms within paired blocks and run them sequentially on one worker. Blocks—not ticks, packets, or samples—are the independent repetitions.
3. Preserve raw observations, invalid reasons, schedules, logs, hashes, and host/runtime metadata. Do not compare absolute timing across different runner hosts.
4. Label evidence **implemented**, **CI-tested**, **live-smoke-tested**, or **measured**. Green CI is not a Minecraft runtime or benchmark result.
5. Keep server simulation, client rendering, integrated-server, and networking as separate experiment classes.
6. Preserve least privilege and the live fail-closed MCRT_GUARDIAN_EULA_APPROVED=true gate. Guardian review/authorization is required. Never bypass it.

## Current branch state

The current PR #11 branch contains the adapter warm-up protocol, cgroup CPU quota/cpuset/affinity preflight, Linux per-thread CPU attribution, pinned C2ME/Async worker overlays, exact-version runtime metadata, MSMP 3.1.0 readiness, and a native Minecraft 26.3 protocol client with Carpet action/tick telemetry and a same-window server sampler. CI passed 160 Python tests and Java 25/Maven packaging. **Live server smoke tests and all new campaigns remain outstanding.** Historical four-workload results are not evidence for the new network or worker-scaling paths. See [summary](summary.md).

## Task router

- Code paths, tool choices, metrics, artifact locations: [agent implementation reference](docs/agent-implementation-reference.md)
- Randomization/statistics: [benchmark protocol](docs/benchmark-protocol.md)
- Existing workload setup/results validity: [multi-workload protocol](docs/multi-workload-benchmarks.md)
- Warm-up windows, real wall-clock timing vs. simulated server ticks, and convergence: [warm-up protocol](docs/warmup-measurement-protocol.md)
- Worker scaling and CPU allocation: [multithreaded protocol](docs/multithreaded-benchmarks.md) · [campaign plan](configs/cpu-scaling-campaign-plan.json)
- Network driver, sampler, and live-test gates: [network harness](docs/network-benchmark-harness.md) · [driver setup](network-driver/README.md)
- AI/manual dispatch and workload subsets: [AI workflow](docs/ai-workflow-access.md) · [GitHub readiness](docs/github-only-readiness.md)
- Authorization: [parent/guardian guide](docs/parent-guardian-approval.md)
- Candidate/version constraints: [mod inventory](docs/mod-inventory.md)
- Current evidence: [results index](results/README.md)
- Rationale/history and documentation upkeep: [design decisions](docs/design-decisions.md) · [documentation maintenance](docs/documentation-maintenance.md)

## Agent operating rule

Verify the relevant code, tests, workflow, and config before changing implementation. Read summary.md for current state and a result report for measured claims. Dispatch only after an explicit user request and all technical/authorization gates pass. A new ai-dispatch/** request commit launches a real workflow.
