# GitHub Actions runtime and result preservation

> Load only when changing Actions quotas, job duration, cancellation, or benchmark finalization.

## Verified limits for this repository

- Standard GitHub-hosted runners, including ubuntu-24.04, are free and unlimited for public repositories in terms of compute billing; they do not consume monthly included Actions minutes. Larger runners are billed separately.
- Maximum GitHub-hosted job execution: **6 hours**. The workflow-run limit is separate: **35 days**.
- GitHub Free currently allows **20 concurrent standard jobs** and **500 MB Actions + Packages storage**. Public artifacts may be retained for up to **90 days**.
- All three workflows intentionally remain timeout-minutes: 360. Do not raise or bypass this job limit.

Sources: [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [Actions limits and concurrency](https://docs.github.com/en/actions/reference/limits), [workflow syntax and runner classes](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [public artifact/log retention](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository).

## Reliability-workflow budget

All three Minecraft-capable workflows (reliability study, current multi-workload benchmark, and legacy archive benchmark) use the same controlled stop-starting deadline:

- Workflow clock starts in the first step.
- No new Minecraft server observation starts after **4h 50m** of job runtime.
- An already-started observation is allowed to finish; the adapter's outer timeout is **40 minutes**.
- This places the expected end of measured work by **5h 30m**, preserving the final **30 minutes** for timing, paired analysis, work-equivalence audit, and artifact upload.
- The job's hard six-hour ceiling remains unchanged.

This is deliberately earlier than a simple 5h30 cutoff: beginning a 40-minute final observation at 5h29 would leave no artifact-finalization window.

## Partial-run contract

The sequential runner checks the deadline only between observations. It never abandons a healthy observation just because the cutoff has arrived. After every completed or failed observation it atomically checkpoints results/raw/execution-summary.json.

If the cutoff is reached:
- Completed raw JSON and per-run server logs remain untouched.
- Failed attempts have explicit invalid records and retain their log path when present.
- Unstarted schedule rows are listed as skipped in the summary; they are not fabricated as failed measurements.
- The runner writes its final partial summary and exits cleanly (unless actual attempts failed).
- Subsequent workflow steps use if: always(); raw files, schedule, host info, and manifests are uploaded with actions/upload-artifact@v4 and 90-day retention.

The uploaded artifact—not the Actions console log—is the durable campaign record. Avoid cancelling a live job manually unless necessary. A GitHub job timeout is a hard stop, not a graceful checkpoint mechanism; the time budget exists to finish normally before that point.

## Operational cautions

- Artifact storage is separate from compute billing; public runner minutes being free does not imply unlimited artifact storage.
- Keep raw JSON, logs, schedule, host fingerprint, analysis, work audit, and build manifest. Do not upload generated Minecraft worlds or modded server-pack archives.
- Separate Actions jobs use separate hosted VMs; they do not share a runner's CPU. Keep job count within the account's concurrency ceiling and monitor storage.
- The guardian-approval gate is independent and must remain fail-closed for every workflow that can launch Minecraft.
