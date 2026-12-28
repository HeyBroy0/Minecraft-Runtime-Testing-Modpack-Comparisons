# Agent reference: implementation, data, and tools

Load only when implementing code/workflows, locating data, changing metrics, or evaluating tools. For project scope use [Information.md](../Information.md); for current status use [summary.md](../summary.md).

## Execution map

### Existing dedicated-server workflow

1. [Server build definitions](../configs/server-build-gluon.json) and [suite definition](../configs/server-build-suite.json) pin build inputs and campaign arms.
2. [Pack builder](../scripts/build_server_packs.py) resolves/verifies inputs, builds matched server packs, seeds a shared world, and writes build manifests/runtime matrices.
3. [Matrix validator](../scripts/validate_matrix.py) validates matrix/config contracts.
4. [Scheduler](../scripts/schedule.py) creates randomized paired blocks.
5. [Sequential runner](../scripts/run-schedule.py) executes observations through [server adapter](../adapters/server.py), using a fresh server process/state per observation.
6. [Analyzer](../scripts/analyze.py), [reporter](../scripts/report.py), [reliability study](../scripts/reliability-study.py), and [runner timing](../scripts/runner-timing.py) produce reports and timing estimates.

Keep comparison arms in one job so paired observations use the same assigned runner. Separate Actions jobs do not share a VM.

### Runtime telemetry and CPU scaling

- [Server adapter](../adapters/server.py) handles server lifecycle, readiness, overlays, runtime metadata, structured telemetry collection, warm-up/post-warm-up timing, process snapshots, and result output.
- [Runtime support](../adapters/runtime_support.py) validates runtime telemetry, reads Linux per-thread CPU counters, captures cgroup-v2 quota/cpuset/pressure/throttling data, and rejects insufficient CPU allocation or process affinity.
- [Runtime overlays](../configs/runtime-overlays/) contain candidate-specific C2ME/Async worker settings for levels 1–4.
- [CPU scaling plan](../configs/cpu-scaling-campaign-plan.json) defines three separate candidate workloads and required bridge events/counters/hashes. The plan is not automatically executed merely because it exists.

**Important boundary:** the adapter receives and validates MCRT_TELEMETRY_V1 events; it does not invent AI decisions, random-tick transitions, observer activations, or completed chunk-generation work. The exact-version in-server workload bridge remains a release blocker for those tests.

### Native network harness

- [Java client](../network-driver/src/main/java/org/mcrt/network/Main.java) implements Minecraft 26.3 protocol using MCProtocolLib 26.3-4 (protocol 777).
- [Carpet app](../network-driver/mcrt_telemetry.sc) emits action acknowledgements and MCRT_TICK_V1 tick-time rows.
- [Wrapper](../scripts/run_network_driver.py) checks recent tick telemetry, starts/coordinates the sampler, invokes the Java client, and validates the result.
- [Server sampler](../scripts/network_server_sampler.py) reads Java-process CPU/RSS from Linux /proc, consumes Carpet tick-duration rows, and writes same-window server metrics.
- [Network result contract](../scripts/network_driver_contract.py) validates per-client and aggregate fields.
- [Network plan](../configs/network-test-plan.json) defines client levels 1/5/10 and fail-closed validity thresholds.
- [Driver setup and commands](../network-driver/README.md) has isolated-server configuration and run instructions.

The protocol client is compiled and unit/contract tested. **A real 26.3 server smoke test has not run.** Do not describe the harness as live-validated.

## Source map

| Concern | Canonical paths |
|---|---|
| Actions | .github/workflows/validate.yml, build-and-benchmark-server.yml, reliability-study.yml, benchmark-server.yml |
| Server lifecycle, MSMP, process sampling | adapters/server.py, adapters/minecraft_management.py |
| CPU/cgroup/per-thread/runtime contracts | adapters/runtime_support.py |
| Pack build and hashes | scripts/build_server_packs.py, adapters/pack_hash.py |
| Scheduler and sequential runner | scripts/schedule.py, scripts/run-schedule.py |
| Dispatch | scripts/ai-dispatch-request.py, scripts/dispatch-benchmark.py, scripts/dispatch-reliability-study.py |
| Matrix/campaign validation | scripts/validate_matrix.py, scripts/validate_campaign_plan.py |
| Analysis/reporting | scripts/analyze.py, scripts/report.py, scripts/reliability-study.py, scripts/warmup_analysis.py |
| Runtime CPU and telemetry tests | tests/test_runtime_support.py, tests/test_server_adapter.py, tests/test_runtime_config_validation.py |
| Network implementation/tests | network-driver/, scripts/network_server_sampler.py, scripts/run_network_driver.py, scripts/network_driver_contract.py, tests/test_network_*.py |
| Plans | configs/cpu-scaling-campaign-plan.json, configs/network-test-plan.json |

