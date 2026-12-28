package org.mcrt.fabric.mixin;

import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ChunkResult;
import net.minecraft.server.level.ServerChunkCache;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.ai.goal.GoalSelector;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.HopperBlockEntity;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.lighting.LevelLightEngine;
import net.minecraft.world.level.pathfinder.Path;
import org.mcrt.fabric.McrtTelemetry;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import java.util.ArrayDeque;
import java.util.concurrent.CompletableFuture;
import java.util.function.BooleanSupplier;

@Mixin(MinecraftServer.class)
abstract class MinecraftServerTickMixin {
    @Inject(method="tickServer(Ljava/util/function/BooleanSupplier;)V",at=@At("HEAD"))
    private void mcrt$beginTick(BooleanSupplier haveTime,CallbackInfo ci){ McrtTelemetry.tickStart(); }
    @Inject(method="tickServer(Ljava/util/function/BooleanSupplier;)V",at=@At("RETURN"))
    private void mcrt$endTick(BooleanSupplier haveTime,CallbackInfo ci){ McrtTelemetry.tickEnd((MinecraftServer)(Object)this); }
}

@Mixin(ServerLevel.class)
abstract class ServerLevelTickMixin {
    @Inject(method="tick(Ljava/util/function/BooleanSupplier;)V",at=@At("HEAD"))
    private void mcrt$beginDimensionTick(BooleanSupplier haveTime,CallbackInfo ci){ McrtTelemetry.dimensionTickStart(); }
    @Inject(method="tick(Ljava/util/function/BooleanSupplier;)V",at=@At("RETURN"))
    private void mcrt$endDimensionTick(BooleanSupplier haveTime,CallbackInfo ci){ McrtTelemetry.dimensionTickEnd(); }
}

@Mixin(GoalSelector.class)
abstract class GoalSelectorMixin {
    @Inject(method="tick()V",at=@At("RETURN"))
    private void mcrt$completedGoalEvaluation(CallbackInfo ci){ McrtTelemetry.increment("completed_ai_decisions"); }
}

@Mixin(Path.class)
abstract class PathMixin {
    @Inject(method="advance()V",at=@At("RETURN"))
    private void mcrt$completedPathStep(CallbackInfo ci){ McrtTelemetry.increment("completed_path_steps"); }
}

@Mixin(BlockBehaviour.BlockStateBase.class)
abstract class RandomTickMixin {
    @Inject(method="randomTick(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Lnet/minecraft/util/RandomSource;)V",at=@At("HEAD"))
    private void mcrt$before(ServerLevel level,BlockPos pos,RandomSource random,CallbackInfo ci){
        if(McrtTelemetry.recording()) McrtTelemetry.beginRandomTick(level.getBlockState(pos));
    }
    @Inject(method="randomTick(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Lnet/minecraft/util/RandomSource;)V",at=@At("RETURN"))
    private void mcrt$after(ServerLevel level,BlockPos pos,RandomSource random,CallbackInfo ci){
        BlockState before=McrtTelemetry.endRandomTick();
        if(before!=null && !before.equals(level.getBlockState(pos))) McrtTelemetry.increment("eligible_block_state_transitions");
    }
}

@Mixin(HopperBlockEntity.class)
abstract class HopperTransferMixin {
    @Inject(method="tryMoveItems(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;Lnet/minecraft/world/level/block/entity/HopperBlockEntity;Ljava/util/function/BooleanSupplier;)Z",at=@At("RETURN"))
    private static void mcrt$transfer(Level level,BlockPos pos,BlockState state,HopperBlockEntity hopper,BooleanSupplier action,CallbackInfoReturnable<Boolean> cir){
        if(Boolean.TRUE.equals(cir.getReturnValue())) McrtTelemetry.increment("inventory_transfers_completed");
    }
}

@Mixin(ServerChunkCache.class)
abstract class ServerChunkCacheMixin {
    @Inject(method="getChunkFuture(IILnet/minecraft/world/level/chunk/status/ChunkStatus;Z)Ljava/util/concurrent/CompletableFuture;",at=@At("RETURN"))
    private void mcrt$chunkFuture(int x,int z,ChunkStatus status,boolean loadOrGenerate,CallbackInfoReturnable<CompletableFuture<ChunkResult<ChunkAccess>>> cir){
        if(!McrtTelemetry.recording() || status!=ChunkStatus.FULL) return;
        McrtTelemetry.increment("chunks_requested");
        CompletableFuture<ChunkResult<ChunkAccess>> future=cir.getReturnValue();
        if(future!=null) future.whenComplete((result,error)->{
            if(error==null && result!=null && result.isSuccess()) McrtTelemetry.increment("chunks_completed");
        });
    }
}

@Mixin(LevelLightEngine.class)
abstract class LevelLightEngineMixin {
    @Inject(method="runLightUpdates()I",at=@At("RETURN"))
    private void mcrt$lightTasks(CallbackInfoReturnable<Integer> cir){
        Integer count=cir.getReturnValue();
        if(count!=null && count>0) McrtTelemetry.increment("light_engine_tasks_processed",count.longValue());
    }
}

@Pseudo
@Mixin(targets="ca.spottedleaf.starlight.common.light.StarLightEngine",remap=false)
abstract class ScalableLuxMixin {
    @Inject(method="postLightUpdate(III)V",at=@At("HEAD"),remap=false)
    private void mcrt$lightPosition(int x,int y,int z,CallbackInfo ci){
        McrtTelemetry.increment("light_update_positions_completed");
    }
}
