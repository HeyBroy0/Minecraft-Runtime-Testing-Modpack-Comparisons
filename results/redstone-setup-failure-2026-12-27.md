# Redstone benchmark failure diagnosis — 2026-12-27

## Affected run

[Failed mod-variability reliability run #52062422427](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062422427) attempted 396 observations: 0 succeeded, 396 were marked invalid during setup, and the work-equivalence audit could not verify any measured runs. No redstone performance measurements were produced.

## Root cause

This was a setup-output parser bug, not a failed observer placement:

- The scenario expected 24 successful observer placements and retained the fail-closed requirement.
- Minecraft 26.3 reports successful `/setblock` commands as `Changed the block at <x>, <y>, <z>`.
- The matrix validator only counted the older phrase `Block placed`, so it counted zero placements and rejected the run before issuing the measured `/tick sprint`.
- Captured setup logs show all 24 placement commands returned the new success message. The run failed because the expected string no longer matched the actual Minecraft output.

## Correction

Merged in [PR #5](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/5):

- Both standard and suite matrices now recognize `(?:Block placed|Changed the block at)`.
- The setup check still requires exactly 24 successful placements.
- A unit test covers both the old and Minecraft 26.3 message forms.
- The change passed the full validation workflow [#52078583397](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078583397) before merge.

## Corrected rerun

A new redstone reliability campaign was dispatched after the fix:
[run #52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955).

It uses 11 configurations, 10k/25k/50k ticks, and 12 paired blocks (396 planned observations). Its result is pending; the failed run above must remain excluded.
