package org.mcrt.fabric;

import com.mojang.brigadier.arguments.StringArgumentType;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

public final class McrtFabricRuntime implements ModInitializer {
    @Override
    public void onInitialize() {
        CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) ->
            dispatcher.register(Commands.literal("mcrt")
                .requires(source -> source.hasPermission(4))
                .then(Commands.literal("warmup")
                    .then(Commands.argument("primary_counter", StringArgumentType.word())
                        .executes(context -> {
                            String counter = StringArgumentType.getString(context, "primary_counter");
                            McrtTelemetry.startWarmup(context.getSource().getServer(), counter);
                            context.getSource().sendSuccess(() -> Component.literal("MCRT warm-up phase started: " + counter), true);
                            return 1;
                        })))
                .then(Commands.literal("post")
                    .then(Commands.argument("primary_counter", StringArgumentType.word())
                        .executes(context -> {
                            String counter = StringArgumentType.getString(context, "primary_counter");
                            McrtTelemetry.startPostWarmup(context.getSource().getServer(), counter);
                            context.getSource().sendSuccess(() -> Component.literal("MCRT post-warm-up phase started: " + counter), true);
                            return 1;
                        })))
                .then(Commands.literal("status").executes(context -> {
                    context.getSource().sendSuccess(() -> Component.literal(McrtTelemetry.status()), false);
                    return 1;
                }))
            )
        );
    }
}
