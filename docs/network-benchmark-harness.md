# Real-client network benchmark harness

Load this only for the network experiment. The exact isolated-server setup, commands, fixture coordinates, and CLI flags are in [network-driver/README.md](../network-driver/README.md). Plan and schema thresholds are in [network-test-plan.json](../configs/network-test-plan.json).

## Current status

**Implemented and CI-tested, not live-server validated.** The Java client compiles; Python wrapper, sidecar, Carpet app, result contract, and tests are present. No real Minecraft 26.3 handshake/action/tick-output smoke test has run, and no network campaign has been dispatched.

## Topology and separation

This is a separate experiment class from dedicated-server simulation. Use one disposable Fabric 26.3 server and synthetic clients on the same four-vCPU Actions runner, bound to 127.0.0.1. It measures controlled loopback load, not LAN/WAN or internet performance.

The smoke server uses offline mode for synthetic identities and must never be exposed to a LAN/public interface. Keep it separate from the normal online-mode performance packs. For ten clients, set max-players=10.

Pinned components:

- GeyserMC MCProtocolLib 26.3-4, Minecraft protocol 777.
- Fabric Carpet release 26.3 (Modrinth project TQTTVgYE, version yt9oDFOj).
- Minecraft Server Management Protocol 3.1.0 for startup/readiness.

Do not substitute a different Minecraft/Carpet/client build without revalidating protocol compatibility and updating pins.

## Client behavior

The client performs the 26.3 offline login, configuration, and play-state handshake; sends client information and ServerboundPlayerLoadedPacket; handles teleport and keepalive packets; then runs deterministic movement, hotbar selection, and block interaction. Carpet server-side acknowledgements are required for all three action types. A socket connection alone is not a Minecraft session.

Client levels are 1, 5, and 10. The intended campaign uses separate workflows per level, eight randomized paired blocks per level, and baseline/candidate observations within each block. Do not combine unlike client levels into one score.

## Same-window server metrics

The Java client atomically publishes measurement start/end epoch milliseconds. The Python wrapper coordinates a sidecar sampler against those boundaries.

- **CPU:** Linux /proc Java-process user+system CPU deltas at the start/end boundaries. Maximum permitted boundary skew is 250 ms. Process identity is checked to detect PID reuse.
- **RSS:** sampled from /proc/<pid>/status every 50 ms by default. Reported peak is the maximum sampled RSS, not an instantaneous kernel high-water mark.
- **MSPT:** Carpet system_info('server_last_tick_times') plus unix_time() emits MCRT_TICK_V1|epoch_ms|tick|mspt approximately every five server ticks. The sampler deduplicates tick IDs and uses only tick-duration intervals wholly contained within the client measurement window. At least 100 valid MSPT samples are required.
- **Preflight:** the active server log must contain a recent Carpet tick record (no older than 30 seconds) before the wrapper launches clients. Output JSON is written atomically and the result contract checks sample counts, boundary skew, and time-window identity.

Do not substitute TPS-derived MSPT, client CPU, idle-period samples, or data from another process/run for these server measurements.

## Interpretation limits

- The reported KeepAlive RTT is an estimate: the vanilla server KeepAlive ID carries a monotonic send timestamp; because server and client run on the same host, the client uses the shared monotonic clock domain and doubles the elapsed one-way estimate as a symmetric-path loopback RTT. It is not an independently timed client-side round trip and says nothing about internet latency.
- RSS peak is sampled, so a short spike between 50 ms polls may be missed.
- The client and server share four vCPUs. Client-driver CPU reduces server CPU capacity; record both and retain cgroup quota/cpuset, throttling, and CPU pressure. Avoid claims about network-mod gains if driver or host contention changes materially.
- The same-host topology is intentionally narrow. A second-host or network-impairment experiment needs a separate protocol and matched resource design.

## Required live gates

Before any paired network campaign:

1. Provision the exact pinned Carpet JAR on a disposable Fabric 26.3 server bound to loopback, offline mode, with ten-player capacity.
2. Load mcrt_telemetry; verify the server actually emits timestamped tick rows.
3. Verify login/config/play, Player Loaded, teleport acknowledgement, keepalive, movement acknowledgement, hotbar acknowledgement, and block-activation acknowledgement against the running server.
4. Run one-observation preflight for each client level: 1, 5, and 10.
5. Confirm matching measurement boundaries, at least 100 complete tick samples, sufficient RTT samples per client, valid action counts, and no unexpected disconnects.

Keep campaigns blocked until these tests and the independent guardian/EULA authorization gate pass. Code and CI do not satisfy the live gates by themselves.
