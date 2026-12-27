# Real-client network benchmark harness

## Status and scope

This is a separate test class from dedicated-server simulation. The existing dedicated-server adapter measures server process/tick behavior; it does not measure real-client protocol handling, application RTT, packet rates, or client event-loop lag. Do not infer networking performance from `/tick sprint`.

The current repository does **not** contain a protocol-aware Minecraft client driver or an orchestration adapter that starts and supervises one. `scripts/network_driver_contract.py` validates a driver result JSON payload only; it does not open connections or prove Minecraft login/play behavior. The plan in `configs/network-test-plan.json` is design-only until a pinned, 26.3-compatible client implementation is integrated.

## First campaign: loopback capacity and latency under load

Use one dedicated server and a separate protocol-aware client-driver process on the same standard four-vCPU Actions runner. Label this a **loopback synthetic network load** experiment, not internet latency or geographically distributed network performance.

Comparison groups:

- Fabric dedicated-server baseline.
- One network candidate only after its exact Minecraft 26.3/Fabric build, dependencies, configuration, and checksum have been verified. Do not reintroduce user-blocked candidates from the mod inventory.

Run separate workflows for client-count levels **1, 5, and 10**. For each level, use eight randomized paired blocks with one baseline and one candidate observation per block:

- 16 observations per client-count workflow.
- 48 observations total for the three client-count levels.

The workflow partition is intentional: it keeps each run bounded, makes the client-count factor explicit, and avoids mixing client-capacity levels in one headline score.

### Fixed parameters per observation

| Parameter | Value |
|---|---:|
| Concurrent clients | 1, 5, or 10 |
| Join ramp | One client every 5 seconds |
| Join timeout | 60 seconds |
| Warm-up | 300 seconds |
| Warm-up sample window | 30 seconds |
| Stability criterion | 3 consecutive windows, throughput range/median <= 5% |
| Post-warm-up measurement | 180 seconds |
| Paired blocks | 8 per client-count level |
| JFR / packet capture | Disabled for primary timing |

Begin warm-up only after every planned client has reached the Minecraft play state. Continue the full five-minute warm-up even if stability is detected early, so first-minute and first-five-minute activity remain comparable. Use the repository's [warm-up protocol](warmup-measurement-protocol.md).

### Deterministic client action mix

Every client runs the same timestamped script:

- Repeat a short, deterministic movement path every 10 seconds.
- Open and close inventory once every 30 seconds.
- Interact with a fixed test fixture once every 15 seconds.

The driver records expected and completed counts for every action type. The server/world fixture must be reset between observations. The client count, ramp, script, action rate, world snapshot, server pack, driver build, and runtime versions are identical within paired blocks.

## Required driver result contract

Each driver invocation writes exactly one JSON object. Validate it with:

`python scripts/network_driver_contract.py results/network-driver.json --expected-clients 5`

The schema is versioned in `scripts/network_driver_contract.py` and covered by offline unit tests. It accepts only the planned 1-, 5-, and 10-client levels, requires at least 10 keepalive RTT samples per client, and cross-checks aggregate sample/action counts against per-client records. It requires:

- Every planned client reaches Minecraft play state; no unexpected disconnects.
- Expected and completed scripted action counts match.
- Application-level keepalive RTT sample counts and p50/p95/p99/max values, both aggregate and per client.
- Join-time p50/p95; inbound/outbound packet rates and payload byte rates.
- Client event-loop lag and client-driver CPU.
- Server CPU, peak RSS, and independently measured server MSPT percentiles.
- Finite, non-negative numeric fields and monotonic percentile ordering.

A TCP connection or a socket-only load generator is not a Minecraft client. The driver must implement the exact Minecraft login/configuration/play protocol and maintain actual sessions for the exact 26.3 server/client versions. RTT must come from protocol keepalive request/response samples, not TCP connection duration.

## Validity and analysis

A paired block is valid only if both configurations reach the planned client count, complete the same action schedule, have no unexpected disconnects, and provide complete server/client telemetry. Preserve invalid attempts and reasons.

Analyze each client-count level independently. The paired block, not packets, keepalive samples, or individual clients, is the independent statistical unit. Report per-client distributions so one slow client is not hidden by aggregate percentiles.

### Four-vCPU runner limitation

The server and client driver share the same four-vCPU runner. The driver therefore consumes part of the server's CPU budget. Record client-driver CPU and server CPU separately, plus host cgroup quota/cpuset, throttling, and CPU pressure. Treat this as a controlled loopback load test. Do not claim network-mod gains if driver CPU or host contention changes materially between arms. A later external-driver topology requires a second controlled host and a separate measurement design.

## Later campaigns

Keep these distinct from the first capacity campaign:

- **Action-rate sensitivity:** hold client count fixed and vary deterministic action rate.
- **Network impairment:** only after the protocol driver and baseline comparison are validated, use a documented latency/jitter/loss emulator.
- **Second-host topology:** place the driver on a separate controlled machine before making claims about LAN/WAN behavior.

Do not add packet capture to primary performance runs. It can add overhead and expose session data; use it only in a separate diagnostic pass with identical capture settings.

## Harness feasibility audit

Current implementation status:

| Capability | Current state |
|---|---|
| Dedicated server process lifecycle | Implemented in `adapters/server.py` |
| Randomized paired-block scheduler | Implemented in `scripts/schedule.py` |
| Sequential adapter orchestration | Implemented in `scripts/run-schedule.py` |
| Protocol-aware Minecraft client | Not implemented |
| Client process lifecycle / join ramp | Not implemented |
| Application RTT / packet / client event-loop telemetry | Not implemented |
| Driver JSON schema validator | Implemented; offline unit-tested |
| End-to-end client/server integration test | Not implemented |

Therefore, the present harness is **not yet able to run a real network-load benchmark**. The contract validator and plan tests establish schema consistency only. A pinned client driver, network adapter, exact-version integration test, and authentication/session strategy must be completed before dispatching a network campaign.
