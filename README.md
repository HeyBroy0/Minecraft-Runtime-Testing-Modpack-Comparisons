# Minecraft Runtime Testing & Modpack Comparisons

A reproducible test harness for comparing pinned Minecraft Fabric dedicated-server configurations. It emphasizes equivalent completed work, randomized paired blocks, correctness checks, and auditable evidence—not TPS rankings alone.

## Start here

- **AI agents:** [Information.md](Information.md) — compact scope, shared rules, and task router.
- **Current state:** [summary.md](summary.md) — implementation status, evidence, and blockers.
- **Documentation map:** [docs/README.md](docs/README.md) — task-specific technical references.
- **Measured evidence:** [results/README.md](results/README.md) — committed reports and source Actions artifacts.

## Project status

The existing four-workload server pipeline has been exercised in hosted campaigns. The current PR #11 branch adds fail-closed runtime telemetry, CPU-allocation and worker verification, warm-up collection, and a native Minecraft 26.3 loopback client plus server-side sampling. These new runtime paths pass CI but have **not** passed live-server integration smoke tests. No multithreaded or network capacity campaign is cleared to run.

CI validates code, schemas, fixtures, and packaging. It does not prove a Minecraft server/client integration works or that a campaign produces valid measurements. See [current status](summary.md).

## Workflows

| Workflow | Purpose |
|---|---|
| [.github/workflows/validate.yml](.github/workflows/validate.yml) | Code, schema, and test validation. |
| [.github/workflows/build-and-benchmark-server.yml](.github/workflows/build-and-benchmark-server.yml) | Build pinned packs and run selected server workloads. |
| [.github/workflows/reliability-study.yml](.github/workflows/reliability-study.yml) | Compare repeatability across workload durations and paired blocks. |
| [.github/workflows/benchmark-server.yml](.github/workflows/benchmark-server.yml) | Legacy archive-based server workflow. |

The multi-workload workflow supports selecting individual workload IDs; it does not require running every workload. AI-connected integrations can use the request-commit route when they cannot call the workflow_dispatch API. Read [AI workflow access](docs/ai-workflow-access.md) before creating a request branch: the commit starts a real benchmark.

## Experimental rules

Keep dedicated-server, client-rendering, integrated-server, and network tests separate. Pin every input, compare arms within the same campaign/host, retain invalid attempts and raw evidence, and never interpret proxy counters as direct completed work.

**Authorization is mandatory.** A parent/legal guardian must review the applicable terms and authorize Minecraft activity. Each Minecraft-capable workflow checks the live MCRT_GUARDIAN_EULA_APPROVED Actions variable and fails closed unless it is exactly true. Never bypass or modify this gate. See [parent/guardian approval](docs/parent-guardian-approval.md).

## Repository map

- adapters/ — server lifecycle, runtime checks, telemetry collection.
- configs/ — pinned pack definitions, workload plans, runtime overlays.
- scripts/ — build, scheduling, dispatch, analysis, and network sampling.
- network-driver/ — native 26.3 protocol client and Carpet bridge.
- .github/workflows/ — validation and benchmark workflows.
- docs/ — task-specific methods, implementation map, and decisions.
- results/ — committed reports; raw runs remain in Actions artifacts.
