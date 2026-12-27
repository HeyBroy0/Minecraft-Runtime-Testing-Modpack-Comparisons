# Real-client network benchmark harness

## Scope

The dedicated-server benchmark measures server-side tick throughput. It does not measure a real client's packet handling, network latency, bandwidth, or client frame pacing. Those must be measured by a separate client-driven campaign. Do not infer network performance from `/tick sprint`.

This document defines the harness contract before adding a version-specific client implementation. Minecraft 26.3 protocol compatibility must be verified against the exact client and server artifacts; do not assume a third-party bot library supports this version.

## Experimental topology

Run one dedicated server and a separate client-driver process on the same Actions worker for each observation. Keep server and client on the same host for repeatability initially, and label this as a loopback/LAN synthetic test—not an internet latency result. A later topology can place the driver on a second controlled host.

For each configuration and randomized block:

1. Copy the same clean server/world snapshot and start the selected server pack.
2. Wait for the server-ready marker, then start the client driver.
3. Connect a fixed number of clients (default levels should be 1, 5, and 10), with a fixed join ramp and a fixed scripted action sequence.
4. Warm up for a fixed interval, then collect a fixed measurement interval.
5. Stop clients cleanly, stop the server, and preserve client/server logs and structured metrics.
6. Repeat from a clean state; randomize configuration order within each block.

Keep server configuration, world seed, client version, Java version, driver version, action script, connection count, ramp interval, warm-up duration, measurement duration, and network topology identical across paired configurations.

## Client-driver interface

The client driver is a separate executable/script pinned by version and checksum. The orchestration layer passes these environment variables:

- `MCRT_SERVER_HOST`, `MCRT_SERVER_PORT`
- `MCRT_CLIENT_COUNT`, `MCRT_JOIN_RAMP_SECONDS`
- `MCRT_WARMUP_SECONDS`, `MCRT_MEASURE_SECONDS`
- `MCRT_ACTION_SCRIPT`, `MCRT_OUTPUT_JSON`
- `MCRT_RUN_ID`, `MCRT_CONFIG_ID`, `MCRT_BLOCK`, `MCRT_SEED`

The driver must exit non-zero on protocol errors or unexpected disconnects and write one JSON object to `MCRT_OUTPUT_JSON`. The orchestrator validates that the JSON includes the metrics below and that all numeric values are finite and non-negative. Do not treat a driver that merely opens a TCP socket as a Minecraft client: it must complete the Minecraft login/configuration/play protocol and maintain real player sessions.

## Required metrics

| Metric | Definition |
|---|---|
| Successful joins | Clients that reach the in-game play state |
| Join time | Per-client connect-to-play duration; report median and p95 |
| RTT | Application-level keepalive/latency samples; report p50, p95, p99, max |
| Packet rate | Inbound and outbound packets/second, by direction |
| Bandwidth | Inbound and outbound payload bytes/second, by direction |
| Disconnects | Count and categorized reason |
| Client tick / event-loop lag | p50, p95, p99 and max, if exposed by the client runtime |
| Server MSPT / TPS | Collected independently by the server adapter over the same measurement window |
| Server CPU and memory | Process-tree CPU-seconds, CPU utilization, peak RSS and thread count |
| Work completed | Completed scripted actions, movement distance or other deterministic action counters |

RTT must be measured at the application layer (for example, protocol keepalive request/response), not inferred from TCP connect time. Report the sample count and dropped/missing samples alongside every percentile. The client driver should also record per-client distributions so one slow client is not hidden by pooling all samples.

## Validity and analysis

A paired block is valid only if every configuration reaches the planned client count, completes the same action schedule, and has the required telemetry. Preserve failed observations with explicit reasons; never silently discard a failed connection attempt.

Analyze each client-count level independently. Report paired median effects, sample SD, MAD, bootstrap confidence intervals, and per-block values. Treat blocks—not individual packets—as independent repetitions. Packets and RTT samples within a session are autocorrelated and must not be counted as independent experimental repetitions.

Use separate campaigns for:
- **Capacity:** increase simultaneous clients while holding actions and duration fixed.
- **Latency under load:** hold client count fixed and increase scripted action rate.
- **Network impairment:** only after the baseline harness is validated, introduce controlled latency/jitter/loss with a documented network emulator. Record the exact impairment profile.

## Instrumentation overhead and limitations

Run the primary network comparison without JFR or packet capture. Packet capture can add overhead and may expose sensitive traffic; use it only in a separate diagnostic campaign with identical capture settings. Start with loopback measurements to validate correctness, then move to a controlled second host before making claims about real network conditions.

The client driver is not yet bundled with this repository. The first implementation must pin a client/protocol implementation known to support Minecraft 26.3, prove a full login and play session, and pass an integration test against the exact built server before any performance campaign is considered valid.
