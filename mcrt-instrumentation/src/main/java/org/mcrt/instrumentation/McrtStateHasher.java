package org.mcrt.instrumentation;

import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.state.BlockState;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;

public final class McrtStateHasher {
    private McrtStateHasher() {
    }

    public static String hashWorldState(MinecraftServer server, String workload) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            List<String> rows = new ArrayList<>();
            for (ServerLevel level : server.getAllLevels()) {
                String dimension = level.dimension().identifier().toString();
                rows.add("dimension=" + dimension);
                for (Entity entity : level.getAllEntities()) {
                    String row = dimension + "|entity=" + entity.getUUID()
                            + "|type=" + BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType())
                            + "|pos=" + entity.getX() + "," + entity.getY() + "," + entity.getZ()
                            + "|alive=" + entity.isAlive();
                    if (entity instanceof LivingEntity living) {
                        row += "|health=" + living.getHealth();
                    }
                    rows.add(row);
                }
            }
            for (long packed : McrtCounters.targetSnapshot()) {
                int chunkX = ChunkPos.getX(packed);
                int chunkZ = ChunkPos.getZ(packed);
                for (ServerLevel level : server.getAllLevels()) {
                    int originX = chunkX << 4;
                    int originZ = chunkZ << 4;
                    for (int x = 0; x < 16; x++) {
                        for (int z = 0; z < 16; z++) {
                            BlockPos pos = new BlockPos(originX + x, level.getSeaLevel(), originZ + z);
                            BlockState state = level.getBlockState(pos);
                            rows.add(level.dimension().identifier() + "|block=" + pos.asLong()
                                    + "|state=" + BuiltInRegistries.BLOCK.getKey(state.getBlock())
                                    + "|sky=" + level.getBrightness(LightLayer.SKY, pos)
                                    + "|blockLight=" + level.getBrightness(LightLayer.BLOCK, pos));
                        }
                    }
                }
            }
            rows.sort(Comparator.naturalOrder());
            for (String row : rows) {
                digest.update(row.getBytes(StandardCharsets.UTF_8));
                digest.update((byte) '\n');
            }
            digest.update(workload.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 unavailable", exception);
        }
    }
}
