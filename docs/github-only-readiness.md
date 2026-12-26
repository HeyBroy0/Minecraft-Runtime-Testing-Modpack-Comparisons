# GitHub-only benchmark readiness

**State:** the GitHub Actions harness, local Fabric pack builder, and synthetic adapter tests are implemented. No real Minecraft benchmark has yet been run. The legacy archive workflow still uses example.invalid URLs and placeholder SHA-256 values; the new build-and-benchmark workflow generates local packs at runtime and does not depend on those placeholders.

This page describes the remaining external inputs and the current prebuilt-tool decision. A green validation workflow is not evidence that Minecraft has launched or that a benchmark has been measured.

## Current GitHub-only path

Two manual workflows are available. The legacy .github/workflows/benchmark-server.yml accepts trusted, checksum-pinned HTTPS server-pack archives. The recommended .github/workflows/build-and-benchmark-server.yml builds a matched baseline/candidate pair on one ephemeral Ubuntu 24.04 GitHub-hosted runner, then runs the same sequential randomized-block harness against those local pack directories. Neither workflow fans configurations out into separate jobs.

The workflow is deliberately not a job matrix: configurations must run sequentially on the same worker during one campaign. A later workflow dispatch can receive different runner hardware. Hosted-runner measurements do not represent the target Ryzen laptop or prove bare-metal hardware continuity.

## Required inputs before a real campaign

1. Build two trusted, complete dedicated-server archives for the same Minecraft and Fabric versions: a baseline and one candidate. Include matching dependencies, configs, a clean pre-generated world snapshot, and a non-interactive start script. The intended candidate change should be the only material difference.
2. Upload each archive to a trusted HTTPS release host. Replace each template URL and all-zero SHA-256 in configs/server-matrix.json with the exact URL and SHA-256 of the published archive. A checksum proves archive identity, not that an archive is safe; review the source and contents.
3. Confirm server_root, start_command, and ready_regex against the archive. The process must accept console commands on standard input and emit readiness text on standard output.
4. Confirm the selected scenario's commands and metric regexes against a real log from that exact server build. The starter tick-sprint scenario calls the vanilla /tick sprint command; Minecraft 26.3 reports its measured value in the completion line as ticks per second and milliseconds per tick. The checked-in regex extracts the milliseconds-per-tick value. Keep both packs on the same game/server version and confirm the real log before trusting it.
5. Dispatch Actions → Dedicated server benchmark on a trusted branch. Select the matrix, scenario, repetition count, and seed. Start with a small campaign; inspect every raw log, result validity flag, host fingerprint, and schedule before interpreting the comparison.

Do not fabricate hashes, infer mod compatibility from a different Minecraft release, or treat a passing smoke test as a performance result.

## Prebuilt tooling decision

The existing workflow already reuses maintained GitHub Actions for checkout, Python, Java, and artifact upload. The Minecraft-specific candidates were reviewed as follows:

| Tool | Relevant capability | Decision for this project |
|---|---|---|
| [Mc-benchmark](https://github.com/rocky59487/Mc-benchmark) | General client/server benchmark harness, randomized campaigns, analysis, and a Fabric probe adapter. | Not integrated yet. At inspected revision e6961660e982339d9dc0ce83f98c32adcb1b43a6, its platform notes say the Fabric adapter builds against Minecraft 1.21.1; this repository targets 26.3. Rebuild and validate against 26.3 before adoption. |
| [mc-bench](https://github.com/NONPLAYT/mc-bench) | Dedicated-server workload and measurement tools for Paper, Purpur, Leaf, and DivineMC on Minecraft 26.3. | Not a drop-in option: its documented server-core scope is Paper-family, while this project targets Fabric. |
| [MC-Runtime-Test](https://github.com/headlesshq/mc-runtime-test) | Prebuilt GitHub Action for headless Minecraft client launch and GameTest execution; its current README lists Fabric on 26.1–26.3. | Useful for a future client/functional-test workflow, not for this dedicated-server performance campaign. |
| [Fabric Carpet](https://github.com/gnembon/fabric-carpet) | Provides useful controlled-world and server command tooling, including tick-oriented commands. | Candidate workload dependency only. Pin and verify the exact 26.3-compatible release, and keep it identical in baseline and candidate packs. |

The least risky current path is to keep the repository's small dedicated-server adapter, randomized scheduler, and paired analyzer, and use maintained GitHub Actions for checkout, Java/Python setup, and artifact handling. The new builder supplies a narrowly scoped, version-pinned baseline-versus-Lithium comparison without adding another benchmark engine. Integrate an upstream engine only after its Fabric + Minecraft 26.3 compatibility and hosted-runner behavior are demonstrated.

## What the artifact contains

A completed campaign artifact should contain:

- schedule.json: seed, block order, configuration order, and run IDs.
- results/raw/host-info.json: runner and runtime fingerprint.
- results/raw/r*.json: one record for every successful or failed attempt, including validity and failure reason.
- results/raw/r*.server.log: captured server console output for each attempted run that started a process.
- results/raw/execution-summary.json: planned, successful, and failed run counts.
- results/analysis.json: valid sample counts, per-configuration median/MAD/range, paired block differences, percent changes when defined, and invalid-run reasons.

A candidate is not better merely because one point estimate is lower. Interpret paired differences alongside sample counts, variance, workload correctness, archive identity, and runner limitations.
