package org.mcrt.instrumentation;

import com.google.gson.Gson;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;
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
    private static final ConcurrentLinkedQueue<Long> TICK_DURATION_NANOS = new ConcurrentLinkedQueue<>();
    private static final ThreadLocal<Long> TICK_START_NANOS = new ThreadLocal<>();
    private static volatile long previousJitCompilationMillis = -1L;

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
        TICK_DURATION_NANOS.clear();
        previousJitCompilationMillis = currentJitCompilationMillis();
    }

    public static void beginServerTick() {
        TICK_START_NANOS.set(System.nanoTime());
    }

    public static void endServerTick() {
        Long start = TICK_START_NANOS.get();
        TICK_START_NANOS.remove();
        McrtCounters.SERVER_TICKS.incrementAndGet();
        if (start != null && workload != null) {
            TICK_DURATION_NANOS.add(System.nanoTime() - start);
        }
    }

    private static long currentJitCompilationMillis() {
        CompilationMXBean bean = ManagementFactory.getCompilationMXBean();
        return bean != null && bean.isCompilationTimeMonitoringSupported()
                ? bean.getTotalCompilationTime() : -1L;
    }

    private static void addRuntimeDistributions(Map<String, Object> event) {
        List<Long> samples = new ArrayList<>();
        Long sample;
        while ((sample = TICK_DURATION_NANOS.poll()) != null) samples.add(sample);
        Collections.sort(samples);
        double meanMs = samples.stream().mapToLong(Long::longValue).average().orElse(0.0) / 1_000_000.0;
        event.put("mspt_sample_count", samples.size());
        event.put("mspt_mean_ms", meanMs);
        event.put("mspt_p50_ms", percentileMs(samples, 0.50));
        event.put("mspt_p95_ms", percentileMs(samples, 0.95));
        event.put("mspt_p99_ms", percentileMs(samples, 0.99));
        event.put("tick_measurement_source", "MinecraftServer.tickServer/System.nanoTime");
        long nowJit = currentJitCompilationMillis();
        event.put("jit_compilation_time_ms_available", nowJit >= 0);
        event.put("jit_compilation_time_ms_delta", nowJit >= 0 && previousJitCompilationMillis >= 0
                ? Math.max(0L, nowJit - previousJitCompilationMillis) : null);
        previousJitCompilationMillis = nowJit;
    }

    private static double percentileMs(List<Long> sorted, double quantile) {
        if (sorted.isEmpty()) return 0.0;
        int index = (int) Math.ceil(quantile * sorted.size()) - 1;
        return sorted.get(Math.max(0, Math.min(sorted.size() - 1, index))) / 1_000_000.0;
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
        previousJitCompilationMillis = currentJitCompilationMillis();
        TICK_DURATION_NANOS.clear();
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
        addRuntimeDistributions(event);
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
        addRuntimeDistributions(post);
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
        if (currentWorkload.startsWith("c2me-") || currentWorkload.equals("scalablelux-lighting-worldgen-interaction")) {
            checks.put("target_manifest_valid", McrtCounters.targetChunkCount() > 0);
        }
        if (currentWorkload.equals("c2me-cold-generation")) {
            checks.put("generated_target_count_matches_manifest",
                    after.uniqueTargetChunksGenerated() - before.uniqueTargetChunksGenerated()
                            == McrtCounters.targetChunkCount());
            checks.put("all_targets_reach_required_status",
                    after.uniqueTargetChunksLoaded() - before.uniqueTargetChunksLoaded()
                            == McrtCounters.targetChunkCount());
        }
        if (currentWorkload.equals("c2me-chunk-loading")) {
            checks.put("loaded_target_count_matches_manifest",
                    after.uniqueTargetChunksLoaded() - before.uniqueTargetChunksLoaded()
                            == McrtCounters.targetChunkCount());
            checks.put("no_generation_during_measurement",
                    after.chunksGenerated() == before.chunksGenerated());
        }
        if (currentWorkload.startsWith("worldthreader-")) {
            checks.put("dimension_ticks_observed", after.dimensionTicksCompleted() > before.dimensionTicksCompleted());
            checks.put("runtime_dimension_tasks_overlap", McrtCounters.maxConcurrentDimensionTicks() > 1);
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
        workload = null;
        server = null;
        activeTask = null;
    }

    private static Map<String, Long> completionCounters(
            String id,
            McrtCounters.Snapshot before,
            McrtCounters.Snapshot after
    ) {
        Map<String, Long> values = new LinkedHashMap<>();
        switch (id) {
            case "c2me-cold-generation" -> {
                values.put("target_manifest_chunks", (long) McrtCounters.targetChunkCount());
                values.put("chunks_generated", delta(before.chunksGenerated(), after.chunksGenerated()));
                values.put("unique_target_chunks_generated",
                        delta(before.uniqueTargetChunksGenerated(), after.uniqueTargetChunksGenerated()));
                values.put("unique_target_chunks_loaded",
                        delta(before.uniqueTargetChunksLoaded(), after.uniqueTargetChunksLoaded()));
                values.put("chunks_completed",
                        delta(before.chunksLoadCompleted(), after.chunksLoadCompleted()));
            }
            case "c2me-chunk-loading" -> {
                values.put("target_manifest_chunks", (long) McrtCounters.targetChunkCount());
                values.put("chunks_load_completed", delta(before.chunksLoadCompleted(), after.chunksLoadCompleted()));
                values.put("unique_target_chunks_loaded",
                        delta(before.uniqueTargetChunksLoaded(), after.uniqueTargetChunksLoaded()));
                values.put("chunks_unloaded", delta(before.chunksUnloaded(), after.chunksUnloaded()));
            }
            case "async-entity-ai" -> {
                values.put("completed_ai_decisions", delta(before.aiDecisions(), after.aiDecisions()));
                values.put("completed_path_steps", delta(before.pathStepsCompleted(), after.pathStepsCompleted()));
            }
            case "async-random-ticks" -> values.put(
                    "eligible_block_state_transitions",
                    delta(before.randomTickTransitions(), after.randomTickTransitions())
            );
            case "worldthreader-multidimension-entity-block", "worldthreader-fixed-work-models" -> {
                values.put("completed_entity_actions", delta(before.aiDecisions(), after.aiDecisions()));
                values.put("completed_path_steps", delta(before.pathStepsCompleted(), after.pathStepsCompleted()));
                values.put("inventory_transfers_completed", delta(before.inventoryTransfersCompleted(), after.inventoryTransfersCompleted()));
                values.put("dimension_ticks_completed", delta(before.dimensionTicksCompleted(), after.dimensionTicksCompleted()));
                values.put("peak_concurrent_dimension_ticks", (long) McrtCounters.maxConcurrentDimensionTicks());
            }
            case "scalablelux-light-transitions" -> {
                values.put("light_source_transitions", delta(before.lightSourceTransitions(), after.lightSourceTransitions()));
                values.put("light_update_positions_completed", delta(before.lightUpdatePositionsCompleted(), after.lightUpdatePositionsCompleted()));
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
                "worldthreader-multidimension-entity-block",
                "worldthreader-fixed-work-models",
                "scalablelux-light-transitions",
                "scalablelux-lighting-worldgen-interaction"
        );
    }
}
