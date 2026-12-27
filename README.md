# Minecraft Runtime Testing & Modpack Comparisons

A reproducible laboratory for comparing Minecraft Fabric dedicated-server configurations under controlled workloads. The project prioritizes equivalent work, paired randomized runs, correctness checks, and inspectable evidence over simple TPS/MSPT rankings.

## Start here

- **AI agents:** [Information.md](Information.md) is the compact project brief. It routes to task-specific references.
- **Project status:** [summary.md](summary.md) tracks implementation, completed campaigns, active runs, and remaining work.
- **Documentation map:** [docs/README.md](docs/README.md) explains which reference to load for each task.
- **Measured campaigns:** [results/README.md](results/README.md) links curated reports and raw Actions artifacts.

## Current implementation

The current benchmark target is Minecraft 26.3 / Fabric Loader 0.20.1 / Java 25 on ephemeral GitHub Actions runners. The harness builds matched server packs, runs four selectable dedicated-server workloads, starts a fresh server process for each observation, randomizes configurations within paired blocks, validates setup work, captures process telemetry, and produces paired analysis.

Historical four-workload runs completed, but their redstone setup was invalid because the observer positions were not loaded. Corrected setup validation is implemented; see the [results](results/README.md) and [status](summary.md). The reliability study has completed 108/108 runs with no failures; see the [report](results/reliability-study-2026-12-27.md).

## Workflows

| Workflow | Purpose |
|---|---|
| .github/workflows/build-and-benchmark-server.yml | Build matched Fabric baseline/candidate packs and benchmark them. |
| .github/workflows/reliability-study.yml | Measure precision/cost trade-offs across sprint lengths and paired-block counts. |
| .github/workflows/benchmark-server.yml | Legacy archive-based server workflow; checked-in example matrix is a template. |
| .github/workflows/validate.yml | Run the code and harness validation suite. |

For a local deterministic schedule, use Python 3.11+ and run: python scripts/schedule.py --matrix configs/example-matrix.json --repetitions 5 --seed 20261226 --output schedule.json

For actual campaign execution, use the relevant workflow and read its task-specific guide first. An AI-connected integration can use the validated request-commit route in [AI workflow access](docs/ai-workflow-access.md); creating that request starts a real benchmark.

## Experimental constraints

Keep dedicated-server, client rendering, integrated-server, networking, and functional tests as separate test classes. Compare arms only within the same campaign/host; retain raw evidence and invalid-run reasons. Do not compare absolute measurements across different hosted CPU models.

**Authorization is mandatory.** A parent/legal guardian must review the applicable Minecraft/Microsoft terms and authorize the activity. Every benchmark workflow checks the live repository Actions variable MCRT_GUARDIAN_EULA_APPROVED and proceeds only when its value is exactly true. See [Parent / Guardian Approval](docs/parent-guardian-approval.md). Never bypass this gate.

## Repository map

adapters/ — server execution adapter · configs/ — pinned matrices and build definitions · scripts/ — schedulers, pack builder, analysis and dispatch tools · tests/ — validation · .github/workflows/ — CI and benchmark workflows · docs/ — task-specific instructions and technical references · results/ — curated, versioned reports.
