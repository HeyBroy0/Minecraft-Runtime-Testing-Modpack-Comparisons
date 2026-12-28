package org.mcrt.instrumentation;

import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerChunkEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

public final class McrtInstrumentation implements ModInitializer {
    @Override
    public void onInitialize() {
        ServerTickEvents.END_SERVER_TICK.register(server -> McrtCounters.SERVER_TICKS.incrementAndGet());
        ServerChunkEvents.CHUNK_LOAD.register((world, chunk, generated) -> McrtCounters.recordChunkLoad(chunk.getPos(), generated));
        ServerChunkEvents.CHUNK_UNLOAD.register((world, chunk) -> McrtCounters.recordChunkUnload(chunk.getPos()));

        CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) ->
                dispatcher.register(Commands.literal("mcrt")
                        .then(Commands.literal("reset").executes(context -> {
                            McrtCounters.reset();
                            McrtTelemetry.reset();
                            context.getSource().sendSuccess(() -> Component.literal("MCRT counters reset."), false);
                            return 1;
                        }))
                        .then(Commands.literal("targets")
                                .then(Commands.argument("startChunkX", IntegerArgumentType.integer())
                                        .then(Commands.argument("startChunkZ", IntegerArgumentType.integer())
                                                .then(Commands.argument("width", IntegerArgumentType.integer(1, 128))
                                                        .executes(context -> {
                                                            int x = IntegerArgumentType.getInteger(context, "startChunkX");
                                                            int z = IntegerArgumentType.getInteger(context, "startChunkZ");
                                                            int width = IntegerArgumentType.getInteger(context, "width");
                                                            McrtCounters.setTargetSquare(x, z, width);
                                                            context.getSource().sendSuccess(() ->
                                                                    Component.literal("MCRT target manifest set to "
                                                                            + (width * width) + " chunks."), false);
                                                            return width * width;
                                                        })))))
                        .then(Commands.literal("warmup")
                                .then(Commands.argument("workload", StringArgumentType.word())
                                        .executes(context -> {
                                            String workload = StringArgumentType.getString(context, "workload");
                                            McrtTelemetry.startWarmup(context.getSource().getServer(), workload);
                                            context.getSource().sendSuccess(() ->
                                                    Component.literal("MCRT warm-up started for " + workload), false);
                                            return 1;
                                        })))
                        .then(Commands.literal("post").executes(context -> {
                            McrtTelemetry.startPostWarmup(context.getSource().getServer());
                            context.getSource().sendSuccess(() ->
                                    Component.literal("MCRT post-warm-up measurement started."), false);
                            return 1;
                        }))
                ));
    }
}
