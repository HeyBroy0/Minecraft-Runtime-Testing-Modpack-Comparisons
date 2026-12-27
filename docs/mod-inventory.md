# Mod Inventory and Optimization Research

Load this document only when evaluating mod candidates, composing a server pack, or updating the test matrix. The inventory is a research record, not proof that every item is installed, server-side, or compatible with Minecraft 26.3.

> **User blocklist:** Krypton is excluded from every active build profile. Its exact historical identity is retained under `excluded_candidates` in the build configs. Do not schedule or reintroduce it unless explicitly re-enabled by the user.

## Supplied/current or planned pack inventory

Animatica Refabricated; Anvian's Lib; AppleSkin; BadOptimizations; Balm; Better Mount HUD; BetterF3; BetterGrassify; BetterResolution; Boat Item View; CC: Tweaked; Cape Provider; Cherished Worlds; Client Tweaks; Cloth Config; Clumps; C2ME; Config Manager; Continuity; Controlling; Crawl; Don't Hide My Items!; Dynamic FPS; Entity Model Features; Entity Texture Features; EntityCulling; Fabric API; Fabric Language Kotlin; Fast Noise; FastQuit; FerriteCore; Freelook; FrozenLib; Fzzy Config; ImmediatelyFast; Inventory HUD+; Ixeris; Jade; LambDynamicLights; Lithium; Living Horizon; Main Menu Credits; Mod Menu; More Chat History; Mount Opacity; Mounts Stay Still; Mouse Tweaks; ModernFix; Not Enough Crashes; OptiGUI; Optimized Cushions; Optimized Block Entities; Particle Core; Placeholder API; Quick Skin; RailOptimization; Reese's Sodium Options; Renice Shot; ScalableLux; Searchables; Shulker Box Tooltip; Simple Movable Block Entities; Simple Silky Touch; Sodium; Sodium Extra; Sodium Extra Information; Sodium Shadowy Path Blocks; Trade Cycling; Villager Inventory Plugin; Voxy; Voxy Extra; Voxy Seam Fix; Voxy Snow; Water & Ice Fix; Voxygen; YetAnotherConfigLib; ZConfig; Zoomify; disable front camera; e4mc.

Before building a dedicated-server archive, classify every item as client-side, server-side, or both. Remove client-only rendering/UI features from a dedicated-server pack unless the exact mod explicitly supports server use.

## Optimization candidates and research questions

| Candidate | Question to answer before testing |
|---|---|
| Alternate Current | Does it improve redstone update throughput while preserving circuit behavior? |
| Async | Which entity/random-tick tasks are parallelized? How are synchronization and correctness maintained? |
| Chunky | Separate pregeneration/preparation time from runtime generation and steady-state play. |
| Gluon | Identify which subsystems it replaces and which standalone 26.3 equivalents exist. |
| Immersive Optimization; Scalable; Sepals | Establish the exact project, mechanism, workload, loader/version, and changed behavior. |
| PulseNet | Requires packet throughput, latency, bandwidth, CPU, and tick measurements with real connected clients. |
| Performance Core | Separate chunk-loading effects from hoppers and steady-state gameplay. |
| SeamlessChunks | Identify chunk delivery/worker scheduling effects and possible overlap with other chunk mods. |
| ServerCore | Determine whether it lowers cost for equivalent work or changes update frequency/fidelity. |
| SiliciumX | Separate CPU, memory, and rendering claims; establish runtime side and exact mechanism. |
| Spark | Diagnostic profiler, not an optimization candidate. |
| Three Dash Structure Optimizer; Structure Layout Optimizer | Test only if vanilla structure generation is a project priority. |
| TickWeave | Clarify whether entity or block-entity calculations change and how correctness is preserved. |
| Worldthreader | Evaluate parallel dimension ticking, synchronization, correctness, throughput, and stability. |
| C2ME OpenCL addon; Noisium Forked | Treat as experimental chunk/noise acceleration; verify exact project and 26.3 support. |
| Skein | Prior research indicated Forge/NeoForge orientation; verify loader and current target support. |
| Threadcore | Prior research indicated older Minecraft targets; verify current maintenance and architecture. |
| Fabrolia | Identify the exact project, architecture, loader/version, and relationship to region/parallel-ticking work. |

## Priorities recorded in the project context

Initial investigation priorities included Worldthreader and PulseNet; high interest in Alternate Current, Async, SeamlessChunks, SiliciumX, and Fabrolia. **Krypton is no longer an eligible candidate because of the user blocklist.** Clarify the mechanisms behind Performance Core, TickWeave, ServerCore, and SiliciumX before designing tests. Three Dash Structure Optimizer is lower priority because vanilla structures are not a major target. Spark is for diagnosis, not an optimization.

These are research priorities, not claims that the mods are compatible or selected for a campaign. Re-rank them when a concrete workload, version-compatible release, or new evidence changes the project priority, but do not override the Krypton blocklist without explicit authorization.

## Entry requirements for a test matrix

For every candidate, record:
- Canonical project/release URL and exact version or commit.
- JAR SHA-256 and verified source.
- Minecraft, loader, and Java compatibility evidence for the exact target release.
- Runtime side (client/server/both) and required dependencies.
- Conflicts, required configuration, and behavior changes.
- The subsystem/workload it is expected to affect.
- A correctness check and a performance metric tied to equivalent completed work.

Start with baseline versus one candidate in the workload it claims to improve. Add combinations only when single-mod evidence or a plausible interaction justifies them; do not build a full Cartesian product.

## User-confirmed exclusions (retained, not candidates)

| Mod | Retained identity | Status | Rule |
|---|---|---|---|
| Krypton | Modrinth project `fQEb0iXm`, version `UugdIYJw` (`0.3.2`) | **Blocked by user report** | User reports compatibility problems in the target modpack. Do not install, schedule, or rediscover it. Retain the record so it is not accidentally reintroduced. Re-enable only on explicit user instruction. |

Historical benchmark artifacts that used Krypton remain unchanged; this exclusion governs future configurations only.

## Parallel-workload test order

1. C2ME: cold chunk generation, persistence/save flush, and warm reload as separate measured phases.
2. Async: entity AI and asynchronous random ticks as distinct scenarios.
3. Worldthreader: dimension-parallel mixed workloads across one, two, and three dimensions, with cross-dimension correctness checks.
4. Fabrolia: multiple separated islands within one dimension, then a separate cross-dimension coupling test.
5. ScalableLux: lighting-update stress and chunk-generation interaction.
6. Threadcore remains watchlist-only until exact target loader/version support and compatibility are proven. Do not combine overlapping parallel-tick mods before standalone correctness/performance is established.
