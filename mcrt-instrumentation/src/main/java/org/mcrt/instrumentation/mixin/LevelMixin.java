package org.mcrt.instrumentation.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import org.mcrt.instrumentation.McrtCounters;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Level.class)
public abstract class LevelMixin {
    @Unique
    private static final ThreadLocal<BlockState> MCRT_BEFORE_SET_BLOCK = new ThreadLocal<>();

    @Inject(
            method = "setBlock(Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;II)Z",
            at = @At("HEAD")
    )
    private void mcrt$captureLightSourceBefore(
            BlockPos pos,
            BlockState newState,
            int flags,
            int updateLimit,
            CallbackInfoReturnable<Boolean> cir
    ) {
        MCRT_BEFORE_SET_BLOCK.set(((Level) (Object) this).getBlockState(pos));
    }

    @Inject(
            method = "setBlock(Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;II)Z",
            at = @At("RETURN")
    )
    private void mcrt$countLightSourceTransition(
            BlockPos pos,
            BlockState newState,
            int flags,
            int updateLimit,
            CallbackInfoReturnable<Boolean> cir
    ) {
        BlockState before = MCRT_BEFORE_SET_BLOCK.get();
        BlockState after = ((Level) (Object) this).getBlockState(pos);
        if (cir.getReturnValue() && before != null
                && before.getLightEmission() != after.getLightEmission()) {
            McrtCounters.LIGHT_SOURCE_TRANSITIONS.incrementAndGet();
        }
        MCRT_BEFORE_SET_BLOCK.remove();
    }
}
