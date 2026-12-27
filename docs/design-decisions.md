# Design decisions and discussion record

This file consolidates consequential decisions and implementation provenance from pull requests. It is a decision index, not a substitute for source code or task-specific protocols.

## Accepted decisions on main

1. **GitHub-hosted execution is the current benchmark platform.** Use ephemeral hosted runners; local hardware, rendering, integrated-server, and client tests remain separate classes. Hosted results do not predict a local PC.
2. **Compare matched arms within one experimental session.** Pin baseline/candidate inputs and a common seeded world where applicable. Randomize order within blocks, execute arms sequentially on one worker, and create a fresh server process/state per observation.
3. **Blocks are the independent repetition unit.** Preserve within-block pairs and raw observations; ticks, JFR events, and thread samples are not independent repetitions. Keep unlike workloads and separate campaign hosts distinct.
4. **Correctness precedes performance interpretation.** Validate setup and required work. Historical redstone observations failed because observer positions were unloaded; an old villager spread selector matched no entities despite successful fixed-grid summons. Do not trust command success alone.
5. **Describe counters honestly.** Derived MSPT from integer TPS is not a high-resolution timer. Entity-tick, observer-tick, force-load, and persisted-region values are proxies unless directly instrumented. JFR is optional and excluded from primary runs to avoid profiling overhead.
6. **Keep generated packs/worlds out of uploaded artifacts.** Upload measurements, logs, schedules, host/build metadata, reports, and optional diagnostics—not Minecraft server binaries, modded packs, or generated worlds.
7. **Guardian authorization is a live fail-closed per-run gate.** Every workflow that can launch Minecraft reads `MCRT_GUARDIAN_EULA_APPROVED` and stops unless its current value is exactly `true`. This is not proof of legal acceptance and must not be bypassed.
8. **AI push-dispatch is an execution API.** A new `ai-dispatch/**` request branch with the validated request file starts a real workflow. Use only after an explicit request to launch a campaign; do not add unrelated files or change code on that branch.
9. **Partial campaigns remain auditable.** Stop starting new observations before the hard job timeout, allow an in-flight observation to finish, checkpoint the execution summary, and distinguish skipped observations from failed attempts.
10. **Redstone setup is acknowledgement-driven.** The merged PR #6 replaced fixed-window output collection with bounded waits for exact setup acknowledgements; require 24 observer placements and acknowledgement of 25 force-loaded chunks. This validates declared setup, not pulse throughput.
11. **Runner pressure is measured at the cgroup boundary.** PR #6 added cgroup-v2 CPU quota/cpuset, usage/throttling, CPU pressure, memory limit/use, and memory-event telemetry. Keep it separate from process-tree and per-thread accounting.\n12. **Cross-domain combinations require explicit opt-in.** The scheduler excludes configurations marked `requires_explicit_interaction` by default; only a reasoned interaction hypothesis should invoke `--include-interactions`. Avoid a full Cartesian product.\n13. **AI context is task-scoped, not append-only.** An earlier repository convention proposed creating extra context files instead of updating the main brief. That was superseded by the consolidated `Information.md` entry point and task-routed references: update canonical documents and preserve implementation history in `docs/`, not parallel progress/context files.

## Discussion and implementation provenance

- [PR #1 — GitHub-only benchmark readiness](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/1): pinned Fabric pack build, archive adapter, matched seeded world, artifact policy, and guardian gate.
- [PR #2 — precise measurements and concurrent Gluon campaigns](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/2): four workloads, telemetry, paired analysis, reliability design, and historical setup audit.
- [PR #3 — AI-accessible benchmark workflow dispatch](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/3): validated push-request route for integrations that cannot invoke workflow_dispatch.
- [PR #4 — workload and individual-mod reliability sweep](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/4): multi-profile campaign design and work-equivalence checks.
- [PR #5 — preserve partial results before Actions timeout](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/5): graceful cutoff, atomic execution-summary checkpoints, and raw-artifact preservation.
- [PR #6 — redstone setup race and runner telemetry](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/6): acknowledgement-driven setup and cgroup-v2 telemetry; merged.
- [PR #9 — conservative diagnostics and multithread matrix](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9): the single consolidated open proposal at the last status check. CI passed, but diagnostics and expanded parallel-workload implementation are **not on main**. Its Krypton exclusion was applied separately to both active build configs on main after the branch audit. Earlier PR #7 and #8 were closed unmerged iterations of the same proposal.

PR descriptions are the source for the summarized discussion. The final PR #9 had no issue comments, submitted reviews, or inline review threads at the last check; verify current GitHub state before relying on that observation.
