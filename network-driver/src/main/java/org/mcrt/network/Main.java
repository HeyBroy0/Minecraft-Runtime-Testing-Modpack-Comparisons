package org.mcrt.network;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonObject;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import org.cloudburstmc.math.vector.Vector3i;
import org.geysermc.mcprotocollib.network.Session;
import org.geysermc.mcprotocollib.network.event.session.ConnectedEvent;
import org.geysermc.mcprotocollib.network.event.session.DisconnectedEvent;
import org.geysermc.mcprotocollib.network.event.session.SessionAdapter;
import org.geysermc.mcprotocollib.network.factory.ClientNetworkSessionFactory;
import org.geysermc.mcprotocollib.network.session.ClientNetworkSession;
import org.geysermc.mcprotocollib.protocol.MinecraftConstants;
import org.geysermc.mcprotocollib.protocol.MinecraftProtocol;
import org.geysermc.mcprotocollib.protocol.packet.common.clientbound.ClientboundKeepAlivePacket;
import org.geysermc.mcprotocollib.protocol.packet.common.clientbound.ClientboundPingPacket;
import org.geysermc.mcprotocollib.protocol.packet.common.serverbound.ServerboundClientInformationPacket;
import org.geysermc.mcprotocollib.protocol.packet.common.serverbound.ServerboundKeepAlivePacket;
import org.geysermc.mcprotocollib.protocol.packet.common.serverbound.ServerboundPongPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.clientbound.ClientboundLoginPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.clientbound.ClientboundSystemChatPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.clientbound.entity.player.ClientboundPlayerPositionPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.serverbound.level.ServerboundAcceptTeleportationPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.serverbound.ServerboundPlayerLoadedPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.serverbound.player.ServerboundMovePlayerPosRotPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.serverbound.player.ServerboundSetCarriedItemPacket;
import org.geysermc.mcprotocollib.protocol.packet.ingame.serverbound.player.ServerboundUseItemOnPacket;
import org.geysermc.mcprotocollib.protocol.packet.login.clientbound.ClientboundLoginFinishedPacket;
import org.geysermc.mcprotocollib.protocol.data.game.entity.object.Direction;
import org.geysermc.mcprotocollib.protocol.data.game.entity.player.Hand;
import org.geysermc.mcprotocollib.protocol.data.game.entity.player.HandPreference;
import org.geysermc.mcprotocollib.protocol.data.game.entity.player.PositionElement;
import org.geysermc.mcprotocollib.protocol.data.game.setting.ChatVisibility;
import org.geysermc.mcprotocollib.protocol.data.game.setting.ParticleStatus;
import org.geysermc.mcprotocollib.protocol.data.game.setting.SkinPart;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.regex.Pattern;

public final class Main {
    private static final Gson GSON = new GsonBuilder().serializeNulls().setPrettyPrinting().create();
    private static final Set<Integer> CLIENT_LEVELS = Set.of(1, 5, 10);
    private static final long RTT_MAX_ONE_WAY_MS = 30_000L;

    private Main() {}

    public static void main(String[] args) throws Exception {
        Map<String, String> options = parseArgs(args);
        String host = options.getOrDefault("--host", "127.0.0.1");
        int port = integerOption(options, "--port", 25565);
        int clients = integerOption(options, "--clients", 1);
        int warmupSeconds = integerOption(options, "--warmup-seconds", 300);
        int measurementSeconds = integerOption(options, "--measurement-seconds", 180);
        int minimumRtt = integerOption(options, "--minimum-rtt-samples-per-client", 10);
        int rampSeconds = integerOption(options, "--join-ramp-seconds", 5);
        int blockX = integerOption(options, "--block-x", 0);
        int blockY = integerOption(options, "--block-y", 64);
        int blockZ = integerOption(options, "--block-z", 1);
        Path resultPath = Path.of(required(options, "--result"));
        Path serverMetricsPath = Path.of(required(options, "--server-metrics-json"));
        Path measurementWindowPath = Path.of(required(options, "--measurement-window-json"));

        requireLoopback(host);
        if (!CLIENT_LEVELS.contains(clients)) {
            throw new IllegalArgumentException("--clients must be one of 1, 5, or 10");
        }
        if (port < 1 || port > 65535 || warmupSeconds < 300 || measurementSeconds < 180
                || minimumRtt < 10 || rampSeconds < 0) {
            throw new IllegalArgumentException("invalid network campaign timing or count");
        }
        Driver driver = new Driver(host, port, clients, warmupSeconds, measurementSeconds,
                minimumRtt, rampSeconds, blockX, blockY, blockZ, serverMetricsPath,
                measurementWindowPath);
        Map<String, Object> result = driver.run();
        Path parent = resultPath.toAbsolutePath().getParent();
        if (parent != null) Files.createDirectories(parent);
        Files.writeString(resultPath, GSON.toJson(result) + System.lineSeparator(), StandardCharsets.UTF_8);
        System.out.println("MCRT_NETWORK_RESULT " + resultPath.toAbsolutePath());
    }

