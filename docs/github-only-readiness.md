# GitHub-only benchmark readiness

**State (2026-12-26):** the GitHub Actions harness, local Fabric pack builder, and synthetic adapter/unit tests are implemented. Four real Minecraft 26.3 three-arm campaigns have completed on GitHub-hosted runners: two tick-sprint campaigns (9/9 valid observations each) and two four-workload campaigns (36/36 valid observations each). See [tick-sprint results](../results/benchmark-results-2026-12-26.md) and [multi-workload results](../results/benchmark-results-2026-12-26-multi-workload.md).

The 108-observation tick-count/block-count reliability study is implemented but has not yet been executed. A green validation workflow establishes that code/tests/validation passed; it does not, by itself, prove that Minecraft launched or that a benchmark was measured.

## Current GitHub-only path

The recommended workflow is .github/workflows/build-and-benchmark-server.yml. It builds matched baseline/candidate Fabric 26.3 server packs from pinned configuration on an ephemeral Ubuntu 24.04 GitHub-hosted runner, then runs the selected workloads sequentially through the randomized-block harness. The two current build campaigns have completed the four supported workloads: tick-sprint, entity-ai, redstone-clock, and chunk-generation.

The workflow intentionally runs configurations sequentially in one job; it does not fan them out into separate jobs. A later workflow run can be assigned different runner hardware. Hosted-runner measurements do not represent the target Ryzen laptop and do not prove bare-metal identity across runs.

All three Minecraft benchmark workflows (the build-based campaign, reliability study, and legacy dedicated-server workflow) require the standing parent/legal-guardian authorization variable `MCRT_GUARDIAN_EULA_APPROVED=true`. Each workflow reads its current value at the start of every run and proceeds only when it is exactly `true`; changing or deleting the variable blocks subsequent runs. This supports repeated runs without per-run reapproval while preserving the live fail-closed check. See [Parent / Guardian Approval](parent-guardian-approval.md).

## Inputs for the recommended build workflow

1. The parent or legal guardian must review the current [Minecraft EULA](https://www.minecraft.net/en-us/eula) and [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement), review the Minecraft Usage Guidelines where relevant, and authorize the benchmark activity on the minor's behalf. The repository Actions variable must remain set to the exact value `true`; each run checks it again.
2. Choose one of the checked-in campaign definitions: configs/server-build-gluon.json or configs/server-build-suite.json.
3. Select all or a comma-separated subset of the supported workloads, randomized block count, schedule seed, and world seed in the manual workflow.
4. Keep versions and mod inputs pinned. Before changing a pin, verify exact Minecraft 26.3 + Fabric compatibility, dependencies, runtime side, file identity, and whether the candidate changes simulation behavior.
5. Review every raw observation, invalid-run reason, schedule, host fingerprint, and report before interpreting results.

The completed build-based campaigns demonstrate the current path. Another campaign still requires a bounded hypothesis and enough randomized blocks for the intended conclusion.

## Legacy archive-based workflow

The manual workflow .github/workflows/benchmark-server.yml remains available for a complete dedicated-server archive supplied in a matrix. This is a separate route from the repository's pack builder. It is subject to the same live guardian-authorization check before checkout.

Each selected configuration must provide a trusted complete server-pack ZIP or tar archive, including server distribution, mods, configs, and a clean pre-generated world snapshot, with a real SHA-256. The checked-in configs/server-matrix.json and configs/server-matrix-suite.json are templates; placeholder example.invalid URLs and zero hashes are not campaign-ready.

For this workflow, also confirm server_root, start_command, ready_regex, console input/output behavior, and the selected scenario's command/metric regex against a real log from the exact server build. Do not fabricate hashes, infer compatibility from another Minecraft release, or treat a smoke test as a performance result.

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

This is the recommended first campaign after the observer setup correction: six randomized blocks, three configurations, redstone-clock only (18 server runs). It verifies 24 observer placements on every run. To run more workloads, specify `--workloads all` or a comma-separated list. Artifacts are downloaded to `benchmark-artifacts/campaigns/<run-id>/`, even when a workflow fails and uploads diagnostics.

## Dispatch and collect a reliability study

Install and authenticate the GitHub CLI locally (`gh auth login`), then use:

```bash
python scripts/dispatch-reliability-study.py \
  --campaign lithium-vs-gluon \
  --scenario tick-sprint \
  --tick-counts 10000,25000,50000 \
  --repetitions 12 \
  --seed 20261228 \
  --world-seed 20261228
```

The utility dispatches the guarded workflow, identifies the newly created run, waits for completion, and downloads artifacts to `benchmark-artifacts/reliability-study/<run-id>/`. It does not request or store a personal access token, and it never changes the repository approval variable. The workflow itself checks the live `MCRT_GUARDIAN_EULA_APPROVED` value at the start of every run. A current value other than the exact text `true` causes an immediate fail-closed stop.

Use `--scenario entity-ai`, `redstone-clock`, or `chunk-generation` to study another single workload. Do not mix unlike workloads in one precision estimate. For exploratory work, reduce `--repetitions` only to a value at least 3; the recommended default is 12 paired blocks.

## Prebuilt tooling decision

The existing workflow reuses maintained GitHub Actions for checkout, Python, Java, and artifact upload. The repository currently keeps its own small server adapter, randomized scheduler, pack builder, and paired analyzer. External Minecraft benchmark engines are not integrated.

| Tool | Relevant capability | Decision for this project |
|---|---|---|
| [Mc-benchmark](https://github.com/rocky59487/Mc-benchmark) | General client/server benchmark harness, randomized campaigns, analysis, and a Fabric probe adapter. | Not integrated. The inspected adapter targeted Minecraft 1.21.1 rather than 26.3; revalidate version support, Actions behavior, maintenance, and license at any pinned revision. |
| [mc-bench](https://github.com/NONPLAYT/mc-bench) | Dedicated-server workload and measurement tools for Paper-family servers. | Useful workload ideas, not a Fabric drop-in option. |
| [MC-Runtime-Test](https://github.com/headlesshq/mc-runtime-test) | Headless client launch and GameTest execution. | Possible future functional/client automation, not server performance/load generation. Recheck current version support. |
| [Fabric Carpet](https://github.com/gnembon/fabric-carpet) | Controlled-world and server command tooling. | Potential workload dependency; pin and verify the exact 26.3-compatible release and keep it identical across arms. |

The least risky current path is to retain the small repository-owned orchestration/analysis layer and integrate upstream tools only after exact Fabric 26.3 compatibility and hosted-runner behavior are demonstrated.

## What the artifact contains

A completed campaign artifact should contain:

- schedule.json: seed, block order, configuration/workload order, and run IDs.
- results/raw/host-info.json: runner and runtime fingerprint.
- results/raw/r*.json: one record per attempted run, including validity and failure reason.
- results/raw/r*.server.log: server console output for each attempt that started a process.
- results/raw/execution-summary.json: planned, successful, and failed run counts.
- results/analysis.json and, where produced, results/analysis.md: valid sample counts, per-configuration statistics, paired block differences, and invalid-run reasons.
- For build-based runs: runner timing, build manifest, generated runtime matrix, and optional JFR profiles if enabled.

The artifact is evidence for review, not a substitute for the raw data. The workflow uses 90-day Actions artifact retention. Server packs and generated worlds remain local to the temporary runner and are not uploaded.
