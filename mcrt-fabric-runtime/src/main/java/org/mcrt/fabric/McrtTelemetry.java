package org.mcrt.fabric;

import com.google.gson.Gson;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.block.state.BlockState;
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class McrtTelemetry {
    private static final Gson GSON = new Gson();
    private static final long WINDOW_NANOS = 30_000_000_000L, POST_NANOS = 120_000_000_000L;
    private static final ScheduledExecutorService CLOCK = Executors.newSingleThreadScheduledExecutor(task -> {
        Thread thread = new Thread(task, "MCRT-Monotonic-Telemetry");
        thread.setDaemon(true);
        return thread;
    });
    private static volatile ConcurrentHashMap<String, LongAdder> counters = new ConcurrentHashMap<>();
    private static final ConcurrentLinkedQueue<Double> tickSamplesMs = new ConcurrentLinkedQueue<>();
    private static final ThreadLocal<Long> tickStartNanos = new ThreadLocal<>();
    private static final ThreadLocal<ArrayDeque<BlockState>> randomTickStates = ThreadLocal.withInitial(ArrayDeque::new);
    private static final AtomicLong latestServerTick = new AtomicLong();
    private static final AtomicInteger concurrentDimensionTicks = new AtomicInteger(), peakConcurrentDimensionTicks = new AtomicInteger();
    private static volatile PhaseSession session;
    private enum Phase { WARMUP, POST_WARMUP }

    private static final class PhaseSession {
        final Phase phase;
        final String primaryCounter;
        final long startNanos, startTick;
        long windowStartNanos, windowStartTick, windowStartWork;
        int windowIndex;
        ScheduledFuture<?> clockTask;
        PhaseSession(Phase phase, String primaryCounter, long now, long tick) {
            this.phase=phase; this.primaryCounter=primaryCounter; this.startNanos=now; this.startTick=tick;
            this.windowStartNanos=now; this.windowStartTick=tick; this.windowStartWork=counter(primaryCounter);
        }
    }

    private McrtTelemetry() {}
    public static void tickStart() { tickStartNanos.set(System.nanoTime()); }
    public static void tickEnd(MinecraftServer server) {
        Long start=tickStartNanos.get(); tickStartNanos.remove();
        latestServerTick.set(server.getTickCount());
        if(start!=null && session!=null) tickSamplesMs.add((System.nanoTime()-start)/1_000_000.0);
    }
    public static boolean recording() { return session!=null; }
    public static void increment(String name) { increment(name,1L); }
    public static void increment(String name,long amount) {
        if(amount>0 && session!=null) counters.computeIfAbsent(name,ignored->new LongAdder()).add(amount);
    }
    public static void beginRandomTick(BlockState state) { if(session!=null) randomTickStates.get().push(state); }
    public static BlockState endRandomTick() {
        ArrayDeque<BlockState> stack=randomTickStates.get(); return stack.isEmpty()?null:stack.pop();
    }
    public static void dimensionTickStart() {
        if(session!=null) {
            int active=concurrentDimensionTicks.incrementAndGet();
            peakConcurrentDimensionTicks.accumulateAndGet(active,Math::max);
        }
    }
    public static void dimensionTickEnd() {
        if(session!=null) {
            concurrentDimensionTicks.updateAndGet(value->Math.max(0,value-1));
            increment("dimension_ticks_completed");
        }
    }
    public static void startWarmup(MinecraftServer server,String primaryCounter) { startPhase(server,Phase.WARMUP,primaryCounter); }
    public static void startPostWarmup(MinecraftServer server,String primaryCounter) { startPhase(server,Phase.POST_WARMUP,primaryCounter); }

    private static synchronized void startPhase(MinecraftServer server,Phase phase,String primaryCounter) {
        if(primaryCounter==null || !primaryCounter.matches("[a-z][a-z0-9_]{1,63}"))
            throw new IllegalArgumentException("primary_counter must be a lowercase counter identifier");
        if(session!=null) throw new IllegalStateException("an MCRT timing phase is already active");
        counters=new ConcurrentHashMap<>(); tickSamplesMs.clear(); peakConcurrentDimensionTicks.set(0);
        latestServerTick.set(server.getTickCount());
        PhaseSession next=new PhaseSession(phase,primaryCounter,System.nanoTime(),server.getTickCount());
        session=next;
        next.clockTask=CLOCK.scheduleAtFixedRate(()->pulse(next),10,10,TimeUnit.MILLISECONDS);
    }

    private static void pulse(PhaseSession current) {
        if(session!=current) { if(current.clockTask!=null) current.clockTask.cancel(false); return; }
        long now=System.nanoTime(), tick=latestServerTick.get();
        if(current.phase==Phase.WARMUP) {
            if(now-current.windowStartNanos<WINDOW_NANOS) return;
            emitWarmupWindow(current,now,tick);
            current.windowIndex++;
            if(current.windowIndex==10) { session=null; current.clockTask.cancel(false); }
            else {
                current.windowStartNanos=now; current.windowStartTick=tick;
                current.windowStartWork=counter(current.primaryCounter);
            }
            return;
        }
        if(now-current.startNanos>=POST_NANOS) {
            emitPostWarmup(current,now,tick); session=null; current.clockTask.cancel(false);
        }
    }

    private static void emitWarmupWindow(PhaseSession current,long endNanos,long endTick) {
        long work=Math.max(0L,counter(current.primaryCounter)-current.windowStartWork);
        double duration=(endNanos-current.windowStartNanos)/1_000_000_000.0;
        Map<String,Object> event=new LinkedHashMap<>();
        event.put("schema_version",1); event.put("event_type","warmup_window"); event.put("index",current.windowIndex);
        event.put("start_seconds",(current.windowStartNanos-current.startNanos)/1_000_000_000.0);
        event.put("duration_seconds",duration); event.put("completed_work",work);
        event.put("throughput_per_second",duration>0?work/duration:0.0);
        event.put("monotonic_start_ns",current.windowStartNanos); event.put("monotonic_end_ns",endNanos);
        event.put("server_tick_start",current.windowStartTick); event.put("server_tick_end",endTick);
        event.put("active_workers_peak",peakConcurrentDimensionTicks.get());
        addTickStatistics(event); addCompilationStatistics(event); emit(event);
    }

    private static void emitPostWarmup(PhaseSession current,long endNanos,long endTick) {
        long work=counter(current.primaryCounter);
        double duration=(endNanos-current.startNanos)/1_000_000_000.0;
        Map<String,Object> event=new LinkedHashMap<>();
        event.put("schema_version",1); event.put("event_type","post_warmup"); event.put("duration_seconds",duration);
        event.put("completed_work",work); event.put("throughput_per_second",duration>0?work/duration:0.0);
        event.put("monotonic_start_ns",current.startNanos); event.put("monotonic_end_ns",endNanos);
        event.put("server_tick_start",current.startTick); event.put("server_tick_end",endTick);
        event.put("active_workers_peak",peakConcurrentDimensionTicks.get());
        addTickStatistics(event); addCompilationStatistics(event); emit(event);
        Map<String,Object> completion=new LinkedHashMap<>();
        completion.put("schema_version",1); completion.put("event_type","workload_completion");
        completion.put("counters",snapshotCounters());
        // Empty proof fields force host rejection until workload-specific fixture verifiers exist.
        completion.put("correctness_checks",Map.of()); completion.put("reference_hashes",Map.of());
        emit(completion);
    }

    private static void addTickStatistics(Map<String,Object> event) {
        List<Double> values=new ArrayList<>(); Double sample;
        while((sample=tickSamplesMs.poll())!=null) values.add(sample);
        values.sort(Double::compareTo);
        event.put("mspt_sample_count",values.size());
        event.put("mspt_mean_ms",values.stream().mapToDouble(Double::doubleValue).average().orElse(0.0));
        event.put("mspt_p50_ms",percentile(values,0.50)); event.put("mspt_p95_ms",percentile(values,0.95));
        event.put("mspt_p99_ms",percentile(values,0.99));
        event.put("tick_measurement_source","MinecraftServer.tickServer/System.nanoTime");
    }
    private static double percentile(List<Double> sorted,double q) {
        if(sorted.isEmpty()) return 0.0;
        int index=(int)Math.ceil(q*sorted.size())-1;
        return sorted.get(Math.max(0,Math.min(sorted.size()-1,index)));
    }
    private static void addCompilationStatistics(Map<String,Object> event) {
        CompilationMXBean bean=ManagementFactory.getCompilationMXBean();
        boolean supported=bean!=null && bean.isCompilationTimeMonitoringSupported();
        event.put("jit_compilation_time_ms_available",supported);
        event.put("jit_compilation_time_ms",supported?bean.getTotalCompilationTime():null);
    }
    private static long counter(String name) { LongAdder value=counters.get(name); return value==null?0L:value.sum(); }
    private static Map<String,Long> snapshotCounters() {
        Map<String,Long> result=new LinkedHashMap<>(); counters.forEach((name,value)->result.put(name,value.sum())); return result;
    }
    private static void emit(Map<String,Object> event) { System.out.println("MCRT_TELEMETRY_V1 "+GSON.toJson(event)); }
    public static String status() {
        PhaseSession current=session;
        return current==null?"no active timing phase":
            "phase="+current.phase+", primary_counter="+current.primaryCounter+", elapsed_seconds="+((System.nanoTime()-current.startNanos)/1_000_000_000.0);
    }
}