    private static Map<String, String> parseArgs(String[] args) {
        Map<String, String> out = new HashMap<>();
        for (int i = 0; i < args.length; i++) {
            String key = args[i];
            if (!key.startsWith("--") || i + 1 >= args.length) {
                throw new IllegalArgumentException("arguments must be --name value pairs");
            }
            if (out.putIfAbsent(key, args[++i]) != null) {
                throw new IllegalArgumentException("duplicate option " + key);
            }
        }
        return out;
    }

    private static String required(Map<String, String> options, String key) {
        String value = options.get(key);
        if (value == null || value.isBlank()) throw new IllegalArgumentException(key + " is required");
        return value;
    }

    private static int integerOption(Map<String, String> options, String key, int defaultValue) {
        String value = options.get(key);
        try { return value == null ? defaultValue : Integer.parseInt(value); }
        catch (NumberFormatException e) { throw new IllegalArgumentException(key + " must be an integer", e); }
    }

    private static void requireLoopback(String host) throws UnknownHostException {
        InetAddress[] addresses = InetAddress.getAllByName(host);
        if (addresses.length == 0) throw new IllegalArgumentException("host did not resolve");
        for (InetAddress address : addresses) {
            if (!address.isLoopbackAddress()) {
                throw new IllegalArgumentException("network benchmark clients may connect only to loopback");
            }
        }
    }

    private static final class Driver {
        private final String host;
        private final int port;
        private final int clientCount;
        private final int warmupSeconds;
        private final int measurementSeconds;
        private final int minimumRtt;
        private final int rampSeconds;
        private final int blockX, blockY, blockZ;
        private final Path serverMetricsPath;
        private final Path measurementWindowPath;
        private volatile long measurementStartEpochMs;
        private volatile long measurementEndEpochMs;
        private final List<Bot> bots = new ArrayList<>();
        private final ScheduledExecutorService actions = Executors.newScheduledThreadPool(12);
        private volatile long measurementStartNanos;
        private volatile long measurementEndNanos;
        private long processCpuStartNanos;

        private Driver(String host, int port, int clientCount, int warmupSeconds,
                       int measurementSeconds, int minimumRtt, int rampSeconds,
                       int blockX, int blockY, int blockZ, Path serverMetricsPath,
                       Path measurementWindowPath) {
            this.host = host;
            this.port = port;
            this.clientCount = clientCount;
            this.warmupSeconds = warmupSeconds;
            this.measurementSeconds = measurementSeconds;
            this.minimumRtt = minimumRtt;
            this.rampSeconds = rampSeconds;
            this.blockX = blockX;
            this.blockY = blockY;
            this.blockZ = blockZ;
            this.serverMetricsPath = serverMetricsPath;
            this.measurementWindowPath = measurementWindowPath;
        }

