# Parent / Guardian Approval — Minecraft Benchmark

This page describes the standing parent/legal-guardian authorization used by this repository's Minecraft benchmark workflows. A parent or legal guardian must review the applicable official terms and authorize the benchmark activity on the minor's behalf. The authorization is represented by the repository Actions variable described below.

The approval is standing rather than per-run: separate benchmark runs may proceed while the variable remains exactly `true`. Every benchmark workflow must nevertheless read the current variable at the start of each run and fail closed when it is absent or has any other value.

## 1. What is being approved?

The project downloads and runs a dedicated Minecraft Java server and a Fabric test configuration on a temporary GitHub Actions runner. It creates a test world, runs a selected server-performance scenario, and uploads benchmark results, logs, schedules, and build metadata as a GitHub Actions artifact.

The current comparisons use Minecraft 26.3 with Fabric. Benchmark campaigns may compare the baseline server with candidates such as Lithium or Gluon, using the repository's pinned configurations and workload definitions. The reliability study varies synthetic tick-sprint length and randomized paired-block count.

This standing authorization applies to repeated benchmark runs conducted by this repository's benchmark workflows. It does not remove the workflows' technical validation, workload, or safety constraints.

## 2. Official terms to review

A parent or legal guardian should review the current versions of both official agreements:

- [Minecraft End User License Agreement (EULA)](https://www.minecraft.net/en-us/eula)
- [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement)

The guardian should also review the [Minecraft Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines) where relevant. The guardian must decide whether to authorize this benchmark activity and acceptance of applicable terms on the minor's behalf, and complete any official acceptance process the providers require.

This repository does not provide legal advice, accept terms on anyone's behalf, or replace Mojang/Microsoft's official terms or acceptance process.

## 3. Guardian review checklist

Before setting the repository variable, the parent or legal guardian should confirm:

- [ ] I have reviewed the current Minecraft EULA.
- [ ] I have reviewed the current Microsoft Services Agreement.
- [ ] I have reviewed the Minecraft Usage Guidelines where relevant.
- [ ] I understand that this project downloads and runs Minecraft server software and Fabric benchmark configurations.
- [ ] I understand that runs occur on temporary GitHub-hosted runners and upload benchmark results, logs, schedules, and build metadata as Actions artifacts.
- [ ] I authorize repeated benchmark runs by this repository's benchmark workflows while the standing approval variable remains enabled, and understand that I can revoke the authorization at any time.

**If any item is not approved, do not create the variable or set it to true.**

## 4. Set the standing approval once (parent / guardian action)

After completing the review and deciding to authorize the activity, the parent or legal guardian should set one repository variable:

1. Open the repository: [Minecraft Runtime Testing Modpack Comparisons](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons).
2. Open **Settings**.
3. In the left sidebar, open **Secrets and variables → Actions**.
4. Select the **Variables** tab (not Secrets).
5. Click **New repository variable**.
6. Enter this exact name: `MCRT_GUARDIAN_EULA_APPROVED`.
7. Enter this exact value: `true`.
8. Save the variable.

GitHub's official instructions for repository variables are in [Store information in variables](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables).

The variable is a standing project-level authorization indicator, not a one-time workflow input. It may be used for multiple benchmark runs while its current value remains exactly `true`. Do not set or change it without the parent/legal guardian's authorization.

## 5. Mandatory check on every benchmark run

Every workflow that can launch a Minecraft benchmark must read the live repository Actions variable before checkout, downloads, pack building, or Minecraft launch:

- `.github/workflows/build-and-benchmark-server.yml`
- `.github/workflows/reliability-study.yml`
- `.github/workflows/benchmark-server.yml`

Each run proceeds only when `vars.MCRT_GUARDIAN_EULA_APPROVED` is exactly the text `true`. If the variable is missing, changed to `false`, or set to any other value, that run stops at the approval step. A previous successful check does not authorize a later run; the current value must be checked again each time.

This per-run check allows repeated benchmark runs without asking for a new approval for every run. It is not a cached authorization and must never be bypassed, removed, or replaced by a hard-coded value. Any new workflow that can launch Minecraft must implement the same fail-closed check before doing so.

Changing or deleting the variable blocks subsequent workflow runs. It does not automatically cancel a workflow that already passed its initial approval check; the guardian should cancel any active run as part of revocation.

## 6. Revoke the standing approval

The parent or legal guardian can revoke this project-level authorization at any time:

1. Return to **Settings → Secrets and variables → Actions → Variables**.
2. Find `MCRT_GUARDIAN_EULA_APPROVED`.
3. Delete it or change its value to anything other than `true`.

All subsequent benchmark workflow runs will then fail their approval check before checkout/download or Minecraft launch. The guardian should reassess authorization if the project changes materially or either official agreement is updated.

## 7. What the GitHub setting does—and does not—prove

The repository variable is an operational gate. It is **not** an electronic signature, verified identity check, proof that Mojang/Microsoft accepted an EULA action, or a substitute for any official acceptance process. GitHub does not independently verify who created the variable or whether the guardian reviewed the agreements. The variable records standing authorization only because the parent or legal guardian is expected to set and manage it.

Do not add a guardian's name, signature, home address, phone number, or other personal information to the repository. Keep any family record privately.

## 8. Project links

- [Repository README](../README.md)
- [Build and benchmark workflow](../.github/workflows/build-and-benchmark-server.yml)
- [Reliability-study workflow](../.github/workflows/reliability-study.yml)
- [Legacy dedicated-server workflow](../.github/workflows/benchmark-server.yml)
- [Minecraft EULA](https://www.minecraft.net/en-us/eula)
- [Microsoft Services Agreement](https://www.microsoft.com/en-us/servicesagreement)
