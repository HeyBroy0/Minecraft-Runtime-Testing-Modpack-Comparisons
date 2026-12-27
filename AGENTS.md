# Agent entry point

Read [Information.md](Information.md) first. It is the compact scope/progress/principles brief and routes to task-specific references.

- Load only the reference needed for the current task: [docs index](docs/README.md).
- For implementation paths, data locations, tool choices, or measurement semantics, read [agent implementation reference](docs/agent-implementation-reference.md).
- For current progress and evidence, read [summary](summary.md) and the relevant [results report](results/README.md).
- Never infer implementation from documentation alone; verify code, tests, workflows, and configs.
- Do not dispatch a benchmark unless explicitly requested. The AI request-commit route launches a real workflow.
- Never bypass the live, per-run guardian approval gate.