        private Map<String, Object> run() throws Exception {
            long joinStart = System.nanoTime();
            try {
                for (int i = 0; i < clientCount; i++) {
                    String username = String.format("MCRT%04d", i + 1);
                    Bot bot = new Bot(username, host, port, blockX, blockY, blockZ);
                    bots.add(bot);
                    bot.connect();
                    if (i + 1 < clientCount && rampSeconds > 0) {
                        Thread.sleep(rampSeconds * 1000L);
                    }
                }

                for (Bot bot : bots) {
                    if (!bot.playReady.await(60, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("client failed to reach Minecraft play state: " + bot.username);
                    }
                }

                long warmupStart = System.nanoTime();
                for (Bot bot : bots) {
                    bot.startActions(actions, warmupStart, warmupSeconds, measurementSeconds);
                }
                Thread.sleep(warmupSeconds * 1000L);

                measurementStartNanos = System.nanoTime();
                measurementStartEpochMs = System.currentTimeMillis();
                measurementEndNanos = measurementStartNanos + TimeUnit.SECONDS.toNanos(measurementSeconds);
                measurementEndEpochMs = measurementStartEpochMs + TimeUnit.SECONDS.toMillis(measurementSeconds);
                processCpuStartNanos = processCpuTimeNanos();
                writeMeasurementWindow("running");
                for (Bot bot : bots) bot.beginMeasurement(measurementStartNanos, measurementEndNanos);
                Thread.sleep(measurementSeconds * 1000L);
                for (Bot bot : bots) bot.endMeasurement();
                writeMeasurementWindow("complete");
                Thread.sleep(1500);

                long processCpuEndNanos = processCpuTimeNanos();
                Map<String, Object> output = buildResult(processCpuStartNanos, processCpuEndNanos);
                validateResult(output);
                return output;
            } finally {
                for (Bot bot : bots) bot.close();
                actions.shutdownNow();
                actions.awaitTermination(5, TimeUnit.SECONDS);
            }
        }

        private Map<String, Object> buildResult(long cpuStart, long cpuEnd) throws Exception {
            JsonObject serverMetrics = awaitServerMetrics();
            List<Double> allRtt = new ArrayList<>();
            List<Double> joinTimes = new ArrayList<>();
            List<Double> lag = new ArrayList<>();
            List<Map<String, Object>> perClient = new ArrayList<>();
            long actionsExpected = 0, actionsCompleted = 0;
            long packetIn = 0, packetOut = 0, bytesIn = 0, bytesOut = 0;
            int disconnects = 0;

            for (Bot bot : bots) {
                List<Double> rtts = bot.rttSamplesSnapshot();
                allRtt.addAll(rtts);
                joinTimes.add(bot.joinSeconds);
                lag.addAll(bot.actionSchedulerLagSnapshot());
                actionsExpected += bot.actionsExpected.get();
                actionsCompleted += bot.actionsCompleted.get();
                packetIn += bot.packetsIn.get();
                packetOut += bot.packetsOut.get();
                bytesIn += bot.bytesIn.get();
                bytesOut += bot.bytesOut.get();
                disconnects += bot.unexpectedDisconnects.get();

                Map<String, Object> row = new HashMap<>();
                row.put("client_id", bot.username);
                row.put("play_state_reached", bot.playReady.getCount() == 0);
                row.put("join_seconds", bot.joinSeconds);
                row.put("rtt_sample_count", rtts.size());
                row.put("rtt_p50_ms", percentile(rtts, 0.50));
                row.put("rtt_p95_ms", percentile(rtts, 0.95));
                row.put("rtt_p99_ms", percentile(rtts, 0.99));
                row.put("rtt_max_ms", rtts.stream().mapToDouble(Double::doubleValue).max().orElse(0));
                row.put("actions_expected", bot.actionsExpected.get());
                row.put("actions_completed", bot.actionsCompleted.get());
                row.put("movement_sequences_completed", bot.movementCompleted.get());
                row.put("hotbar_selection_cycles_completed", bot.hotbarCompleted.get());
                row.put("block_interactions_completed", bot.blockCompleted.get());
                perClient.add(row);
            }

            double seconds = measurementSeconds;
            Map<String, Object> metrics = new HashMap<>();
            metrics.put("rtt_sample_count", allRtt.size());
            metrics.put("join_time_p50_seconds", percentile(joinTimes, 0.50));
            metrics.put("join_time_p95_seconds", percentile(joinTimes, 0.95));
            metrics.put("rtt_p50_ms", percentile(allRtt, 0.50));
            metrics.put("rtt_p95_ms", percentile(allRtt, 0.95));
            metrics.put("rtt_p99_ms", percentile(allRtt, 0.99));
            metrics.put("rtt_max_ms", allRtt.stream().mapToDouble(Double::doubleValue).max().orElse(0));
            metrics.put("packets_in_per_second", packetIn / seconds);
            metrics.put("packets_out_per_second", packetOut / seconds);
            metrics.put("wire_bytes_in_per_second", bytesIn / seconds);
            metrics.put("wire_bytes_out_per_second", bytesOut / seconds);
            metrics.put("client_action_scheduler_lag_p95_ms", percentile(lag, 0.95));
            metrics.put("client_driver_cpu_seconds", Math.max(0, cpuEnd - cpuStart) / 1_000_000_000.0);
            metrics.put("server_cpu_seconds", serverMetrics.get("server_cpu_seconds").getAsDouble());
            metrics.put("server_peak_rss_bytes", serverMetrics.get("server_peak_rss_bytes").getAsDouble());
            metrics.put("server_mspt_p50", serverMetrics.get("server_mspt_p50").getAsDouble());
            metrics.put("server_mspt_p95", serverMetrics.get("server_mspt_p95").getAsDouble());
            metrics.put("server_mspt_sample_count", serverMetrics.get("server_mspt_sample_count").getAsInt());
            metrics.put("server_rss_sample_count", serverMetrics.get("server_rss_sample_count").getAsInt());
            metrics.put("server_rss_sampling_interval_ms", serverMetrics.get("server_rss_sampling_interval_ms").getAsInt());
            metrics.put("server_cpu_start_skew_ms", serverMetrics.get("server_cpu_start_skew_ms").getAsLong());
            metrics.put("server_cpu_end_skew_ms", serverMetrics.get("server_cpu_end_skew_ms").getAsLong());


            Map<String, Object> result = new HashMap<>();
            result.put("schema_version", 1);
            result.put("expected_client_count", clientCount);
            result.put("minimum_rtt_samples_per_client", minimumRtt);
            result.put("successful_joins", bots.size());
            result.put("unexpected_disconnects", disconnects);
            result.put("actions_expected", actionsExpected);
            result.put("actions_completed", actionsCompleted);
            result.put("per_client", perClient);
            result.put("metrics", metrics);
            result.put("measurement_seconds", measurementSeconds);
            result.put("measurement_start_epoch_ms", measurementStartEpochMs);
            result.put("measurement_end_epoch_ms", measurementEndEpochMs);
            result.put("warmup_seconds", warmupSeconds);
            result.put("protocol", "Minecraft Java 26.3 / 777 via MCProtocolLib 26.3-4");
            result.put("rtt_method",
                    "Minecraft 26.3 monotonic KeepAlive send timestamp; loopback-only estimate is twice server-to-client elapsed time. Server echoes the original KeepAlive ID.");
            result.put("topology", "loopback-only; offline synthetic client identities");
            return result;
        }

        private void writeMeasurementWindow(String status) throws IOException {
            JsonObject window = new JsonObject();
            window.addProperty("schema_version", 1);
            window.addProperty("status", status);
            window.addProperty("measurement_start_epoch_ms", measurementStartEpochMs);
            window.addProperty("measurement_end_epoch_ms", measurementEndEpochMs);
            Path absolute = measurementWindowPath.toAbsolutePath();
            Path parent = absolute.getParent();
            if (parent != null) Files.createDirectories(parent);
            Path temporary = absolute.resolveSibling(absolute.getFileName() + ".tmp");
            Files.writeString(temporary, GSON.toJson(window) + System.lineSeparator(), StandardCharsets.UTF_8);
            Files.move(temporary, absolute, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        }

        private JsonObject awaitServerMetrics() throws Exception {
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(30);
            while (!Files.isRegularFile(serverMetricsPath) && System.nanoTime() < deadline) {
                Thread.sleep(100);
            }
            if (!Files.isRegularFile(serverMetricsPath)) {
                throw new IllegalStateException("server metrics sidecar did not publish its same-interval JSON file");
            }
            JsonObject metrics = GSON.fromJson(Files.readString(serverMetricsPath), JsonObject.class);
            for (String name : List.of("server_cpu_seconds", "server_peak_rss_bytes",
                    "server_mspt_p50", "server_mspt_p95")) {
                if (metrics == null || !metrics.has(name) || !metrics.get(name).isJsonPrimitive()
                        || !metrics.get(name).getAsJsonPrimitive().isNumber()
                        || !Double.isFinite(metrics.get(name).getAsDouble())
                        || metrics.get(name).getAsDouble() < 0) {
                    throw new IllegalArgumentException(
                            "same-interval server metrics file is missing finite non-negative " + name);
                }
            }
            long observedStart = requiredTimestamp(metrics, "measurement_start_epoch_ms");
            long observedEnd = requiredTimestamp(metrics, "measurement_end_epoch_ms");
            if (Math.abs(observedStart - measurementStartEpochMs) > 250
                    || Math.abs(observedEnd - measurementEndEpochMs) > 250) {
                throw new IllegalStateException(
                        "server metrics timestamps do not match the client measurement interval (±250 ms)");
            }
            long sampleStart = requiredTimestamp(metrics, "server_cpu_sample_start_epoch_ms");
            long sampleEnd = requiredTimestamp(metrics, "server_cpu_sample_end_epoch_ms");
            if (Math.abs(sampleStart - measurementStartEpochMs) > 250
                    || Math.abs(sampleEnd - measurementEndEpochMs) > 250) {
                throw new IllegalStateException(
                        "server CPU sample boundaries do not match the client measurement interval (±250 ms)");
            }
            if (!metrics.has("server_mspt_sample_count")
                    || !metrics.get("server_mspt_sample_count").isJsonPrimitive()
                    || !metrics.get("server_mspt_sample_count").getAsJsonPrimitive().isNumber()
                    || metrics.get("server_mspt_sample_count").getAsInt() < 100
                    || metrics.get("server_mspt_sample_count").getAsDouble()
                        != (double) metrics.get("server_mspt_sample_count").getAsInt()) {
                throw new IllegalArgumentException("server metrics require at least 100 integer MSPT samples");
            }
            if (!metrics.has("server_rss_sample_count")
                    || !metrics.get("server_rss_sample_count").isJsonPrimitive()
                    || !metrics.get("server_rss_sample_count").getAsJsonPrimitive().isNumber()
                    || metrics.get("server_rss_sample_count").getAsInt() < 2) {
                throw new IllegalArgumentException("server metrics require at least two RSS samples");
            }
            return metrics;
        }

        private long requiredTimestamp(JsonObject metrics, String key) {
            if (!metrics.has(key) || !metrics.get(key).isJsonPrimitive()
                    || !metrics.get(key).getAsJsonPrimitive().isNumber()) {
                throw new IllegalArgumentException("server metrics file requires integer " + key);
            }
            long value = metrics.get(key).getAsLong();
            if (value < 1 || metrics.get(key).getAsDouble() != (double) value) {
                throw new IllegalArgumentException("server metrics " + key + " must be a positive integer");
            }
            return value;
        }

        private void validateResult(Map<String, Object> result) {
            @SuppressWarnings("unchecked")
            List<Map<String, Object>> rows = (List<Map<String, Object>>) result.get("per_client");
            for (Bot bot : bots) {
                if (bot.rttSamplesSnapshot().size() < minimumRtt) {
                    throw new IllegalStateException(bot.username + " has fewer than " + minimumRtt + " RTT samples");
                }
                if (bot.actionsExpected.get() < 1 || bot.actionsCompleted.get() != bot.actionsExpected.get()) {
                    throw new IllegalStateException(bot.username + " did not complete every server-acknowledged action");
                }
                if (bot.actionTimeouts.get() != 0) {
                    throw new IllegalStateException(bot.username + " has unacknowledged action timeouts");
                }
            }
            if (bots.size() != clientCount) throw new IllegalStateException("client count mismatch");
            if (((Number) result.get("unexpected_disconnects")).intValue() != 0) {
                throw new IllegalStateException("unexpected client disconnect detected");
            }
            if (((Number) result.get("actions_completed")).longValue()
                    != ((Number) result.get("actions_expected")).longValue()) {
                throw new IllegalStateException("aggregate workload completion mismatch");
            }
        }

        private long processCpuTimeNanos() {
            var bean = ManagementFactory.getOperatingSystemMXBean();
            if (!(bean instanceof com.sun.management.OperatingSystemMXBean extended)) {
                throw new IllegalStateException("process CPU time is not supported by this JVM");
            }
            long value = extended.getProcessCpuTime();
            if (value < 0) throw new IllegalStateException("JVM did not expose process CPU time");
            return value;
        }
    }

    private static final class Bot extends SessionAdapter {
        private final String username;
        private final String host;
        private final int port;
        private final int blockX, blockY, blockZ;
        private final CountDownLatch playReady = new CountDownLatch(1);
        private final AtomicBoolean loginSeen = new AtomicBoolean();
        private final AtomicBoolean positionSeen = new AtomicBoolean();
        private final AtomicBoolean playerLoadedSent = new AtomicBoolean();
        private final AtomicBoolean plannedShutdown = new AtomicBoolean();
        private final AtomicInteger unexpectedDisconnects = new AtomicInteger();
        private final AtomicInteger packetsIn = new AtomicInteger();
        private final AtomicInteger packetsOut = new AtomicInteger();
        private final AtomicLong bytesIn = new AtomicLong();
        private final AtomicLong bytesOut = new AtomicLong();
        private final AtomicLong actionsExpected = new AtomicLong();
        private final AtomicLong actionsCompleted = new AtomicLong();
        private final AtomicLong movementCompleted = new AtomicLong();
        private final AtomicLong hotbarCompleted = new AtomicLong();
        private final AtomicLong blockCompleted = new AtomicLong();
        private final AtomicInteger actionTimeouts = new AtomicInteger();
        private final ConcurrentLinkedQueue<Double> rttSamples = new ConcurrentLinkedQueue<>();
        private final ConcurrentLinkedQueue<Double> lagSamples = new ConcurrentLinkedQueue<>();
        private final AtomicReference<PendingAction> pendingAction = new AtomicReference<>();
        private volatile ClientNetworkSession session;
        private volatile long measurementStart;
        private volatile long measurementEnd;
        private volatile long workloadStart;
        private volatile long nextMovementMs;
        private volatile long nextHotbarMs;
        private volatile long nextBlockMs;
        private volatile long lastActionTick;
        private volatile long measurementDurationNanos;
        private volatile boolean measurementArmed;
        private volatile double x, y, z;
        private volatile float yaw, pitch;
        private volatile boolean havePosition;
        private volatile int hotbarSlot;
        private volatile int movementStep;
        private volatile int sequence;
        private volatile long joinSecondsNanos;
        private volatile double joinSeconds;

        private Bot(String username, String host, int port, int blockX, int blockY, int blockZ) {
            this.username = username;
            this.host = host;
            this.port = port;
            this.blockX = blockX;
            this.blockY = blockY;
            this.blockZ = blockZ;
        }

        private void connect() throws InterruptedException {
            long started = System.nanoTime();
            MinecraftProtocol protocol = new MinecraftProtocol(username) {
                @Override
                public void newClientSession(Session createdSession) {
                    super.newClientSession(createdSession);
                    // Install after MCProtocolLib's default listener, before any
                    // connection events or inbound login packets can be dispatched.
                    createdSession.addListener(Bot.this);
                }
            };
            session = ClientNetworkSessionFactory.factory()
                    .setAddress(host, port)
                    .setProtocol(protocol)
                    .create();
            session.setFlag(MinecraftConstants.AUTOMATIC_KEEP_ALIVE_MANAGEMENT, false);
            session.addListener(new SessionAdapter() {
                @Override
                public void connected(ConnectedEvent event) {
                    session.getChannel().pipeline().addFirst("mcrt-traffic-" + username, new ChannelDuplexHandler() {
                        @Override
                        public void channelRead(ChannelHandlerContext ctx, Object msg) throws Exception {
                            if (measuring() && msg instanceof ByteBuf buf) bytesIn.addAndGet(buf.readableBytes());
                            else if (measuring() && msg instanceof ByteBufHolder holder) bytesIn.addAndGet(holder.content().readableBytes());
                            super.channelRead(ctx, msg);
                        }

                        @Override
                        public void write(ChannelHandlerContext ctx, Object msg, ChannelPromise promise) throws Exception {
                            if (measuring() && msg instanceof ByteBuf buf) bytesOut.addAndGet(buf.readableBytes());
                            else if (measuring() && msg instanceof ByteBufHolder holder) bytesOut.addAndGet(holder.content().readableBytes());
                            super.write(ctx, msg, promise);
                        }
                    });
                    // Bot listener is registered by MinecraftProtocol.newClientSession().
                }
            });
            session.connect(true);
            if (!playReady.await(60, TimeUnit.SECONDS)) {
                close();
                throw new IllegalStateException("Minecraft login/configuration/play handshake timed out for " + username);
            }
            joinSeconds = (System.nanoTime() - started) / 1_000_000_000.0;
        }

        private void startActions(ScheduledExecutorService executor, long start, int warmup, int measurement) {
            workloadStart = start;
            measurementStart = start + TimeUnit.SECONDS.toNanos(warmup);
            measurementEnd = measurementStart + TimeUnit.SECONDS.toNanos(measurement);
            measurementArmed = false;
            nextMovementMs = 0;
            nextHotbarMs = 0;
            nextBlockMs = 0;
            lastActionTick = 0;
            measurementDurationNanos = TimeUnit.SECONDS.toNanos(measurement);
            executor.scheduleAtFixedRate(this::actionTick, 0, 25, TimeUnit.MILLISECONDS);
        }

        private void beginMeasurement(long start, long end) {
            measurementStart = start;
            measurementEnd = end;
            measurementArmed = true;
            nextMovementMs = 0;
            nextHotbarMs = 0;
            nextBlockMs = 0;
            lastActionTick = 0;
        }

        private void endMeasurement() {
            measurementArmed = false;
            measurementStart = 0;
            measurementEnd = 0;
        }

        private boolean measuring() {
            long now = System.nanoTime();
            return measurementArmed && measurementStart > 0
                    && now >= measurementStart && now < measurementEnd;
        }

        private void actionTick() {
            if (session == null || !session.isConnected() || !havePosition) return;
            long now = System.nanoTime();
            if (workloadStart == 0 || now >= measurementEnd + TimeUnit.SECONDS.toNanos(10)) return;

            if (lastActionTick != 0 && measuring()) {
                double delta = (now - lastActionTick) / 1_000_000.0;
                lagSamples.add(Math.max(0, delta - 25.0));
            }
            lastActionTick = now;

            PendingAction pending = pendingAction.get();
            if (pending != null) {
                if (now - pending.sentAtNanos > TimeUnit.SECONDS.toNanos(10)
                        && actionTimeouts.get() == 0) {
                    actionTimeouts.incrementAndGet();
                }
                return;
            }

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(now - workloadStart);
            long measurementElapsedMs = now >= measurementStart && measurementStart > 0
                    ? TimeUnit.NANOSECONDS.toMillis(now - measurementStart) : -1;
            if (measurementArmed && measurementElapsedMs >= 0
                    && TimeUnit.MILLISECONDS.toNanos(measurementElapsedMs) < measurementDurationNanos) {
                if (measurementElapsedMs >= nextMovementMs) {
                    nextMovementMs = measurementElapsedMs + 10_000;
                    sendMovement(now);
                    return;
                }
                if (measurementElapsedMs >= nextBlockMs) {
                    nextBlockMs = measurementElapsedMs + 15_000;
                    sendBlock(now);
                    return;
                }
                if (measurementElapsedMs >= nextHotbarMs) {
                    nextHotbarMs = measurementElapsedMs + 30_000;
                    sendHotbar(now);
                }
            } else if (!measurementArmed && elapsedMs < TimeUnit.SECONDS.toMillis(300)) {
                // Representative warm-up actions use the same server-acknowledged
                // workload, but are not part of confirmatory measurement counters.
                if (elapsedMs >= nextMovementMs) {
                    nextMovementMs = elapsedMs + 10_000;
                    sendMovement(now);
                    return;
                }
                if (elapsedMs >= nextBlockMs) {
                    nextBlockMs = elapsedMs + 15_000;
                    sendBlock(now);
                    return;
                }
                if (elapsedMs >= nextHotbarMs) {
                    nextHotbarMs = elapsedMs + 30_000;
                    sendHotbar(now);
                }
            }
        }

        private void sendMovement(long now) {
            if (!reserve("movement", now)) return;
            x += (movementStep++ % 2 == 0) ? 0.35 : -0.35;
            session.send(new ServerboundMovePlayerPosRotPacket(true, false, x, y, z, yaw, pitch));
        }

        private void sendHotbar(long now) {
            if (!reserve("hotbar", now)) return;
            hotbarSlot = hotbarSlot == 0 ? 1 : 0;
            session.send(new ServerboundSetCarriedItemPacket(hotbarSlot));
        }

        private void sendBlock(long now) {
            if (!reserve("block", now)) return;
            sequence++;
            session.send(new ServerboundUseItemOnPacket(
                    Vector3i.from(blockX, blockY, blockZ),
                    Direction.UP,
                    Hand.MAIN_HAND,
                    0.5f, 0.5f, 0.5f,
                    false, false, sequence
            ));
        }

        private boolean reserve(String type, long now) {
            PendingAction candidate = new PendingAction(type, now, measuring());
            if (!pendingAction.compareAndSet(null, candidate)) return false;
            if (candidate.counted) actionsExpected.incrementAndGet();
            return true;
        }

        @Override
        public void packetReceived(Session session, org.geysermc.mcprotocollib.network.packet.Packet packet) {
            if (measuring()) packetsIn.incrementAndGet();

            if (packet instanceof ClientboundLoginFinishedPacket) {
                session.send(new ServerboundClientInformationPacket(
                        "en_us", 8, ChatVisibility.FULL, true, List.of(SkinPart.values()),
                        HandPreference.RIGHT_HAND, false, true, ParticleStatus.ALL
                ));
                return;
            }
            if (packet instanceof ClientboundLoginPacket login) {
                loginSeen.set(true);
                signalReady();
                return;
            }
            if (packet instanceof ClientboundPlayerPositionPacket position) {
                acknowledgeTeleport(session, position);
                // Minecraft 26.3 uses this packet to tell the server that the
                // client is ready to begin simulating its player entity.
                if (playerLoadedSent.compareAndSet(false, true)) {
                    session.send(ServerboundPlayerLoadedPacket.INSTANCE);
                }
                positionSeen.set(true);
                signalReady();
                return;
            }
            if (packet instanceof ClientboundKeepAlivePacket keepAlive) {
                long nowMillis = System.nanoTime() / 1_000_000L;
                long oneWayMillis = nowMillis - keepAlive.getPingId();
                if (measuring() && oneWayMillis >= 0 && oneWayMillis <= RTT_MAX_ONE_WAY_MS) {
                    // Minecraft 26.3 Util.getMillis() is backed by its NanoTimeSource.
                    // Both JVMs run on this same host and therefore share the JVM
                    // monotonic clock domain. Doubling the timestamp delta gives a
                    // symmetric-path loopback RTT estimate, not a separately timed
                    // client round trip.
                    rttSamples.add(oneWayMillis * 2.0);
                }
                session.send(new ServerboundKeepAlivePacket(keepAlive.getPingId()));
                return;
            }
            if (packet instanceof ClientboundPingPacket ping) {
                session.send(new ServerboundPongPacket(ping.getId()));
                return;
            }
            if (packet instanceof ClientboundSystemChatPacket chat) {
                String message = flatten(chat.getContent());
                acknowledgeAction(message);
            }
        }

        private void acknowledgeTeleport(Session session, ClientboundPlayerPositionPacket packet) {
            double px = packet.getPosition().getX();
            double py = packet.getPosition().getY();
            double pz = packet.getPosition().getZ();
            float pyaw = packet.getYRot();
            float ppitch = packet.getXRot();
            List<PositionElement> relative = packet.getRelatives();
            if (relative.contains(PositionElement.X)) px += x;
            if (relative.contains(PositionElement.Y)) py += y;
            if (relative.contains(PositionElement.Z)) pz += z;
            if (relative.contains(PositionElement.Y_ROT)) pyaw += yaw;
            if (relative.contains(PositionElement.X_ROT)) ppitch += pitch;
            x = px; y = py; z = pz; yaw = pyaw; pitch = ppitch; havePosition = true;
            session.send(new ServerboundAcceptTeleportationPacket(
                    packet.getId(), x, y, z, yaw, pitch
            ));
        }

        private void signalReady() {
            if (loginSeen.get() && positionSeen.get()) playReady.countDown();
        }

        private static String flatten(Component component) {
            StringBuilder out = new StringBuilder();
            if (component instanceof TextComponent text) out.append(text.content());
            for (Component child : component.children()) out.append(flatten(child));
            return out.toString();
        }

        private void acknowledgeAction(String message) {
            if (message == null || !message.contains("MCRT_ACK|")) return;
            PendingAction current = pendingAction.get();
            if (current == null) return;
            if (!message.contains("MCRT_ACK|" + current.type)) return;
            if (!pendingAction.compareAndSet(current, null)) return;
            if (current.counted) {
                actionsCompleted.incrementAndGet();
                switch (current.type) {
                    case "movement" -> movementCompleted.incrementAndGet();
                    case "hotbar" -> hotbarCompleted.incrementAndGet();
                    case "block" -> blockCompleted.incrementAndGet();
                    default -> { }
                }
            }
        }

        @Override
        public void packetSent(Session session, org.geysermc.mcprotocollib.network.packet.Packet packet) {
            if (measuring()) packetsOut.incrementAndGet();
        }

        @Override
        public void disconnected(DisconnectedEvent event) {
            if (!plannedShutdown.get() && workloadStart > 0 && (System.nanoTime() < measurementEnd + TimeUnit.SECONDS.toNanos(5))) {
                unexpectedDisconnects.incrementAndGet();
            }
        }

        private List<Double> rttSamplesSnapshot() {
            return new ArrayList<>(rttSamples);
        }

        private List<Double> actionSchedulerLagSnapshot() {
            return new ArrayList<>(lagSamples);
        }

        private void close() {
            plannedShutdown.set(true);
            if (session != null && session.isConnected()) {
                session.disconnect("MCRT observation complete");
                try { Thread.sleep(100); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
            }
        }
    }

    private record PendingAction(String type, long sentAtNanos, boolean counted) {}

    private static double percentile(List<Double> values, double percentile) {
        if (values.isEmpty()) return 0;
        List<Double> sorted = new ArrayList<>(values);
        sorted.sort(Comparator.naturalOrder());
        int index = Math.min(sorted.size() - 1, Math.max(0, (int) Math.ceil(percentile * sorted.size()) - 1));
        return sorted.get(index);
    }
}
