package org.mcrt.instrumentation.mixin;

import net.minecraft.server.MinecraftServer;
import org.mcrt.instrumentation.McrtTelemetry;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.function.BooleanSupplier;

@Mixin(MinecraftServer.class)
public abstract class MinecraftServerTickMixin {
    @Inject(method = "tickServer(Ljava/util/function/BooleanSupplier;)V", at = @At("HEAD"))
    private void mcrt$startTick(BooleanSupplier haveTime, CallbackInfo ci) {
        McrtTelemetry.beginServerTick();
    }

    @Inject(method = "tickServer(Ljava/util/function/BooleanSupplier;)V", at = @At("RETURN"))
    private void mcrt$endTick(BooleanSupplier haveTime, CallbackInfo ci) {
        McrtTelemetry.endServerTick();
    }
}
