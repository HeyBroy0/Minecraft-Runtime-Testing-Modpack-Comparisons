package org.mcrt.instrumentation.mixin;

import net.minecraft.world.entity.ai.navigation.PathNavigation;
import net.minecraft.world.level.pathfinder.Path;
import org.mcrt.instrumentation.McrtCounters;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(PathNavigation.class)
public abstract class PathNavigationMixin {
    @Shadow
    public abstract Path getPath();

    private final ThreadLocal<Integer> mcrt$beforeNode = ThreadLocal.withInitial(() -> -1);

    @Inject(method = "tick()V", at = @At("HEAD"))
    private void mcrt$capturePathIndex(CallbackInfo ci) {
        Path path = getPath();
        mcrt$beforeNode.set(path == null ? -1 : path.getNextNodeIndex());
    }

    @Inject(method = "tick()V", at = @At("RETURN"))
    private void mcrt$countPathStep(CallbackInfo ci) {
        Path path = getPath();
        int before = mcrt$beforeNode.get();
        int after = path == null ? -1 : path.getNextNodeIndex();
        if (before >= 0 && after > before) {
            McrtCounters.PATH_STEPS_COMPLETED.addAndGet(after - before);
        }
        mcrt$beforeNode.remove();
    }
}
