# GitHub-only benchmark readiness

**Current evidence (2026-12-27):** the 108-observation reliability study completed 108/108 runs; the 11-configuration tick-sprint, entity-AI, and chunk-generation screens each completed 396/396 observations and declared work checks; corrected redstone setup smoke completed 99/99. The smoke verifies declared placement/force-load/tick acknowledgements, not direct redstone pulse throughput. See [project status](../summary.md) and [results](../results/README.md).

This guide covers local GitHub CLI and manual/archive workflows. Recheck the current status and user blocklist before dispatch. A green validation workflow proves code/tests passed, not that Minecraft launched or a benchmark was valid.

## Current GitHub-only path

The recommended workflow is `.github/workflows/build-and-benchmark-server.yml`. It builds matched baseline/candidate Fabric 26.3 server packs from pinned config on an ephemeral Ubuntu 24.04 GitHub-hosted runner, then runs selected workloads sequentially through the randomized-block harness.

Configurations intentionally run sequentially in one job. Do not fan comparison arms into separate jobs: they would receive different runner VMs. A later workflow run may receive different hardware; hosted measurements do not represent a target Ryzen laptop or prove bare-metal identity across runs.

All Minecraft-capable workflows require the live parent/legal-guardian authorization variable `MCRT_GUARDIAN_EULA_APPROVED=true`. Every run checks its current value and proceeds only when it is exactly `true`. Changing/deleting it blocks subsequent runs. See [Parent / Guardian Approval](parent-guardian-approval.md).

**Krypton remains user-blocked** and is excluded from active build profiles. PR #9 merged; verify the current config's `excluded_candidates` and active profiles before dispatch. Do not reintroduce Krypton without explicit user authorization.

## Inputs for the recommended build workflow

1. The parent/legal guardian must review the current [Minecraft EULA](https://www.minecraft.net/en-us/eula), [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement), and [Minecraft Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines) where relevant, then authorize the activity. The repository variable must remain exactly `true`; every run checks it again.
2. Choose a checked-in campaign definition: `configs/server-build-gluon.json` or `configs/server-build-suite.json`. Respect the Krypton block above.
3. Select workloads, randomized block count, schedule seed, and world seed in the manual workflow.
4. Keep versions/mod inputs pinned. Before changing a pin, verify exact Minecraft 26.3 + Fabric compatibility, dependencies, runtime side, file identity, and behavior changes.
5. Review raw observations, invalid reasons, schedule, host fingerprint, work-equivalence audit, and report before interpretation.

The corrected redstone smoke test supports moving to a larger paired campaign only after selecting an explicit hypothesis and adequate block count. The smoke is a setup check, not a redstone throughput result.

## Legacy archive-based workflow

The manual `.github/workflows/benchmark-server.yml` accepts a matrix with trusted full server-pack ZIP/tar URLs and real SHA-256 hashes. Each archive must include the server distribution, mods, configs, and a clean pre-generated world snapshot. The checked-in `configs/server-matrix.json` and `configs/server-matrix-suite.json` are templates; placeholder `example.invalid` URLs and zero hashes are not campaign-ready.

Confirm `server_root`, `start_command`, `ready_regex`, console input/output behavior, and the selected scenario's command/metric regex against a real log from the exact server build. Do not fabricate hashes or infer compatibility from another Minecraft release.

## Dispatch a standard multi-workload campaign

With GitHub CLI installed and authenticated locally (`gh auth login`), run:

```bash
python scripts/dispatch-benchmark.py \
  --campaign lithium-vs-gluon \
  --workloads redstone-clock \
  --repetitions 6 \
  --seed 20261229 \
  --world-seed 20261229
```

This example requests six randomized blocks, three configurations, and redstone-clock only (18 server runs). Every run checks the declared 24 observer placements. Use `--workloads all` or a comma-separated list to select more workloads. Artifacts are downloaded to `benchmark-artifacts/campaigns/<run-id>/`, including diagnostics when a workflow fails.

## Dispatch and collect a reliability study

```bash
python scripts/dispatch-reliability-study.py \
  --campaign lithium-vs-gluon \
  --scenario tick-sprint \
  --tick-counts 10000,25000,50000 \
  --repetitions 12 \
  --seed 20261228 \
  --world-seed 20261228
```

The utility dispatches the guarded workflow, identifies the new run, waits for completion, and downloads artifacts to `benchmark-artifacts/reliability-study/<run-id>/`. It does not request/store a personal access token or change the approval variable. Use `entity-ai`, `redstone-clock`, or `chunk-generation` for another single workload. Do not combine unlike workloads in one precision estimate; use at least three paired blocks for exploratory analysis (12 is the recommended default).

## Tooling decision

The current workflow reuses maintained GitHub Actions for checkout, Python, Java, and artifact upload. The repository retains its own pack builder, adapter, scheduler, and paired analyzer. External engines are not integrated.

| Tool | Relevant capability | Decision |
|---|---|---|
| [Mc-benchmark](https://github.com/rocky59487/Mc-benchmark) | General client/server harness, randomized campaigns, analysis, Fabric probe. | Inspected adapter targeted 1.21.1; revalidate exact version, Actions behavior, maintenance, and license. |
| [mc-bench](https://github.com/NONPLAYT/mc-bench) | Dedicated-server workload and measurement tools for Paper-family servers. | Workload ideas, not a Fabric drop-in. |
| [MC-Runtime-Test](https://github.com/headlesshq/mc-runtime-test) | Headless client launch and GameTest. | Possible future functional/client automation, not server load generation. |
| [Fabric Carpet](https://github.com/gnembon/fabric-carpet) | Controlled-world and server commands. | Potential utility; pin a compatible 26.3 build and keep it common across arms. |

The current least-risk route is to retain the small repository-owned orchestration/analysis layer and integrate upstream tools only after exact Fabric 26.3 and hosted-runner behavior are demonstrated.

## Artifact contents

A completed campaign artifact may contain:
- `schedule.json`: seed, block/config/workload order, and run IDs.
- `results/raw/host-info.json`: runner/runtime fingerprint.
- `results/raw/r*.json`: attempted observations, validity, and failure reasons.
- `results/raw/r*.server.log`: server console output for attempts that started.
- `results/raw/execution-summary.json`: planned/successful/failed/skipped counts.
- `results/analysis.json` and, for build campaigns, `results/analysis.md`: statistics, paired block differences, invalid reasons, and work audit.
- Build manifest, generated runtime matrix, runner timing, and optional JFR profiles.

Artifacts use 90-day retention. They are evidence for review, not a substitute for raw data. Server packs and generated worlds remain on the temporary runner and are not uploaded.
