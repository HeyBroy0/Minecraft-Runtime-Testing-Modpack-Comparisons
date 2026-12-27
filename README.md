# Minecraft Runtime Testing & Modpack Comparisons

A reproducible laboratory for comparing Minecraft Fabric dedicated-server configurations under controlled workloads. The project prioritizes equivalent work, paired randomized runs, correctness checks, and inspectable evidence over simple TPS/MSPT rankings.

## Runtime readiness status

The adapter-side warm-up collector, pinned C2ME/Async configuration overlays, startup worker-count verification, cgroup CPU preflight, per-thread CPU attribution, and runtime metadata checks are implemented and covered by the Python validation workflow. The Minecraft campaigns are **not ready to run**: no checked-in in-server bridge emits the required direct workload counters, correctness barriers, and result hashes, and no protocol-aware Minecraft client driver exists. The legacy entity-AI, redstone-clock, and chunk-generation server-matrix scenarios are blocked by the adapter until these integrations exist. CI validates harness code and configuration contracts only; it is not a Minecraft runtime smoke test. The manual benchmark workflow's EULA/guardian approval gate remains mandatory.

See [runtime adapter contract](docs/runtime-adapter-contract.md), [warm-up measurement protocol](docs/warmup-measurement-protocol.md), [CPU scaling campaign plan](configs/cpu-scaling-campaign-plan.json), and [network test plan](configs/network-test-plan.json).

## Start here

- **AI agents:** [Information.md](Information.md) is the compact scope/principles brief and task router.
- **Current implementation:** [summary.md](summary.md) records implemented components, limitations, and remaining work.
- **Documentation map:** [docs/README.md](docs/README.md) routes to task-specific implementation and protocol references.
- **Measured evidence:** [results/README.md](results/README.md) links curated reports and source Actions artifacts.

## Current implementation

The repository owns a matched server-pack builder, randomized paired-block scheduler, isolated server runner, workload setup/validation, process and host telemetry, and paired analysis/reporting. Four dedicated-server workload classes are implemented: tick-sprint, entity-AI, redstone-clock, and chunk-generation. Each observation launches a fresh server process; comparison arms run sequentially on the same hosted worker.

The pipeline has been exercised across all four workloads. Setup acknowledgements and declared work checks are enforced, but some physical work counters remain proxies rather than direct measurements. See [current status](summary.md) and [results](results/README.md).

## Workflows

| Workflow | Purpose |
|---|---|
| .github/workflows/build-and-benchmark-server.yml | Build matched server packs and run selected workloads. |
| .github/workflows/reliability-study.yml | Measure repeatability across workload duration and paired-block count. |
| .github/workflows/benchmark-server.yml | Legacy archive-based server workflow; checked-in example matrix is a template. |
| .github/workflows/validate.yml | Run code and harness validation. |

For a local deterministic schedule, use Python 3.11+:
`python scripts/schedule.py --matrix configs/example-matrix.json --repetitions 5 --seed 20261226 --output schedule.json`

For campaign execution, read the task-specific guide first. An AI-connected integration can use the validated request-commit route in [AI workflow access](docs/ai-workflow-access.md); creating that request starts a real benchmark.

## Experimental constraints

Keep dedicated-server, client rendering, integrated-server, networking, and functional tests as separate test classes. Compare arms within the same campaign/host; retain raw evidence and invalid-run reasons. Do not compare absolute measurements across different hosted CPU models.

**Authorization is mandatory.** A parent/legal guardian must review the applicable Minecraft/Microsoft terms and authorize the activity. Every benchmark workflow checks the live repository Actions variable MCRT_GUARDIAN_EULA_APPROVED and proceeds only when its value is exactly true. See [Parent / Guardian Approval](docs/parent-guardian-approval.md). Never bypass this gate.

## Repository map

`adapters/` — server execution adapter · `configs/` — pinned matrices and build definitions · `scripts/` — schedulers, pack builder, analysis and dispatch tools · `tests/` — validation · `.github/workflows/` — CI and benchmark workflows · `docs/` — task-specific instructions and technical references · `results/` — curated, versioned reports.
