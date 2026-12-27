# Gluon server-side comparison scope

This document records campaign arms and pinned server-side mod scope. The measured tick-sprint and four-workload campaigns are reported separately in [tick-sprint results](../results/benchmark-results-2026-12-26.md) and [four-workload results](../results/benchmark-results-2026-12-26-multi-workload.md).

> **Krypton is user-blocked and excluded from current active build profiles.** Its old pin is retained under `excluded_candidates` for traceability. Historical campaigns did include Krypton; those reports remain historical records and are not rewritten. Do not schedule or reintroduce it unless explicitly re-enabled by the user.

## Campaign definitions

The project builds two independent three-arm comparisons on Minecraft 26.3, Fabric Loader 0.20.1, Java 25, with the same pinned Fabric API dependency in every arm of each campaign:

1. **Lithium vs Gluon:** common-dependency baseline, Lithium 0.26.6, and Gluon Fabric 3.0.1.
2. **Server optimization suite vs Gluon:** independently built common-dependency baseline, a combined server-side suite, and Gluon Fabric 3.0.1.

The first three-block campaign for each comparison measured tick-sprint only. Follow-up campaigns measured tick-sprint, entity AI, redstone clock, and chunk generation as separate workloads, with three randomized blocks per workload. The reports document outcomes and limitations. Each observation uses a fresh server process and isolated copy of campaign pack/world state. The two campaigns use separate GitHub-hosted runners; compare candidates only against their own campaign baseline.

## Server-side suite

The current active suite contains eligible replacements with pinned Fabric 26.3 builds that declare server compatibility. The historical campaign suite also contained Krypton; its old pin is excluded from current profiles and retained only as blocked metadata:

- Lithium 0.26.6
- ServerCore 1.5.21+26.3
- Alternate Current 1.9.0
- Fast Noise 1.1.3+26.3, the current 26.3 alternative to the discontinued Noisium line
- ZConfig 1.0.0+26.x, a required Fast Noise helper library (not an additional optimization replacement)
- FerriteCore 9.0.0
- ModernFix-mVUS 5.27.20-build.2, the 26.3-compatible ModernFix fork
- Krypton 0.3.2 — historical campaign member only; excluded from the current suite
- Clumps 26.3.2

Gluon describes replacing Lithium/ServerCore, Alternate Current, Noisium, FerriteCore/ModernFix/LazyDFU, Krypton, and Clumps among its server-relevant components. It also lists EntityCulling, Particle Culling, EBE+, ImmediatelyFast, MoreCulling, and BadOptimizations; these are rendering/UI-oriented and are excluded from dedicated-server-only tests. FastFurnace, FastSuite, FastWorkbench, LazyDFU, and FastMap are not represented as separate mods because a suitable standalone Fabric 26.3 server build was not pinned for them (FastMap is described as an internal Gluon subsystem). This is a server-side coverage subset, not a claim that every named Gluon component has an independent standalone equivalent.

The pinned Fabric API 0.169.4+26.3 is installed in the baseline and every candidate because Gluon's published Fabric metadata declares it as a required dependency. Keeping it common avoids giving Gluon an extra dependency that its controls lack.

## Interpretation boundary

The four-workload results broaden the evidence beyond the initial tick-sprint microbenchmark, but coverage remains limited to four dedicated-server scenarios. Historical server-suite results describe the exact historical arms, including Krypton; removing it from future build definitions does not retroactively change those measurements. Entity and redstone exposure counters are proxies rather than direct counts of AI decisions or redstone updates; chunk-generation persisted deltas are not live timed generation-event counters. Each workload has only three randomized blocks, so conclusions are preliminary and workload-specific.

These campaigns do **not** measure real-client packet latency, network bandwidth, connected-player behavior, client rendering/UI performance, integrated-server performance, or every Gluon subsystem. Real-client networking needs a separate protocol-aware harness and must not be inferred from /tick sprint.

## Approval gate

The build workflow continues to require the repository's standing MCRT_GUARDIAN_EULA_APPROVED=true variable before it checks out code, downloads server files, or launches Minecraft. This document does not set, modify, or bypass that gate.
