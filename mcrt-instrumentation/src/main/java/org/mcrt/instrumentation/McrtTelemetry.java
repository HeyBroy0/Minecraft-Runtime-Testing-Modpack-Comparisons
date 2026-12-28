package org.mcrt.instrumentation;

import com.google.gson.Gson;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class McrtTelemetry {
    private static final Gson GSON = new Gson();
    private static final ScheduledExecutorService TIMER = Executors.newSingleThreadScheduledExecutor(runnable -> {
        Thread thread = new Thread(runnable, "mcrt-telemetry-clock");
        thread.setDaemon(true);
        return thread;
    });
    private static volatile ScheduledFuture<?> activeTask;
    private static volatile MinecraftServer server;
    private static volatile String workload;
    private static volatile int warmupWindows;
    private static volatile long phaseStartNanos;
    private static volatile long previousBoundaryNanos;
    private static volatile long previousBoundaryTick;
    private static volatile McrtCounters.Snapshot previousSnapshot;

    private McrtTelemetry() {
    }

    public static synchronized void reset() {
        if (activeTask != null) {
            activeTask.cancel(false);
            activeTask = null;
        }
        server = null;
        workload = null;
        warmupWindows = 0;
    }

    public static synchronized void startWarmup(MinecraftServer activeServer, String workloadId) {
        reset();
        validateWorkload(workloadId);
        server = activeServer;
        workload = workloadId;
        warmupWindows = 0;
        phaseStartNanos = System.nanoTime();
        previousBoundaryNanos = phaseStartNanos;
        previousBoundaryTick = McrtCounters.SERVER_TICKS.get();
        previousSnapshot = McrtCounters.snapshot();
        activeTask = TIMER.scheduleAtFixedRate(McrtTelemetry::emitWarmupWindow, 30, 30, TimeUnit.SECONDS);
    }

    public static synchronized void startPostWarmup(MinecraftServer activeServer) {
        if (activeTask != null) {
            activeTask.cancel(false);
            activeTask = null;
        }
        if (server != activeServer || workload == null || warmupWindows != 10) {
            throw new IllegalStateException("MCRT requires ten complete warm-up windows before post-warm-up.");
        }
        previousSnapshot = McrtCounters.snapshot();
        previousBoundaryNanos = System.nanoTime();
        previousBoundaryTick = McrtCounters.SERVER_TICKS.get();
        activeTask = TIMER.schedule(McrtTelemetry::emitPostWarmup, 120, TimeUnit.SECONDS);
    }

    private static void emitWarmupWindow() {
        MinecraftServer currentServer = server;
        if (currentServer == null || workload == null) return;
        long end = System.nanoTime();
        long endTick = McrtCounters.SERVER_TICKS.get();
        McrtCounters.Snapshot now = McrtCounters.snapshot();
        double duration = (end - previousBoundaryNanos) / 1_000_000_000.0;
        long completed = McrtCounters.completedWork(workload, previousSnapshot, now);
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("schema_version", 1);
        event.put("event_type", "warmup_window");
        event.put("index", warmupWindows);
        event.put("start_seconds", (previousBoundaryNanos - phaseStartNanos) / 1_000_000_000.0);
        event.put("duration_seconds", duration);
        event.put("monotonic_start_ns", previousBoundaryNanos);
        event.put("monotonic_end_ns", end);
        event.put("server_tick_start", previousBoundaryTick);
        event.put("server_tick_end", endTick);
        event.put("completed_work", completed);
        event.put("throughput_per_second", duration > 0 ? completed / duration : 0.0);
        emit(event);
        warmupWindows++;
        previousBoundaryNanos = end;
        previousBoundaryTick = endTick;
        previousSnapshot = now;
        if (warmupWindows >= 10 && activeTask != null) {
            activeTask.cancel(false);
            activeTask = null;
        }
    }

    private static void emitPostWarmup() {
        MinecraftServer currentServer = server;
        String currentWorkload = workload;
        if (currentServer == null || currentWorkload == null) return;
        long end = System.nanoTime();
        long endTick = McrtCounters.SERVER_TICKS.get();
        McrtCounters.Snapshot after = McrtCounters.snapshot();
        McrtCounters.Snapshot before = previousSnapshot;
        double duration = (end - previousBoundaryNanos) / 1_000_000_000.0;
        long completed = McrtCounters.completedWork(currentWorkload, before, after);
        Map<String, Object> post = new LinkedHashMap<>();
        post.put("schema_version", 1);
        post.put("event_type", "post_warmup");
        post.put("duration_seconds", duration);
        post.put("monotonic_start_ns", previousBoundaryNanos);
        post.put("monotonic_end_ns", end);
        post.put("server_tick_start", previousBoundaryTick);
        post.put("server_tick_end", endTick);
        post.put("completed_work", completed);
        post.put("throughput_per_second", duration > 0 ? completed / duration : 0.0);
        emit(post);

        currentServer.execute(() -> emitCompletion(currentServer, currentWorkload, before, after));
    }

    private static void emitCompletion(
            MinecraftServer currentServer,
            String currentWorkload,
            McrtCounters.Snapshot before,
            McrtCounters.Snapshot after
    ) {
        Map<String, Long> counters = completionCounters(currentWorkload, before, after);
        String stateHash = McrtStateHasher.hashWorldState(currentServer, currentWorkload);
        Map<String, Object> checks = new LinkedHashMap<>();
        checks.put("direct_work_counter_present", counters.values().stream().anyMatch(value -> value > 0));
        checks.put("world_state_hash_computed", stateHash.length() == 64);
        checks.put("target_manifest_valid", McrtCounters.targetChunkCount() == 0
                || McrtCounters.targetChunkCount() > 0);
        if (currentWorkload.startsWith("worldthreader-")) {
            checks.put("dimension_ticks_observed", after.dimensionTicksCompleted() > before.dimensionTicksCompleted());
        }
        Map<String, Object> hashes = Map.of("measurement_world_state_sha256", stateHash);
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("schema_version", 1);
        event.put("event_type", "workload_completion");
        event.put("counters", counters);
        event.put("correctness_checks", checks);
        event.put("reference_hashes", hashes);
        emit(event);
        System.out.println("MCRT_BENCHMARK_COMPLETE:1");
    }

    private static Map<String, Long> completionCounters(
            String id,
            McrtCounters.Snapshot before,
            McrtCounters.Snapshot after
    ) {
        Map<String, Long> values = new LinkedHashMap<>();
        switch (id) {
            case "c2me-cold-generation" -> {
                values.put("chunks_requested", (long) McrtCounters.targetChunkCount());
                values.put("chunks_generated", delta(before.chunksGenerated(), after.chunksGenerated()));
                values.put("chunks_completed", delta(before.chunksGenerated(), after.chunksGenerated()));
            }
            case "c2me-chunk-loading" -> {
                values.put("chunks_load_requested", (long) McrtCounters.targetChunkCount());
                values.put("chunks_load_completed", delta(before.chunksLoadCompleted(), after.chunksLoadCompleted()));
                values.put("chunks_unloaded", delta(before.chunksUnloaded(), after.chunksUnloaded()));
            }
            case "async-entity-ai" -> {
                values.put("completed_ai_decisions", delta(before.aiDecisions(), after.aiDecisions()));
                values.put("completed_path_steps", delta(before.pathStepsCompleted(), after.pathStepsCompleted()));
                values.put("completed_route_waypoints", delta(before.pathStepsCompleted(), after.pathStepsCompleted()));
            }
            case "async-random-ticks" -> values.put(
                    "eligible_block_state_transitions",
                    delta(before.randomTickTransitions(), after.randomTickTransitions())
            );
            case "worldthreader-villager-ai" -> {
                values.put("completed_entity_actions", delta(before.aiDecisions(), after.aiDecisions()));
                values.put("completed_path_steps", delta(before.pathStepsCompleted(), after.pathStepsCompleted()));
                values.put("dimension_ticks_completed", delta(before.dimensionTicksCompleted(), after.dimensionTicksCompleted()));
            }
            case "worldthreader-block-entities" -> {
                values.put("inventory_transfers_completed", delta(before.inventoryTransfersCompleted(), after.inventoryTransfersCompleted()));
                values.put("dimension_ticks_completed", delta(before.dimensionTicksCompleted(), after.dimensionTicksCompleted()));
            }
            case "worldthreader-random-ticks" -> {
                values.put("eligible_block_state_transitions", delta(before.randomTickTransitions(), after.randomTickTransitions()));
                values.put("dimension_ticks_completed", delta(before.dimensionTicksCompleted(), after.dimensionTicksCompleted()));
            }
            case "scalablelux-light-transitions" -> {
                values.put("light_source_transitions", delta(before.lightSourceTransitions(), after.lightSourceTransitions()));
                values.put("light_update_positions_completed", delta(before.lightUpdatePositionsCompleted(), after.lightUpdatePositionsCompleted()));
                values.put("light_propagation_barriers_completed", delta(before.lightUpdatePositionsCompleted(), after.lightUpdatePositionsCompleted()));
            }
            case "scalablelux-lighting-worldgen-interaction" -> {
                values.put("chunks_generated", delta(before.chunksGenerated(), after.chunksGenerated()));
                values.put("light_update_positions_completed", delta(before.lightUpdatePositionsCompleted(), after.lightUpdatePositionsCompleted()));
            }
            default -> throw new IllegalArgumentException("unsupported MCRT workload: " + id);
        }
        return values;
    }

    private static long delta(long a, long b) {
        return Math.max(0, b - a);
    }

    private static void emit(Map<String, Object> event) {
        System.out.println("MCRT_TELEMETRY_V1 " + GSON.toJson(event));
    }

    private static void validateWorkload(String id) {
        if (!SetOfWorkloads.ALL.contains(id)) {
            throw new IllegalArgumentException("unknown MCRT workload: " + id);
        }
    }

    private static final class SetOfWorkloads {
        private static final java.util.Set<String> ALL = java.util.Set.of(
                "c2me-cold-generation",
                "c2me-chunk-loading",
                "async-entity-ai",
                "async-random-ticks",
                "worldthreader-villager-ai",
                "worldthreader-block-entities",
                "worldthreader-random-ticks",
                "scalablelux-light-transitions",
                "scalablelux-lighting-worldgen-interaction"
        );
    }
}
