# Design decisions and project history

This is the concise record of accepted cross-cutting decisions and the PR sequence that introduced them. It is not a substitute for current code, task protocols, or result reports.

## Accepted decisions

1. **One canonical repository and implementation line.** Merge completed code through main; keep one consolidated open PR for a related proposal. PR #11 is the current open draft. Avoid parallel code branches/PRs for the same feature.
2. **Hosted-runner comparisons are within-campaign comparisons.** Ephemeral GitHub runners may differ between workflow runs. Keep paired arms in one job/host; do not present hosted results as local-PC performance.
3. **Randomized paired blocks are the replication unit.** Ticks, packets, thread samples, and JFR events are within-run observations, not independent benchmark repetitions.
4. **Correctness precedes speed.** Check fixture identity, completed work, final state, and hashes. Successful setup commands do not prove the intended game work happened.
5. **Preserve evidence and invalidity.** Keep schedules, raw observations, logs, hashes, build/host metadata, and invalid reasons. Do not upload generated worlds or complete server packs.
6. **Separate experiment classes.** Dedicated-server simulation, client rendering, integrated-server play, and network client load answer different questions and need separate workloads/results.
7. **Do not overstate proxies.** Entity-ticks are exposure, not AI decisions; placement/force-load acknowledgements are setup, not redstone or chunk-throughput counters; TPS-derived MSPT is not a precise timer.
8. **Warm-up and steady state are distinct.** Use ten 30-second windows in a fixed 300-second workload warm-up, three consecutive windows within 5% for convergence, then a separate 120-second post-warm-up interval in the same process. Early convergence does not shorten exposure.
9. **Worker setting is not CPU allocation.** Validate effective worker count and Linux cgroup quota/cpuset/process affinity independently. Reject under-provisioned observations rather than silently oversubscribing.
10. **Native protocol, not TCP-only load.** A network client must complete the exact Minecraft login/config/play handshake, Player Loaded, and acknowledged game actions. A connected socket is not a Minecraft client.
11. **Loopback offline mode is isolated.** Synthetic offline identities are allowed only on a disposable server bound to loopback; never expose it to LAN/public networks or reuse it as a normal performance pack.
12. **Server network telemetry shares the measured interval.** CPU boundaries come from an atomic client marker; MSPT samples must be complete ticks inside that interval; RSS is reported as a sampled peak with interval disclosed.
13. **Report RTT limitations.** The same-host KeepAlive timestamp produces a symmetric-path loopback estimate, not independently timed client RTT or internet latency.
14. **Authorization remains fail-closed.** Every Minecraft-capable workflow must check the live MCRT_GUARDIAN_EULA_APPROVED variable and stop unless exactly true. A variable is an operational gate, not proof of legal acceptance. Never bypass it.
15. **Dispatch is execution.** A fresh validated ai-dispatch/** request commit starts a real benchmark. Keep request branches one-use, include the request in the artifact, and retain failed/blocked requests for diagnosis.
16. **Select workloads explicitly.** Keep support for one or more workload IDs and single-scenario reliability studies. Do not force every campaign to run all workloads.

## Why key methods changed

- **PR #5:** graceful stop-starting deadline added because a hard Actions timeout can kill an observation and lose final artifact upload. The runner finishes any in-flight observation, checkpoints partial results, and distinguishes skipped from failed work.
- **PR #6:** redstone setup changed from fixed-window log collection to bounded exact acknowledgements after a timing race. This fixed setup validation, not direct redstone throughput measurement.
- **PR #9:** block-aware diagnostics and CPU/runner analyses were consolidated after earlier PR #7 and #8 iterations were closed. This kept one reviewed implementation rather than multiple overlapping drafts.
- **PR #10:** warm-up analysis and warm-up/parallel/network workload designs were merged. The timing model separates startup, warm-up kinetics, and post-warm-up work; design schemas alone were not treated as live integration.
- **PR #11:** adapter/runtime hardening and the native 26.3 network harness were added. The changes moved beyond a schema-only network proposal by adding MCProtocolLib, Carpet acknowledgements/tick sampling, MSMP readiness, and same-window CPU/RSS/MSPT collection. Live server checks remain a deliberate gate.

## PR history

| PR | Outcome | Main contribution |
|---|---|---|
| [#1](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/1) | Merged | Pinned server-pack build, archive adapter, matched world, artifact policy, authorization gate. |
| [#2](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/2) | Merged | Workload set, process/host telemetry, paired analysis, reliability design. |
| [#3](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/3) | Merged | AI request-commit dispatch route for integrations without workflow-dispatch permission. |
| [#4](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/4) | Merged | Individual-mod reliability sweep and work-equivalence checks. |
| [#5](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/5) | Merged | Graceful campaign cutoff and partial-result checkpoint/artifact preservation. |
| [#6](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/6) | Merged | Redstone setup acknowledgement race fix and cgroup-v2 runner telemetry. |
| [#7](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/7) / [#8](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/8) | Closed, unmerged | Superseded iterations of the diagnostics/multithread proposal. |
| [#9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) | Merged | Consolidated block-aware diagnostics and multithread workload design. |
| [#10](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/10) | Merged | Warm-up analysis, candidate workload plans, and network test design. |
| [#11](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/11) | Open draft | Runtime telemetry/preflight, worker overlays, MSMP readiness, native 26.3 protocol client, and same-window network server sampler. |

As checked for this update, PRs #1–#6 and #9–#10 are merged; #7–#8 are closed without merge; #11 is the sole open draft. Verify GitHub state before treating this table as current later.
