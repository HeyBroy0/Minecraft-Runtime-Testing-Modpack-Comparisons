package org.mcrt.instrumentation.mixin;

import net.minecraft.world.level.lighting.LevelLightEngine;
import org.mcrt.instrumentation.McrtCounters;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(LevelLightEngine.class)
public abstract class LevelLightEngineMixin {
    @Inject(method = "runLightUpdates()I", at = @At("RETURN"))
    private void mcrt$countLightPositions(CallbackInfoReturnable<Integer> cir) {
        int processed = cir.getReturnValue();
        if (processed > 0) {
            McrtCounters.LIGHT_UPDATE_POSITIONS_COMPLETED.addAndGet(processed);
        }
    }
}
