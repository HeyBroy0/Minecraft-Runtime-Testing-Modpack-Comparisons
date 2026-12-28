package org.mcrt.instrumentation.mixin;

import org.mcrt.instrumentation.McrtCounters;
import net.minecraft.world.entity.Mob;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Mob.class)
public abstract class MobMixin {
    @Inject(method = "serverAiStep()V", at = @At("RETURN"))
    private void mcrt$countAiDecision(CallbackInfo ci) {
        McrtCounters.AI_DECISIONS.incrementAndGet();
    }
}
