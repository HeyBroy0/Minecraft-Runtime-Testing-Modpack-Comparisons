# Parent / Guardian Approval — Minecraft Benchmark

This page is the single place to review the approval required before the repository's automated Minecraft server benchmark is run.

## 1. What is being approved?

The project can download and run a dedicated Minecraft Java server and a Fabric/Lithium test configuration on a temporary GitHub Actions runner. The workflow creates a test world, runs a short server-performance scenario, and uploads benchmark results, logs, schedule, and build metadata as a GitHub Actions artifact.

The first comparison is Minecraft 26.3 with Fabric, comparing:
- **Baseline:** Fabric server without Lithium.
- **Candidate:** the same Fabric server and generated world, with Lithium added.

This is an experimental benchmark. The initial `tick-sprint` scenario is a smoke test and does not establish performance for every gameplay workload.

## 2. Official terms to review

A parent or legal guardian should open and read the current official documents:

- [Minecraft End User License Agreement (EULA)](https://www.minecraft.net/en-us/eula)
- [Minecraft Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines)

The guardian should decide whether to approve acceptance of the applicable terms on the minor's behalf. This repository does not provide legal advice and does not replace Mojang/Microsoft's official terms or any acceptance process they require.

## 3. Approval checklist

The parent or legal guardian should complete this review before any benchmark dispatch:

- [ ] I have read the current Minecraft EULA.
- [ ] I have read the Usage Guidelines where relevant.
- [ ] I understand that the workflow downloads and runs a Minecraft server and a Fabric/Lithium test configuration.
- [ ] I understand that the workflow runs on a temporary GitHub-hosted runner and uploads benchmark results, logs, schedule, and build metadata as an Actions artifact.
- [ ] I approve acceptance of the applicable Minecraft terms on the minor's behalf and authorize this limited benchmark run.

**Do not mark the workflow approval input as approved unless the parent or legal guardian has personally completed this review and given that authorization.** If the guardian does not approve, stop here; leave the workflow approval input set to false and do not dispatch the benchmark.

## 4. How the approval gate works

The manual workflow is:

`.github/workflows/build-and-benchmark-server.yml`

It has a required dispatch input named `guardian_eula_approval`, which defaults to `false`. The workflow checks this input before starting the build/benchmark job. The builder also requires the explicit `--guardian-approved-eula` flag.

After the guardian has reviewed the terms and authorized the run, the guardian should supervise or perform the GitHub Actions dispatch:

1. Open the repository's **Actions** tab.
2. Select **Build and benchmark Fabric server packs**.
3. Choose **Run workflow**.
4. Set `guardian_eula_approval` to `true` only on the guardian's authorization.
5. Select the scenario and seeds/repetition settings, then dispatch.

If the guardian has not approved, do not set the input to true and do not run the workflow.

## 5. What this GitHub gate does—and does not do

The input is a project-level safety gate. It is **not** an electronic signature, a verified identity check, proof that the EULA was accepted with Mojang/Microsoft, or a substitute for the official EULA process. GitHub records the workflow run and its input values, but the repository cannot independently verify who gave the approval.

Do not add a guardian's name, signature, home address, phone number, or other personal information to the repository. A parent/guardian can keep any personal family record privately.

## 6. After approval

Only after the guardian's review and authorization should the benchmark workflow be run. Start with the default small pilot. Review the uploaded logs and raw observations before drawing conclusions. No real Minecraft benchmark has been completed merely because CI tests pass.

## 7. Project links

- [Repository README](../README.md)
- [Build and benchmark workflow](../.github/workflows/build-and-benchmark-server.yml)
- [GitHub Actions runs](../../actions)
- [Minecraft EULA](https://www.minecraft.net/en-us/eula)