Inspect current code before editing; this table is a locator, not proof that a code path behaves as described.

## Workflows, dispatch, and permissions

- build-and-benchmark-server.yml: recommended pinned-pack campaign; selected workload IDs can be run without running all workloads.
- reliability-study.yml: one workload across tick-count levels.
- benchmark-server.yml: legacy archive workflow; checked-in matrices contain placeholders and are not campaign-ready.
- validate.yml: CI only; green CI does not imply Minecraft started.
- [AI workflow access](ai-workflow-access.md): request-commit path for integrations without workflow_dispatch access. A new validated ai-dispatch/** request commit starts a real run. Never create one for documentation/code maintenance.

Every Minecraft-capable workflow must retain the live, fail-closed MCRT_GUARDIAN_EULA_APPROVED=true check. See [approval guide](parent-guardian-approval.md). Never grant benchmark jobs broader write permissions than required.

## Data locations and artifact contract

- Committed methods/plans: docs/ and configs/.
- Curated, versioned result reports: results/.
- Generated raw output: GitHub Actions artifacts, normally 90-day retention.
- Typical artifacts: schedule, host fingerprint, build manifest/runtime matrix, per-observation JSON, server logs, execution summary, analysis/work-equivalence report, runner timing, optional JFR.
- Generated server packs and worlds stay on the ephemeral runner; do not upload them.
- Do not put credentials or secrets in tracked config, docs, logs, or artifacts.

## Metric semantics

### Existing server workloads

- TPS is an integer output; derived MSPT as 1000/TPS is a coarse derived value, not a direct high-resolution timer.
- Entity count/entity-ticks and observer placement/acknowledgement are exposure/setup evidence, not direct AI decision/path or redstone pulse counts.
- Force-load acknowledgements and Anvil region-table deltas are not direct timed chunk-generation completion.
- The paired block—not ticks, threads, packets, or samples—is the independent statistical unit.

### Warm-up and CPU attribution

- Runtime protocol: 300 real wall-clock seconds of warm-up, ten 30-second monotonic windows, three consecutive stable windows within 5%, then a separate 120-second real wall-clock post-warm-up measurement in the same process. Minecraft server tick deltas are reported separately; they are not the timer.
- Warm-up collection requires the versioned MCRT_TELEMETRY_V1 event stream, JVM monotonic timestamps, global server tick counters, and direct workload/correctness records. Adapter schema support does not supply a missing server-side emitter.
- Per-thread CPU is Linux /proc thread accounting; cgroup quota/cpuset/pressure/throttling describe runner allocation, not useful work by themselves.

### Network measurements

- Carpet emits MCRT_TICK_V1|epoch_ms|tick|mspt every five server ticks. The sampler deduplicates tick IDs and includes only tick intervals wholly inside the client measurement window; it requires at least 100 MSPT samples.
- Server CPU uses /proc process counters at the client interval boundaries (maximum allowed skew 250 ms). RSS is sampled every 50 ms; reported peak is the maximum observed sample, not an instantaneous kernel high-water mark.
- The client uses the Minecraft 26.3 KeepAlive timestamp on the same host and doubles the elapsed one-way estimate. This is a symmetric-path loopback estimate—not an independently measured client RTT and not internet latency.
- The server sampler, protocol flow, and Carpet app are CI/contract tested, but not live-server smoke tested.

For network design and caveats see [network harness](network-benchmark-harness.md); for exact setup/run steps see [network-driver README](../network-driver/README.md).

## Tool selection

The repository owns its scheduler, pack builder, server adapter, schemas, validation, and analysis. Reuse maintained GitHub Actions for runtime setup/artifact upload. Consider external tools only after exact Minecraft 26.3 + Fabric compatibility, license, dependencies, permissions, reproducibility, and instrumentation overhead are verified. See [GitHub readiness](github-only-readiness.md).
