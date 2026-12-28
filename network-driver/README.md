# Native Minecraft 26.3 protocol client

This runner uses [GeyserMC MCProtocolLib](https://github.com/GeyserMC/MCProtocolLib) release `26.3-4` (Minecraft wire protocol 777), rather than a TCP-only generator or a protocol-translating proxy.

The server-side action acknowledgements use [Fabric Carpet](https://github.com/gnembon/fabric-carpet) tag `v26.3`. Startup/readiness integration uses the native [Minecraft Server Management Protocol](https://github.com/yannicklamprecht/Minecraft-Server-Management-Protocol) v3.1.0 endpoint.

## Build

Requires Java 25 and Maven:

```sh
mvn -f network-driver/pom.xml package
```

The shaded JAR is written to `network-driver/target/minecraft-network-driver-0.1.0.jar` (Maven Shade may also retain the original unshaded artifact).

## Isolated server setup

Use a disposable Minecraft 26.3 Fabric dedicated server bound to loopback with `server-ip=127.0.0.1` and `online-mode=false` for synthetic offline identities. Do not expose that offline-mode server to a LAN or the public internet. The driver itself rejects any destination that resolves to a non-loopback IP address. Keep this isolated network-smoke server separate from the performance-comparison packs.

For the 10-client level, set `max-players=10` (the normal performance pack's one-player limit is not suitable). Keep the test view and simulation distances fixed across all observations.

Install the pinned Carpet 26.3 Fabric release and copy `network-driver/mcrt_telemetry.sc` into the world's `scripts/` folder. The release pin is Modrinth project `TQTTVgYE`, version `yt9oDFOj` (version number `26.3`; Maven coordinate `maven.modrinth:TQTTVgYE:yt9oDFOj`). It declares Minecraft 26.3 and Fabric compatibility. Do not substitute another Carpet build for this smoke test; use the [pinned Carpet 26.3 release](https://modrinth.com/mod/carpet/version/26.3).



Load the script from the server console before starting clients:

```
script load mcrt_telemetry
```

The script emits per-player acknowledgements only after Carpet observes a server-side entity movement, selected hotbar slot change, or successful block activation. A block interaction requires a loaded, interactive fixture block at the coordinates passed to the driver. For example, on an otherwise clear disposable test area, create a floor-mounted lever:

```
setblock 0 63 1 minecraft:stone
setblock 0 64 1 minecraft:lever[face=floor,facing=north,powered=false]
```

After loading the app, the server log should contain `MCRT_TICK_V1|epoch_ms|tick|mspt` rows approximately every five server ticks. The sampler reads these rows from the active log and uses their Unix-millisecond timestamps to select complete tick-duration samples inside the client interval.

Before running the wrapper, set `SERVER_PID` to the PID of the Minecraft Java server process and `SERVER_LOG` to that server's active `logs/latest.log` path. Do not use the shell/launcher PID if it differs from the Java process PID.

The default interaction coordinates are `0 64 1`. A lever is used rather than a button because it toggles repeatedly without a button's pressed-state cooldown; all synthetic clients may share the same fixture. Keep it loaded and within normal interaction reach for the full observation. If using different coordinates, pass them explicitly.

## Run

The Python wrapper runs a concurrent server-side sampler and provides the Java client with a fresh measurement-window marker. The Java client atomically publishes the exact start/end epoch milliseconds; the sampler reads those boundaries, samples the server Java process CPU counters and resident memory from Linux `/proc`, and consumes the Carpet tick-time records emitted by `mcrt_telemetry.sc`. Carpet emits a timestamped `MCRT_TICK_V1` row every five server ticks using `system_info('server_last_tick_times'):0` (milliseconds) and `unix_time()`. Only tick durations wholly contained in the measurement window are used. The sidecar requires at least 100 MSPT samples, samples RSS every 50 ms by default, and rejects CPU sampling boundary skew greater than ±250 ms. The result records sample counts and boundary skew; it does not substitute TPS, idle samples, client CPU, or metrics from another run.

The wrapper needs the PID of the actual Minecraft Java server process and its active `logs/latest.log` file. The PID must be for the same disposable server to which the native clients connect. It writes the server metric file atomically after sampling and fails closed if the process exits, the log has too few tick samples, or any time boundary does not match.

```sh
python scripts/run_network_driver.py \
  --host 127.0.0.1 --port 25565 --clients 5 \
  --warmup-seconds 300 --measurement-seconds 180 \
  --minimum-rtt-samples-per-client 10 --join-ramp-seconds 5 \
  --block-x 0 --block-y 64 --block-z 1 \
  --server-pid "$SERVER_PID" \
  --server-log "$SERVER_LOG" \
  --sampler-interval-ms 50 \
  --server-metrics-json results/server-metrics.json \
  --result results/network-5-clients.json
```

Supported client levels are 1, 5, and 10. The client completes the Minecraft offline-login, configuration, and play-state handshake, handles teleports and keepalives, and performs a repeatable movement pattern, hotbar changes, and a block interaction. A run is rejected unless every action has a corresponding Carpet acknowledgement, every client reaches play state, each client contributes the minimum keepalive sample count, and no unexpected disconnect or action timeout occurs.

### RTT interpretation

Minecraft 26.3's vanilla keepalive ID is a monotonic KeepAlive send timestamp. Since the server and client JVMs run on the same host, the driver uses the shared monotonic clock domain to estimate one-way elapsed time, then doubles it as a symmetric-path loopback RTT estimate. This is not an independently timed client-initiated round trip and is not a measure of internet latency. The method and limitation are emitted in the result JSON.

### Remaining integration gate

The driver, protocol library pin, Carpet action/tick telemetry, Player Loaded login packet, and concurrent Linux/Carpet server sampler are present. CI compilation and the Python regression suite exercise the sampler's parsing, `/proc` readers, measurement markers, and result contract. A valid campaign still requires (1) provisioning the pinned Carpet 26.3 jar and a separate offline-mode loopback server, and (2) a real-server smoke test of the login handshake, all three action acknowledgements, and timestamped MSPT output. Do not mark the campaign complete until those live integration gates pass.
