# Documentation maintenance for AI-assisted work

Use this guide when adding a feature, reconciling a long discussion, restructuring docs, or auditing stale repository knowledge.

## Information architecture

Give each fact one canonical home. Link to it rather than copying it into broad documents.

| Information | Canonical home |
|---|---|
| Scope, shared rules, short task router | Information.md |
| User-facing overview and top-level navigation | README.md |
| Current implementation status and blockers | summary.md |
| Code paths, tools, metrics, data/artifact layout | docs/agent-implementation-reference.md |
| Task methods, setup, edge cases | Matching task-specific document under docs/ |
| Machine-readable plans, pins, schemas, thresholds | configs/ and source/tests |
| Accepted rationale and consequential history | docs/design-decisions.md |
| Measured results and campaign validity | results/ |
| Documentation organization and update method | This file |

Do not use Information.md or README.md as a second copy of summary.md. Do not put long campaign narratives in the default AI brief. Do not create another progress/status file when the canonical status file can be updated.

## Task-scoped retrieval

1. Start with Information.md.
2. Pick the relevant task route from docs/README.md.
3. Read the named document and inspect only the source/config/test files needed.
4. Follow links only when an unresolved detail requires them; do not preload unrelated scenario guides.
5. For result interpretation, read the exact campaign report and artifact—not only the current summary.

Shared concepts belong in compact common references. Niche details belong in a dedicated task guide. For example, keep general metric semantics in the agent reference, but put Carpet setup, offline loopback server requirements, and network RTT caveats in the network guide.

## Editing procedure

1. **Audit before editing.** Inspect the current tree, relevant docs, source, tests, workflows, configs, open/merged PRs, and commit history. Resolve the active branch/head and whether changes are merged or proposed.
2. **Classify each fact.** Is it shared context, task procedure, implementation locator, machine-readable contract, accepted rationale, or measured result? Move it to the matching canonical home.
3. **Update in place.** Prefer editing an existing canonical file over appending another dated progress file. Split a file only when its audience/task is meaningfully narrower.
4. **Preserve evidence and caveats.** Keep exact versions, thresholds, source links, failure modes, uncertainty, blockers, and the reason behind consequential changes. Shorten explanation, not the underlying fact.
5. **Reconcile contradictions.** Search for stale claims in other docs. Do not leave one page saying “not implemented” while another describes the implementation.
6. **Refresh navigation.** Update links in Information.md, docs/README.md, and relevant parent pages whenever a file is added, moved, split, or renamed.
7. **Verify.** Check links/paths, commands, version pins, source symbols, workflow names, and status claims. Run docs/link checks if available, plus relevant code tests when behavior changed.
8. **Summarize.** Report changed paths, before/after byte counts, net change, remaining uncertainties, and the commit/PR carrying the edits.

## AI-friendly writing rules

- Put answer-critical facts first; use descriptive headings and compact tables only when comparison helps.
- Prefer exact identifiers, paths, commands, schema fields, thresholds, and explicit status labels over broad prose.
- Keep one concept per section. Separate how it works, how to run it, why it was chosen, and what has been measured.
- Avoid repeated introductions, duplicated caveats, chronological play-by-play, generic filler, and unrelated scenario details.
- Distinguish **planned**, **implemented**, **CI-tested**, **live-smoke-tested**, and **measured**. A passing unit test is not runtime evidence.
- Keep a decision's reason when changing course; retain prior state only when it explains a current constraint.
- Do not delete niche information solely because it is irrelevant to today's task. Move it to a discoverable task guide and link it.
- Keep references discoverable by stable file paths and exact terms; avoid vague headings.

## ChatGPT and context-window assumptions

Treat context as finite. Staged retrieval usually reduces irrelevant material compared with loading every guide into the prompt, but retrieved text still consumes context when supplied to the model; it is not guaranteed free or unlimited. Product behavior varies by ChatGPT plan, model, and file/connectivity path.

OpenAI documents a hybrid Enterprise file workflow: some document text is included directly in context and additional text is retrieved from a search index. OpenAI also notes that a large connected-app result can fill a Free-plan chat even when the visible response is short. Therefore:

- Keep the default brief small.
- Retrieve narrow, task-relevant sections instead of whole documentation sets.
- Ask connected sources for only the records/excerpts needed.
- Do not assume every uploaded/indexed file is fully in context—or that retrieval has zero context cost.
- Do not optimize word count at the expense of exact constraints or searchable technical terms.

Official references: [ChatGPT Enterprise file retrieval](https://help.openai.com/en/articles/10029836-optimizing-file-uploads-in-chatgpt-enterprise), [Free-plan context-window limits](https://help.openai.com/en/articles/20001639-why-does-chatgpt-say-context-window-full-or-chat-memory-full), [OpenAI token counting](https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens).
