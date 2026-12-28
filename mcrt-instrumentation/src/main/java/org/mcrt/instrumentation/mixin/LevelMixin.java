package org.mcrt.instrumentation.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import org.mcrt.instrumentation.McrtCounters;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Level.class)
public abstract class LevelMixin {
    @Inject(
            method = "setBlock(Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;I)Z",
            at = @At("RETURN")
    )
    private void mcrt$countLightSourceTransition(
            BlockPos pos,
            BlockState newState,
            int flags,
            CallbackInfoReturnable<Boolean> cir
    ) {
        if (cir.getReturnValue()) {
            BlockState oldState = ((Level) (Object) this).getBlockState(pos);
            if (oldState.getLightEmission() != newState.getLightEmission()) {
                McrtCounters.LIGHT_SOURCE_TRANSITIONS.incrementAndGet();
            }
        }
    }
}
