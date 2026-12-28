package org.mcrt.instrumentation.mixin;

import net.minecraft.server.level.ServerLevel;
import org.mcrt.instrumentation.McrtCounters;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.function.BooleanSupplier;

@Mixin(ServerLevel.class)
public abstract class ServerLevelMixin {
    @Inject(method = "tick(Ljava/util/function/BooleanSupplier;)V", at = @At("HEAD"))
    private void mcrt$beginDimensionTick(BooleanSupplier shouldKeepTicking, CallbackInfo ci) {
        McrtCounters.beginDimensionTick((ServerLevel) (Object) this);
    }

    @Inject(method = "tick(Ljava/util/function/BooleanSupplier;)V", at = @At("RETURN"))
    private void mcrt$endDimensionTick(BooleanSupplier shouldKeepTicking, CallbackInfo ci) {
        McrtCounters.endDimensionTick((ServerLevel) (Object) this);
    }
}
