# Parent / Guardian Approval — Minecraft Benchmark

This is the repository's single approval page. A parent or legal guardian should review it and complete the one-time repository setting before any benchmark is run.

## 1. What is being approved?

The project downloads and runs a dedicated Minecraft Java server and a Fabric/Lithium test configuration on a temporary GitHub Actions runner. It creates a test world, runs a short server-performance scenario, and uploads benchmark results, logs, schedule, and build metadata as a GitHub Actions artifact.

The first comparison is Minecraft 26.3 with Fabric:
- **Baseline:** Fabric server without Lithium.
- **Candidate:** the same Fabric server and generated world, with Lithium added.

The initial `tick-sprint` scenario is a smoke test, not a measure of every gameplay workload.

## 2. Official terms to review

A parent or legal guardian should read the current official documents:

- [Minecraft End User License Agreement (EULA)](https://www.minecraft.net/en-us/eula)
- [Minecraft Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines)

The guardian must decide whether to approve acceptance of the applicable terms on the minor's behalf. This repository does not provide legal advice and does not replace Mojang/Microsoft's official terms or any acceptance process they require.

## 3. Guardian review checklist

Before changing any repository setting, the parent or legal guardian should confirm:

- [ ] I have read the current Minecraft EULA.
- [ ] I have reviewed the Usage Guidelines where relevant.
- [ ] I understand that this project downloads and runs Minecraft server software and a Fabric/Lithium configuration.
- [ ] I understand that the run takes place on a temporary GitHub-hosted runner and uploads benchmark results, logs, schedule, and build metadata as an Actions artifact.
- [ ] I approve acceptance of the applicable Minecraft terms on the minor's behalf and authorize this project's benchmark runs until I revoke that authorization.

**If any item is not approved, stop here. Do not create the variable or set it to true.**

## 4. Set the approval once (parent / guardian action)

After completing the checklist, the parent or legal guardian should set one repository variable. This is a standing project-level authorization, so it is not requested again on every benchmark run.

1. Open the repository: [Minecraft Runtime Testing Modpack Comparisons](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons).
2. Open **Settings**.
3. In the left sidebar, open **Secrets and variables → Actions**.
4. Select the **Variables** tab (not Secrets).
5. Click **New repository variable**.
6. Enter this exact name: `MCRT_GUARDIAN_EULA_APPROVED`
7. Enter this exact value: `true`
8. Save the variable.

GitHub's official instructions for repository variables are in [Store information in variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables).

The variable must be created by the parent or legal guardian after their review. Do not set it yourself or ask someone else to set it without the guardian's authorization.

## 5. Run the benchmark after the workflow is on the default branch

The workflow file is `.github/workflows/build-and-benchmark-server.yml`. Its displayed name is **Build and benchmark Fabric server packs**.

**Important:** GitHub only offers the manual **Run workflow** control when a `workflow_dispatch` workflow file exists on the repository's default branch. This project change is currently being proposed on a pull request branch. Merge PR #1 into `main` before expecting the workflow to appear in the Actions sidebar.

After PR #1 is merged:

1. Open the repository's **Actions** tab.
2. Select **Build and benchmark Fabric server packs** in the left sidebar.
3. Click **Run workflow**.
4. Choose the scenario and benchmark settings.
5. Click **Run workflow** to start.

There is no per-run EULA approval input anymore. The workflow checks the standing repository variable before checkout or downloads. If the variable is missing or is anything other than the exact text `true`, the job stops.

GitHub's instructions for manually running a workflow are [here](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

## 6. Revoke the standing approval

The parent or legal guardian can revoke this project-level authorization at any time:

1. Return to **Settings → Secrets and variables → Actions → Variables**.
2. Find `MCRT_GUARDIAN_EULA_APPROVED`.
3. Delete it or change its value to `false`.

The benchmark workflow will then fail its approval check before checkout/download. The guardian should also reassess authorization if the project changes materially or the applicable terms are updated.

## 7. What the GitHub setting does—and does not—prove

The repository variable is a simple project gate. It is **not** an electronic signature, verified identity check, proof that Mojang/Microsoft accepted an EULA action, or a substitute for any official acceptance process. GitHub does not independently verify who created the variable or whether the guardian's review happened. The variable records the guardian's standing authorization only because the guardian is expected to set and manage it.

Do not add a guardian's name, signature, home address, phone number, or other personal information to the repository. Keep any family record privately.

## 8. Project links

- [Repository README](../README.md)
- [Pull request #1](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/1)
- [Build and benchmark workflow file](../.github/workflows/build-and-benchmark-server.yml)
- [GitHub Actions](../../actions)
- [Minecraft EULA](https://www.minecraft.net/en-us/eula)
