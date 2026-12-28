package org.mcrt.instrumentation.mixin;

import org.mcrt.instrumentation.McrtCounters;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.PathNavigationRegion;
import net.minecraft.world.level.pathfinder.Path;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

import java.util.Set;

@Mixin(targets = "net.minecraft.world.level.pathfinder.PathFinder")
public abstract class PathFinderMixin {
    @Inject(
            method = "findPath(Lnet/minecraft/world/level/PathNavigationRegion;Lnet/minecraft/world/entity/Mob;Ljava/util/Set;FIF)Lnet/minecraft/world/level/pathfinder/Path;",
            at = @At("RETURN")
    )
    private void mcrt$countPathSearch(
            PathNavigationRegion region,
            Mob mob,
            Set<BlockPos> targets,
            float maxPathLength,
            int reachRange,
            float maxVisitedNodesMultiplier,
            CallbackInfoReturnable<Path> cir
    ) {
        McrtCounters.PATHFINDER_CALLS.incrementAndGet();
        Path path = cir.getReturnValue();
        if (path != null) {
            McrtCounters.PATH_NODES_PLANNED.addAndGet(path.getNodeCount());
        }
    }
}
