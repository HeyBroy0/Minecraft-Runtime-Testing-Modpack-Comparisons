package org.mcrt.instrumentation;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class McrtCounters {
    public static final AtomicLong SERVER_TICKS = new AtomicLong();
    public static final AtomicLong AI_DECISIONS = new AtomicLong();
    public static final AtomicLong PATHFINDER_CALLS = new AtomicLong();
    public static final AtomicLong PATH_NODES_PLANNED = new AtomicLong();
    public static final AtomicLong PATH_STEPS_COMPLETED = new AtomicLong();
    public static final AtomicLong RANDOM_TICK_TRANSITIONS = new AtomicLong();
    public static final AtomicLong DIMENSION_TICKS_COMPLETED = new AtomicLong();
    public static final AtomicLong INVENTORY_TRANSFERS_COMPLETED = new AtomicLong();
    public static final AtomicLong LIGHT_UPDATE_POSITIONS_COMPLETED = new AtomicLong();
    public static final AtomicLong LIGHT_SOURCE_TRANSITIONS = new AtomicLong();
    public static final AtomicLong CHUNKS_LOAD_COMPLETED = new AtomicLong();
    public static final AtomicLong CHUNKS_GENERATED = new AtomicLong();
    public static final AtomicLong CHUNKS_UNLOADED = new AtomicLong();

    private static final Set<Long> TARGET_CHUNKS = ConcurrentHashMap.newKeySet();
    private static final Set<Long> TARGET_CHUNKS_LOADED = ConcurrentHashMap.newKeySet();
    private static final Set<Long> TARGET_CHUNKS_GENERATED = ConcurrentHashMap.newKeySet();
    private static final ConcurrentHashMap<String, AtomicLong> DIMENSION_TICKS = new ConcurrentHashMap<>();
    private static final AtomicInteger DIMENSION_TICKS_IN_FLIGHT = new AtomicInteger();
    private static final AtomicInteger MAX_CONCURRENT_DIMENSION_TICKS = new AtomicInteger();

    private McrtCounters() {
    }

    public static void setTargetSquare(int startChunkX, int startChunkZ, int width) {
        if (width < 1 || width > 128) {
            throw new IllegalArgumentException("target chunk width must be from 1 through 128");
        }
        TARGET_CHUNKS.clear();
        for (int x = 0; x < width; x++) {
            for (int z = 0; z < width; z++) {
                TARGET_CHUNKS.add(ChunkPos.pack(startChunkX + x, startChunkZ + z));
            }
        }
    }

    public static int targetChunkCount() {
        return TARGET_CHUNKS.size();
    }

    public static Set<Long> targetSnapshot() {
        return Set.copyOf(TARGET_CHUNKS);
    }

    public static boolean isTargetChunk(ChunkPos pos) {
        return TARGET_CHUNKS.isEmpty() || TARGET_CHUNKS.contains(pos.pack());
    }

    public static void recordChunkLoad(ChunkPos pos, boolean generated) {
        if (isTargetChunk(pos)) {
            CHUNKS_LOAD_COMPLETED.incrementAndGet();
            TARGET_CHUNKS_LOADED.add(pos.pack());
            if (generated) {
                CHUNKS_GENERATED.incrementAndGet();
                TARGET_CHUNKS_GENERATED.add(pos.pack());
            }
        }
    }

    public static void recordChunkUnload(ChunkPos pos) {
        if (isTargetChunk(pos)) {
            CHUNKS_UNLOADED.incrementAndGet();
        }
    }

    public static void beginDimensionTick(ServerLevel level) {
        String dimension = level.dimension().identifier().toString();
        DIMENSION_TICKS.computeIfAbsent(dimension, ignored -> new AtomicLong());
        int active = DIMENSION_TICKS_IN_FLIGHT.incrementAndGet();
        MAX_CONCURRENT_DIMENSION_TICKS.accumulateAndGet(active, Math::max);
    }

    public static void endDimensionTick(ServerLevel level) {
        String dimension = level.dimension().identifier().toString();
        DIMENSION_TICKS.computeIfAbsent(dimension, ignored -> new AtomicLong()).incrementAndGet();
        DIMENSION_TICKS_COMPLETED.incrementAndGet();
        DIMENSION_TICKS_IN_FLIGHT.decrementAndGet();
    }

    public static long dimensionTickCount(String dimension) {
        AtomicLong count = DIMENSION_TICKS.get(dimension);
        return count == null ? 0 : count.get();
    }

    public static int maxConcurrentDimensionTicks() {
        return MAX_CONCURRENT_DIMENSION_TICKS.get();
    }

    public static long completedWork(String workload, Snapshot before, Snapshot after) {
        return switch (workload) {
            case "c2me-cold-generation" ->
                    delta(before.chunksGenerated(), after.chunksGenerated());
            case "scalablelux-lighting-worldgen-interaction" ->
                    delta(before.chunksGenerated(), after.chunksGenerated())
                            + delta(before.lightUpdatePositionsCompleted(), after.lightUpdatePositionsCompleted());
            case "c2me-chunk-loading" ->
                    delta(before.chunksLoadCompleted(), after.chunksLoadCompleted());
            case "async-entity-ai" ->
                    delta(before.aiDecisions(), after.aiDecisions())
                            + delta(before.pathStepsCompleted(), after.pathStepsCompleted());
            case "async-random-ticks" ->
                    delta(before.randomTickTransitions(), after.randomTickTransitions());
            case "worldthreader-multidimension-entity-block", "worldthreader-fixed-work-models" ->
                    delta(before.aiDecisions(), after.aiDecisions())
                            + delta(before.pathStepsCompleted(), after.pathStepsCompleted())
                            + delta(before.inventoryTransfersCompleted(), after.inventoryTransfersCompleted());
            case "scalablelux-light-transitions" ->
                    delta(before.lightUpdatePositionsCompleted(), after.lightUpdatePositionsCompleted());
            default -> throw new IllegalArgumentException("unsupported MCRT workload: " + workload);
        };
    }

    public static Snapshot snapshot() {
        return new Snapshot(
                AI_DECISIONS.get(),
                PATHFINDER_CALLS.get(),
                PATH_NODES_PLANNED.get(),
                PATH_STEPS_COMPLETED.get(),
                RANDOM_TICK_TRANSITIONS.get(),
                DIMENSION_TICKS_COMPLETED.get(),
                INVENTORY_TRANSFERS_COMPLETED.get(),
                LIGHT_UPDATE_POSITIONS_COMPLETED.get(),
                LIGHT_SOURCE_TRANSITIONS.get(),
                CHUNKS_LOAD_COMPLETED.get(),
                CHUNKS_GENERATED.get(),
                CHUNKS_UNLOADED.get(),
                TARGET_CHUNKS_LOADED.size(),
                TARGET_CHUNKS_GENERATED.size()
        );
    }

    public static void reset() {
        AI_DECISIONS.set(0);
        PATHFINDER_CALLS.set(0);
        PATH_NODES_PLANNED.set(0);
        PATH_STEPS_COMPLETED.set(0);
        RANDOM_TICK_TRANSITIONS.set(0);
        DIMENSION_TICKS_COMPLETED.set(0);
        INVENTORY_TRANSFERS_COMPLETED.set(0);
        LIGHT_UPDATE_POSITIONS_COMPLETED.set(0);
        LIGHT_SOURCE_TRANSITIONS.set(0);
        CHUNKS_LOAD_COMPLETED.set(0);
        CHUNKS_GENERATED.set(0);
        CHUNKS_UNLOADED.set(0);
        TARGET_CHUNKS_LOADED.clear();
        TARGET_CHUNKS_GENERATED.clear();
        DIMENSION_TICKS.clear();
        MAX_CONCURRENT_DIMENSION_TICKS.set(0);
    }

    private static long delta(long before, long after) {
        return Math.max(0L, after - before);
    }

    public record Snapshot(
            long aiDecisions,
            long pathfinderCalls,
            long pathNodesPlanned,
            long pathStepsCompleted,
            long randomTickTransitions,
            long dimensionTicksCompleted,
            long inventoryTransfersCompleted,
            long lightUpdatePositionsCompleted,
            long lightSourceTransitions,
            long chunksLoadCompleted,
            long chunksGenerated,
            long chunksUnloaded,
            long uniqueTargetChunksLoaded,
            long uniqueTargetChunksGenerated
    ) {
    }
}
