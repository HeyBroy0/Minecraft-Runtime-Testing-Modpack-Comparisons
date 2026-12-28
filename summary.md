# Current project status

This is the state of the current PR #11 branch, not a campaign history. Read [Information.md](Information.md) for the short entry point; historical measurements are indexed in [results](results/README.md).

## Implemented on this branch

| Area | Implementation | Validation boundary |
|---|---|---|
| Existing server pipeline | Pinned matched packs, four selectable workloads, randomized paired blocks, isolated fresh server process per observation, result analysis. | Historical hosted campaigns exist; some workload counters remain proxies. |
| Warm-up collector | Ten contiguous 30-second windows in a 300-second workload warm-up, three stable windows within 5%, then a separate 120-second post-warm-up interval. | Adapter collector/schema is implemented. It does not synthesize gameplay events; an exact-version in-server bridge must emit direct work counters, correctness checks, and hashes. |
| CPU/resource checks | cgroup-v2 quota/effective cpuset, process affinity, cgroup pressure/throttling, and Linux per-thread CPU accounting. | Code/tests cover parsing and fail-closed validation. Runtime target allocation still needs exact-pack smoke validation. |
| Worker profiles | Pinned C2ME and Async overlays for 1–4 workers; exact mod/version and effective worker-pool verification. | Config/schema/diagnostic contracts are validated; worker workloads have not run end to end. |
| Runtime identity/readiness | Hardware/JVM/server/mod/JAR/overlay metadata and Minecraft Server Management Protocol 3.1.0 readiness for 26.3. | Adapter/build integration and tests pass; exact-pack live smoke remains. |
| Native network client | Java 25 client using GeyserMC MCProtocolLib 26.3-4 (wire protocol 777); login/config/play, Player Loaded, teleport/keepalive, movement, hotbar, and block interaction. | Maven package and tests pass. No live Minecraft server handshake/action smoke has run. |
| Carpet instrumentation | Pinned Carpet 26.3 script acknowledges movement/hotbar/block activation and emits timestamped tick MSPT samples. | Static/API and parser tests pass; live script output is not yet verified against a server. |
| Network server sampler | Same-window Linux /proc CPU/RSS and Carpet per-tick MSPT. Atomic client measurement markers; samples bounded to the client interval. | Unit-tested and contract-validated; the sidecar has not been exercised against a live server. |

Latest verified CI for this branch: [Actions run #52265965524](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52265965524) passed **160 Python tests**, Python compilation, server/config validation, sample schedule generation, Java 25 setup, Maven packaging, and artifact upload. This proves software/contract checks only.

## Evidence that already exists

The earlier four-workload pipeline produced committed reports and hosted-runner artifacts. The results index records 108/108 successful reliability-study observations, three 396-observation workload screens for tick-sprint/entity-AI/chunk-generation, and a corrected 99/99 redstone setup smoke. Those redstone checks verify placement/force-load/tick acknowledgements—not direct pulse throughput. See [results index](results/README.md) and its linked reports.

No existing result should be relabelled as a measurement of PR #11's new warm-up, CPU-scaling, or real-client networking features.

## Blockers — do not dispatch

1. **Network live smoke:** install the exact pinned Carpet 26.3 JAR on a disposable MC 26.3 server bound only to 127.0.0.1, in offline mode, with max-players=10; verify login/Player Loaded, all three action acknowledgements, and timestamped tick records. Then run one-observation checks at 1, 5, and 10 clients.
2. **Server workload bridge:** provide exact-version direct AI decision/path-step counts, random-tick state-transition counts, observer activation/pulse counts, and chunk-generation completion manifests/barriers plus correctness hashes. Current exposure/setup proxies are insufficient.
3. **Exact pack validation:** run one-observation smoke checks for pinned server builds and worker overlays; independently pin expected release SHA-256 values rather than merely recording observed hashes.
4. **Campaign-level authorization:** retain the live per-run guardian/EULA gate. The connected GitHub interface cannot verify its value. No campaign was dispatched and no EULA acceptance was performed in PR #11.

Additional constraints: the network driver's keepalive figure is a same-host symmetric-path estimate, not independent client RTT or internet latency. Server RSS peak is the maximum sample observed at 50 ms intervals, not an instantaneous kernel high-water mark. Fabrolia remains incompatible with the current 26.3 matrix pending a compatible build; ScalableLux is a separate lighting workload.

## Canonical locations

- Campaign/worker definitions: [cpu-scaling-campaign-plan.json](configs/cpu-scaling-campaign-plan.json)
- Network plan and telemetry thresholds: [network-test-plan.json](configs/network-test-plan.json)
- Runtime overlays: configs/runtime-overlays/
- Network driver and Carpet script: network-driver/
- Network sampling/validation: [network_server_sampler.py](scripts/network_server_sampler.py), [run_network_driver.py](scripts/run_network_driver.py), [network_driver_contract.py](scripts/network_driver_contract.py)
- Runtime adapter and telemetry validation: [server.py](adapters/server.py), [runtime_support.py](adapters/runtime_support.py)
- Current docs routing: [docs index](docs/README.md)
- Decision and PR history: [design decisions](docs/design-decisions.md)

Raw per-run JSON/logs, generated schedules, build manifests, and host metadata remain in GitHub Actions artifacts. Curated reports are committed under results/; generated packs and worlds are not uploaded.


## Follow-on branch: parallel mod campaigns

Branch `work/mod-parallel-campaigns` adds 8/12 worker overlay support, explicit 4/8/16-vCPU worker profiles, and a machine-readable plan for C2ME generation/loading, Async AI/random ticks, Worldthreader dimensions, and ScalableLux lighting. It also adds a validation-only preflight workflow and a full-modpack lock schema. **The campaign plan remains blocked:** exact game-side work emitters/correctness barriers and live server smoke tests are not implemented, and the current mod inventory is not a versioned full-pack lock. The preflight workflow does not launch Minecraft or produce performance numbers.
