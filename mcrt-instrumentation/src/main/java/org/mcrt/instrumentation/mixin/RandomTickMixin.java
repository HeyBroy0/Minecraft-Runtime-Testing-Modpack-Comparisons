package org.mcrt.instrumentation.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.state.BlockState;
import org.mcrt.instrumentation.McrtCounters;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(targets = "net.minecraft.world.level.block.state.BlockBehaviour$BlockStateBase")
public abstract class RandomTickMixin {
    @Unique
    private static final ThreadLocal<BlockState> MCRT_BEFORE_RANDOM_TICK = new ThreadLocal<>();

    @Inject(
            method = "randomTick(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Lnet/minecraft/util/RandomSource;)V",
            at = @At("HEAD")
    )
    private void mcrt$captureBefore(ServerLevel level, BlockPos pos, RandomSource random, CallbackInfo ci) {
        MCRT_BEFORE_RANDOM_TICK.set(level.getBlockState(pos));
    }

    @Inject(
            method = "randomTick(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Lnet/minecraft/util/RandomSource;)V",
            at = @At("RETURN")
    )
    private void mcrt$countTransition(ServerLevel level, BlockPos pos, RandomSource random, CallbackInfo ci) {
        BlockState before = MCRT_BEFORE_RANDOM_TICK.get();
        BlockState after = level.getBlockState(pos);
        if (before != null && !before.equals(after)) {
            McrtCounters.RANDOM_TICK_TRANSITIONS.incrementAndGet();
        }
        MCRT_BEFORE_RANDOM_TICK.remove();
    }
}
