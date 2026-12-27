# Gluon server-side comparison scope

This project builds two independent three-arm comparisons on Minecraft 26.3, Fabric Loader 0.20.1, Java 25, with the same pinned Fabric API dependency in every arm of each campaign.

1. **Lithium vs Gluon:** clean baseline, Lithium 0.26.6, and Gluon Fabric 3.0.1.
2. **Server optimization suite vs Gluon:** an independently seeded clean baseline, a combined server-side suite, and Gluon Fabric 3.0.1.

Each arm in a campaign is cloned from one generated baseline world. Each campaign uses three randomized blocks, with one fresh server process for each configuration in each block. The two campaigns run on separate GitHub-hosted runners. Their within-campaign paired results are comparable; do not compare absolute baseline times across campaigns as though the runner hardware and thermal state were identical.

## Server-side suite

The suite contains only replacements with a pinned Fabric 26.3 build that declares server compatibility:

- Lithium 0.26.6
- ServerCore 1.5.21+26.3
- Alternate Current 1.9.0
- Fast Noise 1.1.3+26.3, used as the current 26.3 alternative to the discontinued Noisium line
- ZConfig 1.0.0+26.x, a required helper library for Fast Noise (not counted as an additional optimization replacement)
- FerriteCore 9.0.0
- ModernFix-mVUS 5.27.20-build.2, the 26.3-compatible ModernFix fork rather than claiming the upstream build itself targets 26.3
- Krypton 0.3.2
- Clumps 26.3.2

Gluon itself describes replacing Lithium/ServerCore, Alternate Current, Noisium, FerriteCore/ModernFix/LazyDFU, Krypton, and Clumps among its server-relevant components. It also lists EntityCulling, Particle Culling, EBE+, ImmediatelyFast, MoreCulling, and BadOptimizations; these are rendering/UI-oriented and are excluded from a dedicated-server-only suite. FastFurnace, FastSuite, FastWorkbench, LazyDFU, and FastMap are not represented as separate mods in this suite because a suitable standalone Fabric 26.3 server build was not pinned for them (FastMap is described as an internal Gluon subsystem). This is a server-side coverage subset, not a claim that every named Gluon component has an independent standalone equivalent.

The pinned Fabric API 0.169.4+26.3 is installed in the baseline and every candidate because Gluon's published Fabric mod metadata declares it as a required dependency. Keeping it common avoids giving Gluon an extra dependency that its controls lack.

## Interpretation boundary

The default `tick-sprint` remains a short server tick-sprint microbenchmark. It is useful for checking general tick throughput and runner-side resource use, but it does not directly exercise networking with connected clients, chunk generation, redstone workloads, XP-orb merges, or villager AI in a populated world. A strong follow-up should add one workload scenario per relevant subsystem before drawing broad conclusions about Gluon's full feature set.

## Approval gate

The workflow continues to require the repository's standing `MCRT_GUARDIAN_EULA_APPROVED=true` variable before it checks out code, downloads server files, or launches Minecraft. This project change does not set, modify, or bypass that gate.
